"""Backup and recovery checks use only disposable fake SSD folders."""
import importlib.util
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch


SRC = Path(__file__).resolve().parents[1] / 'scripts/recovery.py'
spec = importlib.util.spec_from_file_location('offline_kit_recovery', SRC)
recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.root = self.base / 'ssd'
        self.root.mkdir()
        (self.root / 'config').mkdir()
        (self.root / 'config/settings.json').write_text('{"local":true}')
        (self.root / 'projects/myapp').mkdir(parents=True)
        (self.root / 'projects/myapp/main.py').write_text('print("restored")')
        (self.root / 'projects/myapp/.venv').mkdir()
        (self.root / 'projects/myapp/.venv/ignored.py').write_text('ignored')
        (self.root / 'index').mkdir()
        (self.root / 'index/library-state.json').write_text('{"assets":{}}')
        (self.root / 'index/catalog.sqlite').write_bytes(b'derived')
        (self.root / 'runtime/ui').mkdir(parents=True)
        (self.root / 'runtime/ui/state.sqlite').write_bytes(b'private chat')
        self.backup = self.base / 'separate-backup'

    def tearDown(self):
        self.tmp.cleanup()

    def guard(self):
        return recovery.MountGuard(self.root, require_mount=False)

    def test_plan_create_verify_restore_excludes_ui_memory_and_derived_data(self):
        plan = recovery.plan(self.root)
        self.assertIn('projects/myapp/main.py', plan['files'])
        self.assertNotIn('runtime/ui/state.sqlite', plan['files'])
        self.assertNotIn('index/catalog.sqlite', plan['files'])
        self.assertEqual(recovery.create(self.root, self.backup, self.guard()), 3)
        self.assertEqual(len(recovery.verify(self.backup)), 3)
        restored = self.base / 'restored'
        self.assertEqual(recovery.restore(self.backup, restored, self.guard()), 3)
        self.assertEqual((restored / 'projects/myapp/main.py').read_text(), 'print("restored")')
        self.assertFalse((restored / 'runtime/ui').exists())
        self.assertFalse((restored / 'projects/myapp/.venv').exists())

    def test_contract_matrix_round_trip_and_corruption(self):
        (self.root / 'knowledge').mkdir()
        (self.root / 'knowledge/fixture.txt').write_text('excluded source')
        (self.root / 'models').mkdir()
        (self.root / 'models/fixture.bin').write_bytes(b'excluded model')
        (self.root / 'metadata/product').mkdir(parents=True)
        (self.root / 'metadata/product/identities.json').write_text('{"fixture":1}')
        selected = {p.as_posix() for p in recovery.selected_files(self.root)}
        for included in ('config/settings.json', 'projects/myapp/main.py',
                         'index/library-state.json', 'metadata/product/identities.json'):
            self.assertIn(included, selected)
        for excluded in ('runtime/ui/state.sqlite', 'knowledge/fixture.txt',
                         'index/catalog.sqlite', 'models/fixture.bin'):
            self.assertNotIn(excluded, selected)
        recovery.create(self.root, self.backup, self.guard())
        restored = self.base / 'restored'
        recovery.restore(self.backup, restored, self.guard())
        for included in selected:
            self.assertEqual((restored / included).read_bytes(), (self.root / included).read_bytes())
        for excluded in ('runtime/ui/state.sqlite', 'knowledge/fixture.txt',
                         'index/catalog.sqlite', 'models/fixture.bin'):
            self.assertFalse((restored / excluded).exists())
        (self.backup / 'projects/myapp/main.py').write_text('tampered')
        with self.assertRaisesRegex(recovery.RecoveryError, 'checksum mismatch'):
            recovery.restore(self.backup, self.base / 'rejected', self.guard())
        self.assertFalse((self.base / 'rejected').exists())

    def test_new_source_file_during_backup_blocks_publication(self):
        original = recovery._copy_file
        def adding_file(*args, **kwargs):
            result = original(*args, **kwargs)
            (self.root / 'projects/late-note.txt').write_text('must not be omitted')
            return result
        with patch.object(recovery, '_copy_file', side_effect=adding_file):
            with self.assertRaisesRegex(recovery.RecoveryError, 'source changed'):
                recovery.create(self.root, self.backup, self.guard())
        self.assertFalse(self.backup.exists())
        self.assertEqual((self.root / 'projects/late-note.txt').read_text(), 'must not be omitted')
        self.assertEqual(list(self.base.glob('.offline-kit-backup-*')), [])

    def test_corrupt_backup_cannot_restore(self):
        recovery.create(self.root, self.backup, self.guard())
        (self.backup / 'config/settings.json').write_text('corrupt')
        target = self.base / 'restored'
        with self.assertRaisesRegex(recovery.RecoveryError, 'checksum mismatch'):
            recovery.restore(self.backup, target, self.guard())
        self.assertFalse(target.exists())

    def test_symlink_source_is_rejected(self):
        outside = self.base / 'outside.txt'
        outside.write_text('do not include')
        (self.root / 'projects/myapp/link.txt').symlink_to(outside)
        with self.assertRaisesRegex(recovery.RecoveryError, 'symlink'):
            recovery.create(self.root, self.backup, self.guard())
        self.assertFalse(self.backup.exists())

    def test_mount_identity_change_aborts_before_publish(self):
        class FailingGuard:
            count = 0
            def check(self):
                self.count += 1
                if self.count == 2:
                    raise recovery.RecoveryError('SSD mount changed')
        with self.assertRaisesRegex(recovery.RecoveryError, 'mount changed'):
            recovery.create(self.root, self.backup, FailingGuard())
        self.assertFalse(self.backup.exists())

    def test_manifest_path_escape_is_rejected(self):
        recovery.create(self.root, self.backup, self.guard())
        manifest = self.backup / 'manifest.json'
        data = json.loads(manifest.read_text())
        data['entries'][0]['path'] = '../outside.txt'
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(recovery.RecoveryError, 'Unsafe backup path'):
            recovery.verify(self.backup)

    def test_restore_preserves_executable_and_private_file_modes(self):
        executable = self.root / 'projects/myapp/run.sh'
        executable.write_text('#!/bin/sh\nprintf fixture\\n\n')
        executable.chmod(0o755)
        private = self.root / 'projects/myapp/private.txt'
        private.write_text('synthetic private fixture')
        private.chmod(0o600)
        recovery.create(self.root, self.backup, self.guard())
        target = self.base / 'restored'
        recovery.restore(self.backup, target, self.guard())
        for relative, mode in (('projects/myapp/run.sh', 0o755),
                               ('projects/myapp/private.txt', 0o600)):
            with self.subTest(relative=relative):
                self.assertEqual(stat.S_IMODE((target / relative).stat().st_mode), mode)
                self.assertEqual((target / relative).read_bytes(), (self.root / relative).read_bytes())

    def test_ancestor_symlink_swap_cannot_copy_outside_source(self):
        outside = self.base / 'outside-project'
        outside.mkdir()
        (outside / 'main.py').write_text('synthetic outside content')
        root = self.root

        class SwappingGuard:
            changed = False
            def check(self):
                if not self.changed:
                    (root / 'projects/myapp').rename(root / 'projects/original-app')
                    (root / 'projects/myapp').symlink_to(outside, target_is_directory=True)
                    self.changed = True

        with self.assertRaises((recovery.RecoveryError, OSError)):
            recovery.create(self.root, self.backup, SwappingGuard())
        self.assertFalse(self.backup.exists())
        self.assertFalse(list(self.base.glob('.offline-kit-backup-*')))

    def test_destination_ancestor_link_is_rejected_before_creating_parents(self):
        outside = self.base / 'outside-destination'
        outside.mkdir()
        alias = self.base / 'destination-link'
        alias.symlink_to(outside, target_is_directory=True)
        with self.assertRaises((recovery.RecoveryError, OSError)):
            recovery.create(self.root, alias / 'new-parent/snapshot', self.guard())
        self.assertEqual(list(outside.iterdir()), [])

    def test_restore_rejects_source_ancestor_swapped_after_verification(self):
        recovery.create(self.root, self.backup, self.guard())
        outside = self.base / 'outside-config'
        outside.mkdir()
        (outside / 'settings.json').write_text('{"local":true}')
        parent, backup = self.base, self.backup

        class SwappingGuard:
            changed = False
            def check(self):
                if not self.changed and any(parent.glob('.offline-kit-restore-*')):
                    (backup / 'config').rename(backup / 'original-config')
                    (backup / 'config').symlink_to(outside, target_is_directory=True)
                    self.changed = True

        guard = SwappingGuard()
        target = self.base / 'restored'
        with self.assertRaises((recovery.RecoveryError, OSError)):
            recovery.restore(self.backup, target, guard)
        self.assertTrue(guard.changed)
        self.assertFalse(target.exists())
        self.assertFalse(list(parent.glob('.offline-kit-restore-*')))

    def test_unreadable_source_directory_cannot_be_silently_omitted(self):
        protected = self.root / 'projects/protected'
        protected.mkdir()
        (protected / 'data.txt').write_text('synthetic fixture')
        protected.chmod(0)
        try:
            if os.access(protected, os.R_OK | os.X_OK):
                self.skipTest('Current account bypasses directory permission checks')
            with self.assertRaises((recovery.RecoveryError, OSError)):
                recovery.create(self.root, self.backup, self.guard())
            self.assertFalse(self.backup.exists())
        finally:
            protected.chmod(0o700)

    def test_symlinked_manifest_is_rejected(self):
        recovery.create(self.root, self.backup, self.guard())
        manifest = self.backup / 'manifest.json'
        outside = self.base / 'outside-manifest.json'
        manifest.rename(outside)
        manifest.symlink_to(outside)
        with self.assertRaises((recovery.RecoveryError, OSError)):
            recovery.verify(self.backup)

    def test_malformed_manifest_shapes_fail_with_recovery_error(self):
        recovery.create(self.root, self.backup, self.guard())
        manifest = self.backup / 'manifest.json'
        original = json.loads(manifest.read_text())
        malformed = [[], None, 'not a manifest',
                     {'schema_version': 1, 'entries': ['not an entry']},
                     {'schema_version': 1, 'entries': [None]}]
        for value in malformed:
            with self.subTest(value=value):
                manifest.write_text(json.dumps(value))
                with self.assertRaises(recovery.RecoveryError):
                    recovery.verify(self.backup)
        manifest.write_text(json.dumps(original))

    def test_invalid_record_metadata_is_rejected_before_restore(self):
        recovery.create(self.root, self.backup, self.guard())
        manifest = self.backup / 'manifest.json'
        original = json.loads(manifest.read_text())
        for field, value in (('size', True), ('size', -1), ('size', '1'),
                             ('sha256', 'not a digest'), ('mode', True),
                             ('mode', -1), ('mode', 0o4755), ('path', None)):
            with self.subTest(field=field, value=value):
                data = json.loads(json.dumps(original))
                data['entries'][0][field] = value
                manifest.write_text(json.dumps(data))
                with self.assertRaises(recovery.RecoveryError):
                    recovery.verify(self.backup)

    def test_legacy_snapshot_without_file_modes_still_restores(self):
        recovery.create(self.root, self.backup, self.guard())
        manifest = self.backup / 'manifest.json'
        data = json.loads(manifest.read_text())
        self.assertEqual(data['schema_version'], 1)
        for entry in data['entries']:
            entry.pop('mode', None)
        manifest.write_text(json.dumps(data))
        target = self.base / 'restored'
        recovery.restore(self.backup, target, self.guard())
        self.assertEqual((target / 'projects/myapp/main.py').read_text(), 'print("restored")')

    def test_file_changed_during_copy_aborts_before_publication(self):
        source = self.root / 'config/settings.json'
        identity = source.stat().st_dev, source.stat().st_ino
        original_read = os.read
        changed = False

        def changing_read(descriptor, amount):
            nonlocal changed
            data = original_read(descriptor, amount)
            info = os.fstat(descriptor)
            if not changed and data and (info.st_dev, info.st_ino) == identity:
                with source.open('ab') as stream:
                    stream.write(b' changed during backup')
                changed = True
            return data

        with patch.object(recovery.os, 'read', side_effect=changing_read):
            with self.assertRaises(recovery.RecoveryError):
                recovery.create(self.root, self.backup, self.guard())
        self.assertTrue(changed)
        self.assertFalse(self.backup.exists())
        self.assertFalse(list(self.base.glob('.offline-kit-backup-*')))

    def test_create_does_not_replace_a_destination_created_during_copy(self):
        parent, output = self.base, self.backup

        class PublishingRaceGuard:
            created = False
            def check(self):
                if not self.created and any(parent.glob('.offline-kit-backup-*/manifest.json')):
                    output.mkdir()
                    self.created = True

        guard = PublishingRaceGuard()
        with self.assertRaises((recovery.RecoveryError, OSError)):
            recovery.create(self.root, output, guard)
        self.assertTrue(guard.created)
        self.assertTrue(output.is_dir())
        self.assertEqual(list(output.iterdir()), [])
        self.assertFalse(list(parent.glob('.offline-kit-backup-*')))

    def test_restore_does_not_replace_a_destination_created_during_copy(self):
        recovery.create(self.root, self.backup, self.guard())
        parent, target = self.base, self.base / 'restored'

        class PublishingRaceGuard:
            created = False
            def check(self):
                if not self.created and any(parent.glob('.offline-kit-restore-*/projects/myapp/main.py')):
                    target.mkdir()
                    self.created = True

        guard = PublishingRaceGuard()
        with self.assertRaises((recovery.RecoveryError, OSError)):
            recovery.restore(self.backup, target, guard)
        self.assertTrue(guard.created)
        self.assertTrue(target.is_dir())
        self.assertEqual(list(target.iterdir()), [])
        self.assertFalse(list(parent.glob('.offline-kit-restore-*')))

    def test_interrupted_create_and_restore_remove_only_staging(self):
        class InterruptingGuard:
            calls = 0
            def check(self):
                self.calls += 1
                if self.calls == 2:
                    raise KeyboardInterrupt('synthetic cancellation')

        with self.assertRaises(KeyboardInterrupt):
            recovery.create(self.root, self.backup, InterruptingGuard())
        self.assertFalse(self.backup.exists())
        self.assertFalse(list(self.base.glob('.offline-kit-backup-*')))
        recovery.create(self.root, self.backup, self.guard())
        target = self.base / 'restored'
        with self.assertRaises(KeyboardInterrupt):
            recovery.restore(self.backup, target, InterruptingGuard())
        self.assertFalse(target.exists())
        self.assertFalse(list(self.base.glob('.offline-kit-restore-*')))
        self.assertEqual((self.root / 'projects/myapp/main.py').read_text(), 'print("restored")')


if __name__ == '__main__':
    unittest.main()

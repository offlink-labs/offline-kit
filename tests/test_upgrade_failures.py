"""Disposable update interruption checks; APFS and mount identity are simulated.

Copying, hashes, safety checks and parent locking run normally. These tests do
not qualify physical disconnects, APFS power loss, or a packaged release.
"""
from contextlib import ExitStack, redirect_stdout
import fcntl
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import plistlib
import shutil
import tempfile
import unittest
from unittest import mock

from scripts import upgrade_alpha4 as updater


class UpgradeFailureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.parent = Path(temporary.name).resolve()
        self.source = self.parent / 'release'
        self.target = self.parent / 'kit'
        self.backup = self.parent / 'kit.alpha4-backup'
        self.source.mkdir()
        self.target.mkdir()
        for root, value in ((self.source, b'new app'), (self.target, b'old app')):
            (root / 'config').mkdir()
            (root / 'config/app.txt').write_bytes(value)
            for name in ('frontend/dist', 'manual'):
                directory = root / name
                directory.mkdir(parents=True)
                (directory / 'index.html').write_bytes(value)
        baseline = {'config/app.txt': hashlib.sha256(b'old app').hexdigest()}
        (self.source / 'config/alpha4-upgrade.json').write_text(json.dumps(baseline))
        private = self.target / 'runtime/ui/state.sqlite'
        private.parent.mkdir(parents=True)
        private.write_bytes(b'synthetic private state, not a real database')
        (self.target / 'private-note.txt').write_bytes(b'synthetic retained note')
        self.original = self.files(self.target)
        self.volume = Path('/Volumes/synthetic-upgrade-test')
        self.info = {'FilesystemType': 'apfs', 'VolumeUUID': 'SYNTHETIC_VOLUME_A',
                     'DeviceIdentifier': 'synthetic-disk', 'MountPoint': str(self.volume)}
        self.native_calls = []
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.output = io.StringIO()
        stack.enter_context(redirect_stdout(self.output))
        original_parents = Path.parents
        stack.enter_context(mock.patch.object(updater, 'SOURCE', self.source))
        stack.enter_context(mock.patch.object(updater, 'ADDITIONS', ('config/alpha4-upgrade.json',)))
        self.stopped = stack.enter_context(mock.patch.object(updater, 'stopped'))
        self.native = stack.enter_context(mock.patch.object(updater, 'native', side_effect=self.native_fixture))
        stack.enter_context(mock.patch.object(Path, 'is_mount', lambda path: path == self.volume))
        stack.enter_context(mock.patch.object(Path, 'parents', property(lambda path:
            (self.volume,) if path == self.target else original_parents.__get__(path))))
        self.disk_info = stack.enter_context(mock.patch.object(updater.subprocess, 'check_output',
                                            return_value=plistlib.dumps(self.info)))
        stack.enter_context(mock.patch.object(updater.shutil, 'disk_usage',
                                             return_value=shutil._ntuple_diskusage(2**30, 0, 2**30)))

    @staticmethod
    def files(root):
        return {path.relative_to(root).as_posix(): path.read_bytes()
                for path in root.rglob('*') if path.is_file()}

    def native_fixture(self, operation, source, destination, flags):
        self.native_calls.append(operation)
        if operation == 'clonefile':
            shutil.copytree(source, destination)
        else:
            self.fail('A failed pre-switch validation must never exchange installations')

    def assert_preserved(self):
        self.assertEqual(self.files(self.target), self.original)
        self.assertNotIn('renamex_np', self.native_calls)
        self.assertFalse((self.target / updater.MARK).exists())

    def test_parent_lock_contention_stops_before_clone_and_creates_no_lock_file(self):
        fd = os.open(self.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(ValueError, 'Another update'):
                updater.upgrade(self.target)
        finally:
            os.close(fd)
        self.native.assert_not_called()
        self.assertFalse(self.backup.exists())
        self.assertEqual({path.name for path in self.parent.iterdir()}, {'release', 'kit'})
        self.assert_preserved()

    def test_partial_clone_failure_leaves_original_and_partial_copy_for_inspection(self):
        def failed_clone(*_):
            self.native_calls.append('clonefile')
            self.backup.mkdir()
            (self.backup / 'partial').write_bytes(b'synthetic partial clone')
            raise OSError('synthetic clone interruption')
        self.native.side_effect = failed_clone
        with self.assertRaisesRegex(OSError, 'clone interruption'):
            updater.upgrade(self.target)
        self.assertTrue((self.backup / 'partial').exists())
        self.assert_preserved()
        with self.assertRaisesRegex(ValueError, 'Existing backup'):
            updater.upgrade(self.target)
        self.assert_preserved()

    def test_copy_failure_keeps_original_and_recovery_data(self):
        with mock.patch.object(updater.shutil, 'copy2', side_effect=OSError('synthetic copy failure')):
            with self.assertRaisesRegex(OSError, 'copy failure'):
                updater.upgrade(self.target)
        self.assertEqual(self.files(self.backup), self.original)
        self.assert_preserved()

    def test_enospc_after_partial_copy_keeps_original_and_blocks_partial_retry(self):
        def full_disk(source, destination, *args, **kwargs):
            Path(destination).write_bytes(b'partial staged replacement')
            raise OSError(errno.ENOSPC, 'synthetic disk full')
        with mock.patch.object(updater.shutil, 'copy2', side_effect=full_disk):
            with self.assertRaises(OSError) as error:
                updater.upgrade(self.target)
        self.assertEqual(error.exception.errno, errno.ENOSPC)
        self.assert_preserved()
        for path in ('private-note.txt', 'runtime/ui/state.sqlite'):
            self.assertEqual((self.backup / path).read_bytes(), self.original[path])
        self.assertEqual((self.backup / 'config/app.txt').read_bytes(), b'partial staged replacement')
        with self.assertRaisesRegex(ValueError, 'Existing backup'):
            updater.upgrade(self.target)
        self.assert_preserved()

    def assert_interruption_after_exchange_is_repeatable(self, failure):
        def exchange_then_interrupt(operation, source, destination, flags):
            if operation == 'clonefile':
                return self.native_fixture(operation, source, destination, flags)
            self.assertEqual(operation, 'renamex_np')
            self.native_calls.append(operation)
            staging = self.parent / 'swap'
            source.rename(staging)
            destination.rename(source)
            staging.rename(destination)
            raise failure
        self.native.side_effect = exchange_then_interrupt
        with self.assertRaises(type(failure)):
            updater.upgrade(self.target)
        self.assertEqual(self.native_calls, ['clonefile', 'renamex_np'])
        self.assertEqual(self.files(self.backup), self.original)
        for path in ('config/app.txt', 'frontend/dist/index.html', 'manual/index.html',
                     'config/alpha4-upgrade.json'):
            self.assertEqual((self.target / path).read_bytes(), (self.source / path).read_bytes())
        self.assertEqual(updater.user_files(self.target), updater.user_files(self.backup, previous=True))
        self.assertEqual(json.loads((self.target / updater.MARK).read_text()),
                         [self.target.stat().st_ino, self.backup.stat().st_ino])
        target, backup = self.files(self.target), self.files(self.backup)
        self.native.reset_mock()
        for _ in range(2):
            updater.upgrade(self.target)
            self.native.assert_not_called()
            self.assertEqual(self.files(self.target), target)
            self.assertEqual(self.files(self.backup), backup)
        self.assertEqual(self.output.getvalue().count('already complete'), 2)

    def test_error_after_exchange_preserves_complete_update_and_repeat_is_safe(self):
        self.assert_interruption_after_exchange_is_repeatable(OSError('synthetic completion reporting failure'))

    def test_keyboard_interrupt_after_exchange_preserves_complete_update_and_repeat_is_safe(self):
        self.assert_interruption_after_exchange_is_repeatable(KeyboardInterrupt('synthetic post-exchange interrupt'))

    def test_keyboard_interrupt_before_switch_preserves_original_and_releases_lock(self):
        self.stopped.side_effect = [None, KeyboardInterrupt('synthetic interruption')]
        with self.assertRaises(KeyboardInterrupt):
            updater.upgrade(self.target)
        self.assertTrue((self.backup / updater.MARK).exists())
        self.assertEqual((self.backup / 'private-note.txt').read_bytes(), self.original['private-note.txt'])
        self.assert_preserved()
        fd = os.open(self.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(fd)

    def test_clone_personal_data_corruption_rejects_before_staging(self):
        def corrupt_clone(*args):
            self.native_fixture(*args)
            (self.backup / 'runtime/ui/state.sqlite').write_bytes(b'corrupted synthetic state')
        self.native.side_effect = corrupt_clone
        with self.assertRaisesRegex(ValueError, 'Recovery copy verification failed'):
            updater.upgrade(self.target)
        self.assertEqual((self.backup / 'config/app.txt').read_bytes(), b'old app')
        self.assert_preserved()

    def test_staged_personal_data_corruption_rejects_switch(self):
        def corrupt_staged(_):
            if self.backup.exists():
                (self.backup / 'runtime/ui/state.sqlite').write_bytes(b'corrupted synthetic state')
        self.stopped.side_effect = corrupt_staged
        with self.assertRaisesRegex(ValueError, 'Staged workspace data differs'):
            updater.upgrade(self.target)
        self.assert_preserved()

    def test_concurrent_original_mutation_is_preserved_and_rejects_switch(self):
        def concurrent_edit(_):
            if self.backup.exists():
                (self.target / 'private-note.txt').write_bytes(b'later synthetic edit')
        self.stopped.side_effect = concurrent_edit
        with self.assertRaisesRegex(ValueError, 'Workspace changed during staging'):
            updater.upgrade(self.target)
        self.original['private-note.txt'] = b'later synthetic edit'
        self.assert_preserved()
        self.assertEqual((self.backup / 'private-note.txt').read_bytes(), b'synthetic retained note')

    def complete_fixture_upgrade(self):
        def exchange(operation, source, destination, flags):
            if operation == 'clonefile':
                self.native_fixture(operation, source, destination, flags)
                return
            self.native_calls.append(operation)
            staging = self.parent / 'synthetic-swap'
            source.rename(staging)
            destination.rename(source)
            staging.rename(destination)
        self.native.side_effect = exchange
        updater.upgrade(self.target)

    def test_completed_update_repeat_does_not_clone_or_swap_again(self):
        self.complete_fixture_upgrade()
        # Later personal edits are not an instruction to run the update again.
        (self.target / 'private-note.txt').write_bytes(b'new synthetic work')
        current, backup = self.files(self.target), self.files(self.backup)
        self.native.reset_mock()
        updater.upgrade(self.target)
        self.native.assert_not_called()
        self.assertEqual(self.files(self.target), current)
        self.assertEqual(self.files(self.backup), backup)
        self.assertIn('already complete', self.output.getvalue())

    def test_changed_completed_shipped_file_rejects_without_mutation(self):
        self.complete_fixture_upgrade()
        (self.target / 'config/app.txt').write_bytes(b'unexpected shipped edit')
        current, backup = self.files(self.target), self.files(self.backup)
        self.native.reset_mock()
        with self.assertRaisesRegex(ValueError, 'Completed update differs'):
            updater.upgrade(self.target)
        self.native.assert_not_called()
        self.assertEqual(self.files(self.target), current)
        self.assertEqual(self.files(self.backup), backup)

    def test_insufficient_computed_budget_rejects_before_clone(self):
        names = ('config/app.txt', 'config/alpha4-upgrade.json')
        budget = updater.space_budget(self.target, names)
        # Five old files, two replacements and two new tree files round to 4 KiB each.
        self.assertEqual(budget, 9 * 4096 + 256 * 1024**2)
        with mock.patch.object(updater.shutil, 'disk_usage',
                               return_value=shutil._ntuple_diskusage(2**30, 0, budget - 1)):
            with self.assertRaisesRegex(ValueError, 'full recovery copy, replacements and reserve'):
                updater.upgrade(self.target)
        self.native.assert_not_called()
        self.assertFalse(self.backup.exists())
        self.assert_preserved()

    def test_missing_or_inconsistent_volume_identity_rejects_before_writes(self):
        variants = [dict(self.info, **{key: ''}) for key in ('VolumeUUID', 'DeviceIdentifier')]
        variants += [{key: value for key, value in self.info.items() if key != omitted}
                     for omitted in ('VolumeUUID', 'DeviceIdentifier', 'MountPoint')]
        variants.append({**self.info, 'MountPoint': '/Volumes/different-synthetic-volume'})
        for info in variants:
            with self.subTest(info=info):
                self.disk_info.return_value = plistlib.dumps(info)
                with self.assertRaisesRegex(ValueError, 'Cannot verify the mounted volume identity'):
                    updater.upgrade(self.target)
                self.native.assert_not_called()
                self.assertFalse(self.backup.exists())
                self.assert_preserved()

    def test_changed_volume_uuid_rejects_switch(self):
        self.disk_info.side_effect = [plistlib.dumps(self.info),
                                     plistlib.dumps({**self.info, 'VolumeUUID': 'SYNTHETIC_VOLUME_B'})]
        with self.assertRaisesRegex(ValueError, 'Installation or volume changed'):
            updater.upgrade(self.target)
        self.assert_preserved()

    def test_packaged_tree_symlink_rejects_switch_without_following_link(self):
        linked = self.source / 'frontend/dist/private-link.txt'
        linked.symlink_to(self.target / 'private-note.txt')
        with self.assertRaisesRegex(ValueError, 'must not contain links'):
            updater.upgrade(self.target)
        self.assert_preserved()
        self.assertFalse((self.backup / 'frontend/dist/private-link.txt').exists())

    def test_packaged_tree_corruption_rejects_switch(self):
        copytree = shutil.copytree
        def corrupt_copy(source, destination, *args, **kwargs):
            result = copytree(source, destination, *args, **kwargs)
            if source == self.source / 'manual':
                (destination / 'index.html').write_bytes(b'corrupted candidate')
            return result
        with mock.patch.object(updater.shutil, 'copytree', side_effect=corrupt_copy):
            with self.assertRaisesRegex(ValueError, 'Packaged tree verification failed'):
                updater.upgrade(self.target)
        self.assert_preserved()

    def assert_staged_retry_blocks_twice(self):
        staged = self.files(self.backup)
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, 'Existing backup'):
                updater.upgrade(self.target)
            self.assert_preserved()
            self.assertEqual(self.files(self.backup), staged)

    def test_interrupt_after_staged_tree_rename_preserves_original_and_blocks_retry(self):
        rename = Path.rename
        def rename_then_interrupt(path, destination):
            result = rename(path, destination)
            if path == self.backup / 'frontend/dist':
                raise KeyboardInterrupt('synthetic interruption after saved interface rename')
            return result
        with mock.patch.object(Path, 'rename', rename_then_interrupt):
            with self.assertRaises(KeyboardInterrupt):
                updater.upgrade(self.target)
        self.assert_preserved()
        self.assertEqual((self.backup / 'frontend/dist.alpha4/index.html').read_bytes(), b'old app')
        self.assertFalse((self.backup / 'frontend/dist').exists())
        self.assert_staged_retry_blocks_twice()

    def test_partial_staged_marker_write_preserves_data_and_blocks_retry(self):
        write_text = Path.write_text
        def partial_marker(path, value, *args, **kwargs):
            if path == self.backup / updater.MARK:
                write_text(path, '{"synthetic-incomplete":')
                raise OSError(errno.ENOSPC, 'synthetic marker persistence failure')
            return write_text(path, value, *args, **kwargs)
        with mock.patch.object(Path, 'write_text', partial_marker):
            with self.assertRaises(OSError) as raised:
                updater.upgrade(self.target)
        self.assertEqual(raised.exception.errno, errno.ENOSPC)
        self.assert_preserved()
        for name in ('private-note.txt', 'runtime/ui/state.sqlite'):
            self.assertEqual((self.backup / name).read_bytes(), self.original[name])
        self.assert_staged_retry_blocks_twice()

    def test_installation_disappears_after_staging_never_writes_replacement(self):
        detached = self.parent / 'detached-original'
        def disappear(_):
            if self.backup.exists():
                self.target.rename(detached)
                self.target.mkdir()
        self.stopped.side_effect = disappear
        with self.assertRaisesRegex(ValueError, 'Workspace changed during staging'):
            updater.upgrade(self.target)
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertEqual(self.files(detached), self.original)
        self.assertNotIn('renamex_np', self.native_calls)
        self.stopped.side_effect = None
        self.target.rmdir()
        detached.rename(self.target)
        self.assert_staged_retry_blocks_twice()

    def test_volume_observation_disappears_before_switch_preserves_both_copies(self):
        self.disk_info.side_effect = [plistlib.dumps(self.info), OSError(errno.ENODEV, 'synthetic missing media')]
        with self.assertRaises(OSError) as raised:
            updater.upgrade(self.target)
        self.assertEqual(raised.exception.errno, errno.ENODEV)
        self.assert_preserved()
        self.disk_info.side_effect = None
        self.assert_staged_retry_blocks_twice()

    def test_interrupt_after_rollback_keeps_later_edits_and_repeated_calls_do_not_swap(self):
        self.complete_fixture_upgrade()
        (self.target / 'private-note.txt').write_bytes(b'later private edit')
        upgraded = self.files(self.target)
        exchange = self.native.side_effect
        def exchange_then_interrupt(*args):
            exchange(*args)
            raise KeyboardInterrupt('synthetic rollback completion interruption')
        self.native.side_effect = exchange_then_interrupt
        with self.assertRaises(KeyboardInterrupt):
            updater.upgrade(self.target, rollback=True, retain_upgraded_copy=True)
        self.assertEqual(self.files(self.target), self.original)
        self.assertEqual(self.files(self.backup), upgraded)
        self.native.reset_mock()
        for _ in range(2):
            with self.assertRaises(FileNotFoundError):
                updater.upgrade(self.target, rollback=True, retain_upgraded_copy=True)
            self.native.assert_not_called()
            self.assertEqual(self.files(self.target), self.original)
            self.assertEqual(self.files(self.backup), upgraded)

    def test_retaining_later_edits_does_not_authorize_corrupt_application_rollback(self):
        self.complete_fixture_upgrade()
        (self.target / 'private-note.txt').write_bytes(b'later private edit')
        shipped = self.backup / 'config/app.txt'
        for content in (b'corrupt previous application', None):
            with self.subTest(missing=content is None):
                if content is None:
                    shipped.unlink()
                else:
                    shipped.write_bytes(content)
                upgraded, backup = self.files(self.target), self.files(self.backup)
                self.native.reset_mock()
                with self.assertRaisesRegex(ValueError, 'Missing or modified Alpha.4 file'):
                    updater.upgrade(self.target, rollback=True, retain_upgraded_copy=True)
                self.native.assert_not_called()
                self.assertEqual(self.files(self.target), upgraded)
                self.assertEqual(self.files(self.backup), backup)

    def test_corrupted_rollback_interface_or_retained_copy_never_exchanges(self):
        self.complete_fixture_upgrade()
        for name in ('frontend/dist', 'manual'):
            for root, suffix in ((self.backup, ''), (self.target, '.alpha4')):
                for retain in (False, True):
                    with self.subTest(tree=name, retained_copy=bool(suffix), retain=retain):
                        path = root / (name + suffix) / 'index.html'
                        original = path.read_bytes()
                        path.write_bytes(b'corrupted previous packaged tree')
                        target, backup = self.files(self.target), self.files(self.backup)
                        self.native.reset_mock()
                        with self.assertRaisesRegex(ValueError, 'copies differ'):
                            updater.upgrade(self.target, rollback=True, retain_upgraded_copy=retain)
                        self.native.assert_not_called()
                        self.assertEqual(self.files(self.target), target)
                        self.assertEqual(self.files(self.backup), backup)
                        path.write_bytes(original)

    def test_rollback_without_retained_interface_fails_with_recovery_action(self):
        self.complete_fixture_upgrade()
        original = self.target / 'frontend/dist.alpha4'
        detached = self.parent / 'saved-original-interface'
        original.rename(detached)
        target, backup = self.files(self.target), self.files(self.backup)
        self.native.reset_mock()
        for retain in (False, True):
            with self.assertRaisesRegex(ValueError, 'Keep both folders and use a verified prior release'):
                updater.upgrade(self.target, rollback=True, retain_upgraded_copy=retain)
            self.native.assert_not_called()
            self.assertEqual(self.files(self.target), target)
            self.assertEqual(self.files(self.backup), backup)

    def test_linked_rollback_tree_cannot_read_or_activate_outside_files(self):
        self.complete_fixture_upgrade()
        original = self.target / 'manual.alpha4/index.html'
        original.unlink()
        outside = self.parent / 'outside.html'
        outside.write_bytes(b'outside synthetic bytes')
        original.symlink_to(outside)
        target, backup = self.files(self.target), self.files(self.backup)
        self.native.reset_mock()
        for retain in (False, True):
            with self.assertRaisesRegex(ValueError, 'must not contain links'):
                updater.upgrade(self.target, rollback=True, retain_upgraded_copy=retain)
            self.native.assert_not_called()
            self.assertEqual(self.files(self.target), target)
            self.assertEqual(self.files(self.backup), backup)
            self.assertEqual(outside.read_bytes(), b'outside synthetic bytes')

    def test_rollback_rechecks_retained_interface_after_stopped_observation(self):
        self.complete_fixture_upgrade()
        calls = 0
        def corrupt_during_recheck(_):
            nonlocal calls
            calls += 1
            if calls == 3:
                (self.target / 'manual.alpha4/index.html').write_bytes(b'concurrent damage')
        self.stopped.side_effect = corrupt_during_recheck
        backup = self.files(self.backup)
        self.native.reset_mock()
        with self.assertRaisesRegex(ValueError, 'copies differ'):
            updater.upgrade(self.target, rollback=True, retain_upgraded_copy=True)
        self.native.assert_not_called()
        self.assertEqual(self.files(self.backup), backup)
        self.assertEqual((self.target / 'config/app.txt').read_bytes(), b'new app')

    def test_missing_and_corrupt_rollback_backup_reject_before_exchange(self):
        self.complete_fixture_upgrade()
        upgraded = self.files(self.target)
        saved = self.parent / 'disconnected-backup'
        self.backup.rename(saved)
        self.native.reset_mock()
        with self.assertRaisesRegex(ValueError, 'Missing backup'):
            updater.upgrade(self.target, rollback=True)
        self.native.assert_not_called()
        self.assertEqual(self.files(self.target), upgraded)
        saved.rename(self.backup)
        (self.backup / 'config/app.txt').write_bytes(b'corrupted previous application')
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, 'Missing or modified Alpha.4 file'):
                updater.upgrade(self.target, rollback=True)
            self.native.assert_not_called()
            self.assertEqual(self.files(self.target), upgraded)


if __name__ == '__main__':
    unittest.main()

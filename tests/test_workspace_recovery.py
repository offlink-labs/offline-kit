"""Opt-in private workspace recovery, using only small offline fixtures."""
from contextlib import contextmanager, redirect_stdout
import errno
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from scripts import recovery
from src.offline_kit.ui_memory import UIMemory


class WorkspaceRecoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / 'source'
        self.root.mkdir()
        self.backup = self.base / 'backup'
        self.restored = self.base / 'restored'
        self.contents = {
            'config/ai.json': '{}', 'projects/app/main.py': 'print("synthetic")',
            'projects/app/project.lock': 'user-owned lockfile',
            'projects/app/research.tmp': 'user-owned source',
            'knowledge/guide.txt': 'Synthetic nebularcustard recovery phrase.',
            'models/synthetic.gguf': 'synthetic model bytes, not executable',
            'maps/imports/fixture/map.pmtiles': 'synthetic map bytes',
            'media/music/fixture.flac': 'synthetic recording bytes',
            'datasets/fixture.csv': 'a,b\n1,2\n',
            'repositories/fixture/.git/config': '[core]\n',
            'installers/staged/provenance.json': '{}',
            'metadata/product/identities.json': '{}',
            'runtime/onboarding/progress.json': '{}',
            'runtime/google-client.json': '{"client_secret":"SYNTHETIC_CLIENT_ONLY"}',
            'runtime/games/saves/fixture/save.srm': 'synthetic save',
            'runtime/content/registry.json': '{"schema_version":1,"active":{},"history":[],"assets":{}}',
            'runtime/content/index.json': '{}',
            'runtime/content/objects/fixture/payload': 'synthetic installed payload',
            'runtime/content/receipts/fixture/receipt.json': '{}',
            'runtime/content/plans/fixture.json': '{}',
            'setup-state.json': '{"version":1,"phase":"ready"}',
        }
        self.kit_id = str(uuid4())
        self.contents['kit.json'] = json.dumps({'format_version': 1, 'min_reader_version': 1,
            'min_writer_version': 1, 'kit_id': self.kit_id, 'state': 'ready',
            'created_app_version': 'synthetic-test', 'sample_pack_version': None})
        for name, value in self.contents.items():
            self.write(name, value)
        memory = UIMemory(self.root)
        memory.update_settings(display_name='Synthetic preference', retention_days=3650)
        self.conversation_id = memory.save_exchange('SYNTHETIC_PROMPT', 'SYNTHETIC_ANSWER',
                                                    ['knowledge/guide.txt'], 'synthetic-model')['conversation_id']
        self.write('runtime/ui/conversations/' + self.conversation_id + '/copy.txt', 'synthetic owned artifact')
        # Use the existing Music schema owner, without starting a web service.
        from src.offline_kit.music_personal import MusicPersonal
        music = MusicPersonal(memory, None)
        with music.transaction() as con:
            con.execute('INSERT INTO music_playlists VALUES(?,?,?,?,?)', ('synthetic-list', 'Saved list', 1, '[]', 0))
            con.execute('INSERT INTO music_favorites VALUES(?)', ('synthetic-track',))
        spec = importlib.util.spec_from_file_location('recovery_fixture_index',
            Path(__file__).resolve().parents[1] / 'scripts/index.py')
        self.index = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.index)
        self.index.ROOT, self.index.DB = self.root, self.root / 'index/catalog.sqlite'
        with redirect_stdout(io.StringIO()):
            self.assertFalse(self.index.scan())
        self.excluded = ('cache/cache.bin', 'logs/log.txt', 'backups/old/manifest.json',
            'runtime/ui/diagnostics/events.json', 'runtime/ollama.pid',
            'runtime/games/saves/fixture/session.lock', 'projects/app/.venv/ignored.py',
            'src/ignored.py', 'runtime/content/operations/complete.json')
        for name in self.excluded:
            self.write(name, '{"state":"completed"}' if '/operations/' in name else 'synthetic excluded data')

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def create(self):
        return recovery.create(self.root, self.backup,
                               recovery.MountGuard(self.root, require_mount=False), scope='workspace')

    def restore(self, **kwargs):
        return recovery.restore(self.backup, self.restored,
                                recovery.MountGuard(self.base, require_mount=False), **kwargs)

    def test_roundtrip_private_state_sources_search_and_fresh_workspace_selection(self):
        expected = {str(p): (self.root / p).read_bytes()
                    for p in recovery.selected_files(self.root, scope='workspace')}
        with patch('socket.socket', side_effect=AssertionError('No network')):
            self.assertEqual(self.create(), len(expected))
            self.root.rename(self.base / 'disconnected-source')
            self.assertEqual(self.restore(acknowledge_private_data=True), len(expected))
            self.assertFalse(self.root.exists())
            for name, content in expected.items():
                self.assertEqual((self.restored / name).read_bytes(), content, name)
            for name in self.excluded:
                self.assertFalse((self.restored / name).exists(), name)
            memory = UIMemory(self.restored)
            self.assertEqual(memory.settings()['display_name'], 'Synthetic preference')
            self.assertEqual(memory.get_conversation(self.conversation_id)['messages'][0]['text'], 'SYNTHETIC_PROMPT')
            with sqlite3.connect(memory.db) as con:
                self.assertEqual(con.execute('SELECT name FROM music_playlists').fetchone()[0], 'Saved list')
                self.assertEqual(con.execute('SELECT track_id FROM music_favorites').fetchone()[0], 'synthetic-track')
            self.index.ROOT, self.index.DB = self.restored, self.restored / 'index/catalog.sqlite'
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(self.index.search('nebularcustard', json_output=True), 0)
            self.assertEqual(json.loads(output.getvalue())[0]['path'], 'knowledge/guide.txt')
            from src.offline_kit.workspace_setup import WorkspaceSetup
            resources = self.base / 'resources'
            resources.mkdir()
            engine = WorkspaceSetup(resources, require_mount=False, volume_inspector=lambda _: {
                'filesystem': 'apfs', 'external': True, 'volume_uuid': 'SYNTHETIC-RESTORE-VOLUME',
                'mount': str(self.base)})
            selected = engine.open({'path': str(self.restored)})
            self.assertEqual((self.restored / '.setup.lock').read_bytes(), b'')
            self.assertNotIn('.setup.lock', expected)
            self.assertEqual(selected['kit_id'], self.kit_id)
            self.assertEqual(selected['state'], 'ready')
            self.assertEqual(selected['volume_uuid'], 'SYNTHETIC-RESTORE-VOLUME')

    def test_active_pack_receipts_and_frozen_plan_reopen_after_restore(self):
        # Reuse the downloader's synthetic transport; no remote content runs.
        from test_content_install import ContentInstallTests
        fixture = ContentInstallTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        with redirect_stdout(io.StringIO()):
            result = fixture.install()
        self.assertEqual(result['state'], 'completed')
        recovery.create(fixture.root, self.backup,
                        recovery.MountGuard(fixture.root, require_mount=False), scope='workspace')
        fixture.root.rename(self.base / 'disconnected-pack-source')
        self.restore(acknowledge_private_data=True)
        from offline_kit.content_install import InstallStore
        from offline_kit.content_index import snapshot
        store = InstallStore(self.restored, recovery.MountGuard(self.restored, require_mount=False))
        state = snapshot(store)
        self.assertIn('reference', state['packs'])
        self.assertEqual(store.receipt(result['receipt_id'])['complete'], True)
        self.assertFalse((self.restored / 'runtime/content/staging').exists())
        self.assertFalse((self.restored / 'runtime/content/operations').exists())

    def test_private_restore_requires_acknowledgement_before_staging(self):
        self.create()
        with self.assertRaisesRegex(recovery.RecoveryError, 'older private history'):
            self.restore()
        self.assertFalse(self.restored.exists())
        self.assertEqual(list(self.base.glob('.offline-kit-restore-*')), [])
        self.assertTrue(recovery.plan(self.root, scope='workspace')['private_data'])
        self.assertEqual(json.loads((self.backup / 'manifest.json').read_text())['schema_version'], 2)

    def test_missing_backup_fails_without_destination(self):
        with self.assertRaises(OSError):
            self.restore(acknowledge_private_data=True)
        self.assertFalse(self.restored.exists())

    def test_corrupt_or_missing_payload_fails_without_destination(self):
        self.create()
        payload = self.backup / 'models/synthetic.gguf'
        payload.write_bytes(b'corrupt')
        with self.assertRaisesRegex(recovery.RecoveryError, 'checksum mismatch'):
            self.restore(acknowledge_private_data=True)
        payload.unlink()
        with self.assertRaises(OSError):
            self.restore(acknowledge_private_data=True)
        self.assertFalse(self.restored.exists())

    def test_scope_tampering_and_unclassified_path_rejected(self):
        self.create()
        path = self.backup / 'manifest.json'
        manifest = json.loads(path.read_text())
        path.write_text(json.dumps({**manifest, 'included': [*manifest['included'], 'host']}))
        with self.assertRaisesRegex(recovery.RecoveryError, 'scope'):
            recovery.verify(self.backup)
        manifest['entries'].append({'path': 'runtime/ollama.pid', 'size': 0, 'sha256': '0' * 64})
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(recovery.RecoveryError, 'Unexpected'):
            self.restore(acknowledge_private_data=True)
        self.assertFalse(self.restored.exists())

    def test_uncheckpointed_sqlite_sidecars_block_backup(self):
        for prefix in ('runtime/ui/state.sqlite', 'index/catalog.sqlite'):
            for suffix in ('-wal', '-shm', '-journal'):
                with self.subTest(prefix=prefix, suffix=suffix):
                    sidecar = self.write(prefix + suffix, 'synthetic pending SQLite work')
                    with self.assertRaisesRegex(recovery.RecoveryError, 'checkpoint SQLite'):
                        self.create()
                    self.assertFalse(self.backup.exists())
                    sidecar.unlink()

    def test_pending_content_and_map_operations_block_backup(self):
        for name, value in (('runtime/content/operations/fixture.json', '{"state":"projection_pending"}'),
                            ('runtime/content/transfers/fixture.json', '{}'),
                            ('runtime/content/staging/fixture/payload', 'pending'),
                            ('maps/staging/fixture/payload', 'pending')):
            with self.subTest(name=name):
                path = self.write(name, value)
                with self.assertRaisesRegex(recovery.RecoveryError, 'pending'):
                    self.create()
                self.assertFalse(self.backup.exists())
                path.unlink()
                # Empty per-operation folders still represent unfinished work.
                if name.endswith('/payload'):
                    path.parent.rmdir()

    def test_completed_content_records_can_be_omitted_without_pending_replay(self):
        self.write('runtime/content/operations/fixture.json', '{"state":"completed"}')
        self.write('runtime/content/transfers/fixture.json', '{}')
        self.create()
        names = {entry['path'] for entry in recovery.verify(self.backup)}
        self.assertIn('runtime/content/registry.json', names)
        self.assertNotIn('runtime/content/operations/fixture.json', names)
        self.assertNotIn('runtime/content/transfers/fixture.json', names)

    def test_ancestor_symlink_rejected_without_reading_outside_workspace(self):
        runtime = self.root / 'runtime'
        runtime.rename(self.base / 'other-runtime')
        runtime.symlink_to(self.base / 'other-runtime', target_is_directory=True)
        with self.assertRaisesRegex(recovery.RecoveryError, 'Linked workspace backup path'):
            self.create()
        self.assertFalse(self.backup.exists())

    def test_added_private_file_during_copy_blocks_publication(self):
        original = recovery._copy_file
        def copy(*args, **kwargs):
            result = original(*args, **kwargs)
            self.write('runtime/ui/new-private-file.txt', 'must not be lost')
            return result
        with patch.object(recovery, '_copy_file', side_effect=copy):
            with self.assertRaisesRegex(recovery.RecoveryError, 'source changed'):
                self.create()
        self.assertFalse(self.backup.exists())

    @staticmethod
    def file_bytes(root):
        return {p.relative_to(root).as_posix(): p.read_bytes()
                for p in root.rglob('*') if p.is_file()}

    def assert_restored_entries(self):
        for entry in recovery.verify(self.backup):
            self.assertEqual((self.restored / entry['path']).read_bytes(),
                             (self.backup / entry['path']).read_bytes(), entry['path'])
        self.assertEqual((self.restored / '.setup.lock').read_bytes(), b'')

    def test_backup_durable_transition_failures_clean_only_staging_and_retry(self):
        source = self.file_bytes(self.root)
        original_new_file = recovery._new_file
        @contextmanager
        def fail_manifest(directory, relative):
            with original_new_file(directory, relative) as fd:
                yield fd
                if str(relative) == 'manifest.json':
                    raise OSError(errno.ENOSPC, 'synthetic manifest persistence failure')
        failures = (
            ('file-sync', lambda: patch.object(recovery.os, 'fsync', side_effect=OSError(errno.ENOSPC, 'synthetic sync failure'))),
            ('manifest', lambda: patch.object(recovery, '_new_file', side_effect=fail_manifest)),
            ('publication', lambda: patch.object(recovery, '_publish', side_effect=OSError(errno.ENOSPC, 'synthetic publication failure'))),
        )
        for name, failure in failures:
            with self.subTest(transition=name):
                self.backup = self.base / ('backup-' + name)
                for _ in range(2):
                    with failure(), self.assertRaises(OSError) as raised:
                        self.create()
                    self.assertEqual(raised.exception.errno, errno.ENOSPC)
                    self.assertFalse(self.backup.exists())
                    self.assertEqual(list(self.base.glob('.offline-kit-backup-*')), [])
                    self.assertEqual(self.file_bytes(self.root), source)
                self.create()
                self.assertTrue(recovery.verify(self.backup))
                self.assertEqual(self.file_bytes(self.root), source)

    def test_restore_durable_transition_failures_preserve_backup_and_retry(self):
        self.create()
        backup = self.file_bytes(self.backup)
        source = self.file_bytes(self.root)
        original_new_file = recovery._new_file
        @contextmanager
        def fail_generated_lock(directory, relative):
            with original_new_file(directory, relative) as fd:
                yield fd
                if str(relative) == '.setup.lock':
                    raise OSError(errno.ENOSPC, 'synthetic generated lock persistence failure')
        failures = (
            ('file-sync', lambda: patch.object(recovery.os, 'fsync', side_effect=OSError(errno.ENOSPC, 'synthetic sync failure'))),
            ('generated-lock', lambda: patch.object(recovery, '_new_file', side_effect=fail_generated_lock)),
            ('publication', lambda: patch.object(recovery, '_publish', side_effect=OSError(errno.ENOSPC, 'synthetic publication failure'))),
        )
        for name, failure in failures:
            with self.subTest(transition=name):
                self.restored = self.base / ('restored-' + name)
                for _ in range(2):
                    with failure(), self.assertRaises(OSError) as raised:
                        self.restore(acknowledge_private_data=True)
                    self.assertEqual(raised.exception.errno, errno.ENOSPC)
                    self.assertFalse(self.restored.exists())
                    self.assertEqual(list(self.base.glob('.offline-kit-restore-*')), [])
                    self.assertEqual(self.file_bytes(self.backup), backup)
                    self.assertEqual(self.file_bytes(self.root), source)
                self.restore(acknowledge_private_data=True)
                self.assert_restored_entries()

    def test_error_after_backup_publication_keeps_verified_copy_and_blocks_overwrite(self):
        publish = recovery._publish
        def publish_then_interrupt(*args):
            publish(*args)
            raise KeyboardInterrupt('synthetic post-publication interruption')
        with patch.object(recovery, '_publish', side_effect=publish_then_interrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.create()
        self.assertTrue(recovery.verify(self.backup))
        backup = self.file_bytes(self.backup)
        for _ in range(2):
            with self.assertRaisesRegex(recovery.RecoveryError, 'destination already exists'):
                self.create()
            self.assertEqual(self.file_bytes(self.backup), backup)
        self.assertEqual(list(self.base.glob('.offline-kit-backup-*')), [])

    def test_error_after_restore_publication_keeps_coherent_copy_and_blocks_overwrite(self):
        self.create()
        publish = recovery._publish
        def publish_then_interrupt(*args):
            publish(*args)
            raise KeyboardInterrupt('synthetic post-publication interruption')
        with patch.object(recovery, '_publish', side_effect=publish_then_interrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.restore(acknowledge_private_data=True)
        self.assert_restored_entries()
        restored = self.file_bytes(self.restored)
        for _ in range(2):
            with self.assertRaisesRegex(recovery.RecoveryError, 'absent or empty'):
                self.restore(acknowledge_private_data=True)
            self.assertEqual(self.file_bytes(self.restored), restored)
        self.assertEqual(list(self.base.glob('.offline-kit-restore-*')), [])

    def test_source_disappears_during_backup_without_writes_to_replacement(self):
        source = self.file_bytes(self.root)
        disconnected = self.base / 'disconnected-during-backup'
        copy_file = recovery._copy_file
        def disappear(*args, **kwargs):
            result = copy_file(*args, **kwargs)
            self.root.rename(disconnected)
            self.root.mkdir()
            return result
        with patch.object(recovery, '_copy_file', side_effect=disappear):
            with self.assertRaises((recovery.RecoveryError, ValueError)):
                self.create()
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(self.file_bytes(disconnected), source)
        self.assertFalse(self.backup.exists())
        self.root.rmdir()
        disconnected.rename(self.root)
        self.create()
        self.assertTrue(recovery.verify(self.backup))

    def test_backup_disappears_during_restore_then_reconnect_retries(self):
        self.create()
        backup = self.file_bytes(self.backup)
        disconnected = self.base / 'disconnected-backup'
        copy_file = recovery._copy_file
        def disappear(*args, **kwargs):
            result = copy_file(*args, **kwargs)
            self.backup.rename(disconnected)
            return result
        with patch.object(recovery, '_copy_file', side_effect=disappear):
            with self.assertRaises(FileNotFoundError):
                self.restore(acknowledge_private_data=True)
        self.assertFalse(self.restored.exists())
        self.assertEqual(self.file_bytes(disconnected), backup)
        self.assertEqual(list(self.base.glob('.offline-kit-restore-*')), [])
        disconnected.rename(self.backup)
        self.restore(acknowledge_private_data=True)
        self.assert_restored_entries()

    def test_restore_destination_disappears_preserves_detached_staging_and_replacement(self):
        self.create()
        destination = self.base / 'destination-volume'
        destination.mkdir()
        self.restored = destination / 'kit'
        detached = self.base / 'detached-destination'
        copy_file = recovery._copy_file
        def disappear(*args, **kwargs):
            result = copy_file(*args, **kwargs)
            destination.rename(detached)
            destination.mkdir()
            return result
        with patch.object(recovery, '_copy_file', side_effect=disappear):
            with self.assertRaises((recovery.RecoveryError, ValueError)):
                self.restore(acknowledge_private_data=True)
        self.assertEqual(list(destination.iterdir()), [])
        stages = list(detached.glob('.offline-kit-restore-*'))
        self.assertEqual(len(stages), 1)
        partial = self.file_bytes(stages[0])
        self.assertTrue(partial)
        destination.rmdir()
        detached.rename(destination)
        self.restore(acknowledge_private_data=True)
        self.assert_restored_entries()
        self.assertEqual(self.file_bytes(destination / stages[0].name), partial)


if __name__ == '__main__':
    unittest.main()

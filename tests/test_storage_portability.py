"""Disposable volume-identity, relocation, and interrupted-write regressions."""
import contextlib
import importlib.util
import io
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from storage import StorageError, WorkspaceGuard, expected_mount


def load(name):
    spec = importlib.util.spec_from_file_location('portable_' + name, SCRIPTS / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StoragePortabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.mount = self.base / 'Alternate SSD é'
        self.root = self.mount / 'offline kit'
        (self.root / 'knowledge').mkdir(parents=True)
        (self.root / 'knowledge/note.txt').write_text('offline portable source')
        self.index = load('index')
        self.index.ROOT = self.root
        self.index.DB = self.root / 'index/catalog.sqlite'

    def scan(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.index.scan(**kwargs)

    def rows(self, root=None):
        with contextlib.closing(sqlite3.connect((root or self.root) / 'index/catalog.sqlite')) as con:
            return con.execute('SELECT path,body FROM files ORDER BY path').fetchall()

    def test_volume_label_is_derived_without_following_symlinks(self):
        self.assertEqual(expected_mount('/Volumes/Other SSD é/offline kit'), Path('/Volumes/Other SSD é'))
        self.assertEqual(expected_mount('/Volumes/OFFLINE-KIT 1/offline-kit'), Path('/Volumes/OFFLINE-KIT 1'))
        for path in ('/tmp/kit', '/Volumes', '/Volumes/../tmp/kit'):
            with self.subTest(path=path), self.assertRaises(StorageError):
                expected_mount(path)

    def test_guard_checks_real_mount_and_rejects_symlink_workspace(self):
        with self.assertRaisesRegex(StorageError, 'not mounted'):
            WorkspaceGuard(self.root, self.mount)
        with mock.patch.object(Path, 'is_mount', return_value=True):
            guard = WorkspaceGuard(self.root, self.mount)
            guard.check()
            link = self.mount / 'alias'
            link.symlink_to(self.root, target_is_directory=True)
            with self.assertRaisesRegex(StorageError, 'symlink'):
                WorkspaceGuard(link, self.mount)

    def test_guard_rejects_replacement_and_missing_workspace(self):
        guard = WorkspaceGuard(self.root, require_mount=False)
        parked = self.mount / 'parked'
        self.root.rename(parked)
        with self.assertRaises(StorageError):
            guard.check()
        self.root.mkdir()
        with self.assertRaisesRegex(StorageError, 'identity changed'):
            guard.check()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_missing_workspace_does_not_recreate_catalog_or_directories(self):
        self.index.ROOT = self.mount / 'absent checkout'
        self.index.DB = self.index.ROOT / 'index/catalog.sqlite'
        with self.assertRaises(self.index.StorageError):
            self.scan()
        self.assertFalse(self.index.ROOT.exists())

    def test_unreadable_scan_preserves_catalog_and_recovers(self):
        self.scan()
        before = self.rows()
        def unreadable(path, **kwargs):
            kwargs['onerror'](PermissionError('fixture denied'))
            return iter(())
        with mock.patch.object(self.index.os, 'walk', side_effect=unreadable):
            with self.assertRaises(PermissionError):
                self.scan()
        self.assertEqual(self.rows(), before)
        self.assertFalse(self.scan())

    def test_mount_loss_during_scan_never_prunes_catalog_or_writes_replacement(self):
        self.scan()
        before = self.rows()
        parked = self.mount / 'disconnected kit'
        def disconnected(path, **kwargs):
            self.root.rename(parked)
            self.root.mkdir()
            return iter(())
        with mock.patch.object(self.index.os, 'walk', side_effect=disconnected):
            with self.assertRaises(self.index.StorageError):
                self.scan()
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(self.rows(parked), before)
        self.root.rmdir()
        parked.rename(self.root)
        self.assertFalse(self.scan())
        self.assertEqual(self.rows(), before)

    def test_relocated_catalog_search_and_verify_use_relative_sources(self):
        self.scan()
        moved = self.base / 'New volume' / 'renamed checkout'
        moved.parent.mkdir()
        self.root.rename(moved)
        self.index.ROOT = moved
        self.index.DB = moved / 'index/catalog.sqlite'
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.index.search('portable', json_output=True), 0)
            self.assertEqual(self.index.verify(), 0)
        self.assertIn('knowledge/note.txt', output.getvalue())
        self.assertNotIn(str(self.root), output.getvalue())
        self.assertFalse(self.scan())

    def test_download_mount_loss_does_not_write_replacement_and_can_retry(self):
        library = load('library')
        library.ROOT = library.MOUNT_ROOT = self.root
        library.STATEFILE = self.root / 'index/library-state.json'
        state = {'assets': {}}
        asset = {'id': 'fixture', 'url': 'https://example.invalid/fixture',
                 'path': 'knowledge/download.txt', 'max_mb': 1}
        parked = self.mount / 'disconnected kit'
        class Response(io.BytesIO):
            status = 200
            headers = {'Content-Length': '7'}
            def geturl(self):
                return asset['url']
        def disconnected_read(size):
            self.root.rename(parked)
            self.root.mkdir()
            return b'fixture'
        response = Response(b'fixture')
        response.read = disconnected_read
        with mock.patch.object(library, '_request', return_value=response):
            with self.assertRaises(StorageError):
                library.download(asset, state, guard=WorkspaceGuard(self.root, require_mount=False))
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertFalse((parked / asset['path']).exists())
        self.root.rmdir()
        parked.rename(self.root)
        with mock.patch.object(library, '_request', return_value=Response(b'fixture')):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(library.download(asset, state,
                    guard=WorkspaceGuard(self.root, require_mount=False)), 7)
        self.assertEqual((self.root / asset['path']).read_bytes(), b'fixture')

    def test_backup_guard_infers_source_and_restore_target_volumes_separately(self):
        recovery = load('recovery')
        with mock.patch('scripts.storage.expected_mount', return_value=self.mount) as resolve:
            with mock.patch.object(Path, 'is_mount', return_value=True):
                guard = recovery.MountGuard(self.root)
                guard.check()
            resolve.assert_called_once_with(self.root)
        self.assertEqual(guard.mount, self.mount)
        destination = self.base / 'Replacement disk'
        destination.mkdir()
        with mock.patch('scripts.storage.expected_mount', return_value=destination) as resolve:
            with mock.patch.object(Path, 'is_mount', return_value=True):
                restore_guard = recovery.MountGuard(destination)
                restore_guard.check()
            resolve.assert_called_once_with(destination)

    def test_download_metadata_is_not_published_on_replacement_workspace(self):
        library = load('library')
        library.ROOT = library.MOUNT_ROOT = self.root
        library.STATEFILE = self.root / 'index/library-state.json'
        guard = WorkspaceGuard(self.root, require_mount=False)
        original_open = library.PinnedDirectory.open
        parked = self.mount / 'disconnected kit'
        @contextlib.contextmanager
        def replaced_after_write(directory, name, mode):
            with original_open(directory, name, mode) as handle:
                yield handle
            self.root.rename(parked)
            (self.root / 'index').mkdir(parents=True)
            library.STATEFILE.write_text('replacement state')
            library.STATEFILE.with_suffix('.tmp').write_text('replacement temporary')
        with mock.patch.object(library.PinnedDirectory, 'open', replaced_after_write):
            with self.assertRaises(StorageError):
                library.save({'assets': {}}, guard)
        self.assertEqual(library.STATEFILE.read_text(), 'replacement state')
        self.assertEqual(library.STATEFILE.with_suffix('.tmp').read_text(), 'replacement temporary')


if __name__ == '__main__':
    unittest.main()

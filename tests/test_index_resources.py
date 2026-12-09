"""Resource/workspace separation using disposable data and immutable defaults."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / 'scripts/index.py'
spec = importlib.util.spec_from_file_location('isolated_resource_index', SOURCE)
index = importlib.util.module_from_spec(spec)
spec.loader.exec_module(index)


class IndexResourceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.workspace = self.base / 'SSD library'
        self.resources = self.base / 'Application resources'
        for root in (self.workspace, self.resources):
            (root / 'config').mkdir(parents=True)
        (self.workspace / 'knowledge').mkdir()
        (self.workspace / 'knowledge/sample.md').write_text('blue travel pouch')
        self.catalog = {
            'schema_version': 2,
            'packs': [{'id': 'reference', 'description': 'synthetic sample'}],
            'sources': [{'id': 'sample', 'pack': 'reference', 'connector': 'direct_https',
                         'source_url': 'https://example.invalid/sample.md',
                         'destination': 'knowledge/sample.md', 'format': 'md',
                         'max_bytes': 1000, 'refresh_days': 1, 'license': 'synthetic-fixture'}]}
        (self.resources / 'config/library-packs.json').write_text(json.dumps(self.catalog))
        # Any accidental fallback to the SSD catalog should fail this fixture.
        (self.workspace / 'config/library-packs.json').write_text('untrusted invalid config')

    def test_scan_uses_resource_provenance_but_only_workspace_files_and_database(self):
        before = {p.relative_to(self.resources): p.read_bytes()
                  for p in self.resources.rglob('*') if p.is_file()}
        (self.resources / 'knowledge').mkdir()
        (self.resources / 'knowledge/not-user-content.txt').write_text('must not index')
        guard = index.WorkspaceGuard(self.workspace, require_mount=False)
        for rebuild in (False, True):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(index.scan(guard, root=self.workspace,
                                            resource_root=self.resources, rebuild=rebuild), 0)
        self.assertFalse((self.resources / 'index').exists())
        self.assertFalse((self.resources / 'runtime').exists())
        for path, content in before.items():
            self.assertEqual((self.resources / path).read_bytes(), content)
        with sqlite3.connect(self.workspace / 'index/catalog.sqlite') as con:
            self.assertEqual(con.execute('SELECT path,source_url,license FROM files').fetchall(),
                             [('knowledge/sample.md', 'https://example.invalid/sample.md', 'synthetic-fixture')])
            self.assertEqual(con.execute("SELECT body FROM files_fts WHERE files_fts MATCH 'pouch'").fetchone(),
                             ('blue travel pouch',))

    def test_rejects_overlapping_or_symlinked_resources_before_creating_index(self):
        for resources in (self.workspace, self.workspace / 'config', self.base):
            with self.subTest(resources=resources), self.assertRaises(index.StorageError):
                index.scan(root=self.workspace, resource_root=resources)
            self.assertFalse((self.workspace / 'index').exists())
        catalog = self.resources / 'config/library-packs.json'
        catalog.unlink()
        catalog.symlink_to(self.workspace / 'config/library-packs.json')
        with self.assertRaisesRegex(index.StorageError, 'registry is unsafe'):
            index.scan(root=self.workspace, resource_root=self.resources)
        self.assertFalse((self.workspace / 'index').exists())

    def test_cli_passes_workspace_without_rebinding_legacy_globals(self):
        legacy_root, legacy_db = index.ROOT, index.DB
        token = index.identity_token(index.path_identity(self.workspace))
        argv = ['index.py', 'rebuild', '--workspace', str(self.workspace),
                '--resource-root', str(self.resources), '--expected-workspace-identity', token]
        with mock.patch.object(index.sys, 'argv', argv), \
             mock.patch.object(index, 'WorkspaceGuard') as guard, \
             mock.patch.object(index, 'scan', return_value=0) as scan:
            self.assertEqual(index.main(), 0)
            guard.assert_called_once_with(self.workspace)
            scan.assert_called_once()
            supplied = scan.call_args.args[0]
            self.assertIsInstance(supplied, index.ExpectedWorkspaceGuard)
            self.assertIs(supplied.guard, guard.return_value)
            self.assertEqual(supplied.expected_identity, token)
            self.assertEqual(scan.call_args.kwargs, {'root':self.workspace, 'rebuild':True,
                                                    'resource_root':self.resources})
        self.assertEqual((index.ROOT, index.DB), (legacy_root, legacy_db))

    def test_cli_refuses_ambiguous_context_flags(self):
        for argv in (['index.py', 'search', 'pouch', '--workspace', str(self.workspace)],
                     ['index.py', 'run', '--resource-root', str(self.resources)],
                     ['index.py', 'run', '--workspace', str(self.workspace), '--resource-root', str(self.resources)],
                     ['index.py', 'run', '--expected-workspace-identity', '[0,0]']):
            with self.subTest(argv=argv), mock.patch.object(index.sys, 'argv', argv), \
                 contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                index.main()
            self.assertEqual(error.exception.code, 2)

    def test_child_rejects_parent_identity_mismatch_before_catalog_creation(self):
        argv = ['index.py', 'run', '--workspace', str(self.workspace),
                '--resource-root', str(self.resources), '--expected-workspace-identity', '[0,0]']
        with mock.patch.object(index.sys, 'argv', argv), \
             mock.patch.object(index, 'WorkspaceGuard') as guard, \
             mock.patch.object(index, 'scan') as scan, \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(index.main(), 1)
            guard.assert_called_once_with(self.workspace)
            scan.assert_not_called()
        self.assertFalse((self.workspace / 'index').exists())

    def test_identity_guard_rechecks_volume_uuid_on_every_check(self):
        initial = (12, 34, b'original-volume')
        replacement = (12, 34, b'replaced-volume')
        token = index.identity_token(initial)
        with mock.patch.object(index, 'path_identity', side_effect=[initial, initial, replacement]):
            guard = index.ExpectedWorkspaceGuard(mock.Mock(), self.workspace, token)
            guard.check()
            with self.assertRaisesRegex(index.StorageError, 'identity changed'):
                guard.check()


if __name__ == '__main__':
    unittest.main()

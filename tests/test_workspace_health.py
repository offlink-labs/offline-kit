"""All probe tests use only generated workspaces and the web session's identity primitive."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from offline_kit import workspace_health as health
from offline_kit.path_roles import roles
from scripts.storage import path_identity


class WorkspaceHealthTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.root = self.base / 'Example drive'
        self.db = self.root / 'index/catalog.sqlite'
        self.db.parent.mkdir(parents=True)
        self.db.write_bytes(b'never read this fixture')
        self.identity = path_identity(self.root)

    def inspect(self, scope='status'):
        result = health.inspect_workspace(self.root, self.identity, scope)
        self.assertEqual(result.keys(), {'coverage', 'capacity', 'connection', 'read_only',
                                         'catalog', 'issues'})
        self.assertNotIn(str(self.root), json.dumps(result))
        return result

    def test_metadata_only_both_modes_and_scopes(self):
        self.assertEqual(health.WORKSPACE_HEALTH_VERSION, 1)
        for mode in ('legacy', 'packaged'):
            self.assertEqual(roles(mode)['catalog'].relative, self.db.relative_to(self.root).as_posix())
        for suffix in ('-journal', '-wal', '-shm'):
            self.db.with_name(self.db.name + suffix).touch()
        def directories_only(name, flags, *args, **kwargs):
            self.assertTrue(flags & os.O_DIRECTORY)
            self.assertTrue(flags & os.O_NOFOLLOW)
            self.assertFalse(flags & (os.O_CREAT | os.O_TRUNC | os.O_RDWR | os.O_WRONLY))
            return original(name, flags, *args, **kwargs)
        original = os.open
        with patch('os.open', side_effect=directories_only), patch('builtins.open', side_effect=AssertionError):
            for scope in ('status', 'verify'):
                result = self.inspect(scope)
                self.assertEqual(result['coverage'], 'complete')
                self.assertEqual(result['catalog'], 'available')
                self.assertFalse(result['issues'])
                self.assertFalse(result['read_only'])
        with self.assertRaises(ValueError):
            self.inspect('size')

    def test_missing_catalog_preserves_capacity_and_does_not_initialize(self):
        self.db.unlink()
        self.db.parent.rmdir()
        result = self.inspect('verify')
        self.assertEqual(result['catalog'], 'missing')
        self.assertTrue(result['read_only'])
        self.assertGreater(result['capacity']['total_bytes'], 0)
        self.assertFalse(self.db.parent.exists())

    def test_links_special_files_and_aliases_are_unsafe(self):
        other = self.base / 'other'
        other.write_bytes(b'private fixture')
        for name, create in [
            ('catalog.sqlite-shm', lambda p: p.symlink_to(other)),
            ('catalog.sqlite-wal', lambda p: os.link(other, p)),
            ('catalog.sqlite-journal', os.mkfifo),
            ('CATALOG.SQLITE-WAL', lambda p: p.touch()),
        ]:
            with self.subTest(name=name):
                target = self.db.with_name(name)
                create(target)
                result = self.inspect()
                self.assertEqual(result['catalog'], 'unsafe')
                self.assertTrue(result['read_only'])
                self.assertIsNotNone(result['capacity'])
                target.unlink()
        self.db.parent.rename(self.base / 'outside')
        self.db.parent.symlink_to(self.base / 'outside')
        self.assertEqual(self.inspect()['catalog'], 'unsafe')

    def test_disconnected_swapped_or_unbound_root_has_no_capacity(self):
        self.root.rename(self.base / 'prior')
        self.assertEqual(self.inspect()['connection'], 'disconnected')
        self.root.mkdir()
        self.assertEqual(self.inspect()['connection'], 'changed')
        self.assertIsNone(self.inspect()['capacity'])
        self.identity = None
        self.assertTrue(self.inspect()['read_only'])

    def test_late_replacement_discards_observations(self):
        def swap(fd):
            info = original(fd)
            self.root.rename(self.base / 'prior')
            self.root.mkdir()
            return info
        original = os.fstatvfs
        with patch('os.fstatvfs', side_effect=swap):
            result = self.inspect('verify')
        self.assertEqual(result['connection'], 'changed')
        self.assertIsNone(result['capacity'])
        self.assertEqual(result['catalog'], 'unavailable')

    def test_verify_rechecks_catalog_identity_and_layout(self):
        original = os.fstatvfs
        def replace(fd):
            self.db.rename(self.base / 'prior')
            self.db.touch()
            return original(fd)
        with patch('os.fstatvfs', side_effect=replace):
            self.assertEqual(self.inspect('verify')['catalog'], 'unsafe')
        for marker in (health.DESCRIPTOR, health.PENDING.upper()):
            path = self.root / marker
            def activate(fd):
                path.symlink_to('unreadable')
                return original(fd)
            with patch('os.fstatvfs', side_effect=activate):
                result = self.inspect('verify')
                self.assertEqual(result['issues'][0]['code'], 'interrupted_activation')
                self.assertIsNone(result['capacity'])
            path.unlink()

    def test_activation_begun_during_index_check_hides_prior_values(self):
        original = health._catalog
        def activating(*args):
            result = original(*args)
            (self.root / health.PENDING).touch()
            return result
        with patch.object(health, '_catalog', side_effect=activating):
            result = self.inspect()
        self.assertEqual(result, health.blocked_result('interrupted_activation'))

    def test_mount_restrictions_use_same_observation_as_capacity(self):
        for scope in ('status', 'verify'):
            for flags in (os.ST_RDONLY, 0):
                volume = SimpleNamespace(f_frsize=0, f_bsize=1024, f_blocks=12,
                                         f_bavail=0, f_flag=flags)
                with self.subTest(scope=scope, flags=flags), patch(
                        'os.fstatvfs', return_value=volume) as stats:
                    result = self.inspect(scope)
                    stats.assert_called_once()
                    self.assertEqual(result['read_only'], bool(flags))
                    self.assertEqual(result['capacity'], dict(total_bytes=12288, free_bytes=0))
                    self.assertEqual(result['coverage'], 'complete')
            with patch('os.fstatvfs', side_effect=PermissionError):
                result = self.inspect(scope)
                self.assertTrue(result['read_only'])
                self.assertIsNone(result['capacity'])
                self.assertEqual(result['issues'][0]['code'], 'capacity_unknown')

    def test_probe_codes_match_the_public_contract(self):
        schema = json.loads((ROOT / 'schemas/dir-ui-observation.schema.json').read_text())
        issues = schema['properties']['issues']['items']['enum']
        for code in health._GUIDANCE:
            with self.subTest(code=code):
                self.assertIn(health._issue(code), issues)

    def test_storage_fails_closed_with_bad_volume_stats(self):
        for total, free in [(0, 0), (10, 11), (2**53, 1), (1, -1), (1, False)]:
            info = SimpleNamespace(f_frsize=1, f_blocks=total, f_bavail=free, f_flag=0)
            with self.subTest(total=total, free=free), patch('os.fstatvfs', return_value=info):
                result = self.inspect()
                self.assertIsNone(result['capacity'])
                self.assertEqual(result['coverage'], 'partial')
        self.db.unlink()
        with patch('os.fstatvfs', side_effect=PermissionError('sensitive path')):
            result = self.inspect()
            self.assertEqual([row['code'] for row in result['issues']],
                             ['catalog_missing', 'capacity_unknown'])

    def test_budget_and_permission_failures_never_return_all_clear(self):
        with patch.object(health, '_MAX_NAMES', 0):
            self.assertEqual(self.inspect(), health.blocked_result('unsupported'))
        with patch('os.scandir', side_effect=PermissionError('sensitive path')):
            result = self.inspect()
            self.assertEqual(result['issues'][0]['code'], 'access_denied')
            self.assertNotIn('sensitive', str(result))

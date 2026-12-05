"""Product contracts and bridge checks operate only on temporary fake SSDs."""
import copy
from contextlib import closing
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]
from offline_kit.product import bridge
from offline_kit.product.contracts import ContractError, validate, parse, _validate
from offline_kit.product.domain import metadata_search, normalize
from scripts.check_product_contracts import evaluate, vectors
from scripts.storage import WorkspaceGuard
from scripts import recovery
from scripts import check_release


class ProductContractTests(unittest.TestCase):
    def test_golden_vectors(self):
        for case in vectors():
            with self.subTest(case=case['id']):
                value = evaluate(case['input'])
                if 'expected' in case:
                    self.assertEqual(value, case['expected'])
                if 'expected_refs' in case:
                    self.assertEqual([[r['library_id'], r['item_id']] for r in value['refs']], case['expected_refs'])

    def test_original_mobile_v1_catalog_remains_readable(self):
        original = json.loads((ROOT / 'schemas/mobile/catalog.schema.json').read_text())
        example = json.loads((ROOT / 'schemas/mobile/catalog.example.json').read_text())
        validate('catalog', example)
        for path in (ROOT / 'docs/product/fixtures').glob('*/catalog.json'):
            catalog = json.loads(path.read_text())
            _validate(catalog, original, original)
            validate('catalog', catalog)

    def test_pagination_and_refresh(self):
        catalog = json.loads((ROOT / 'docs/product/fixtures/alpha/catalog.json').read_text())
        request = {'contract_version': 1, 'query': '', 'limit': 1}
        first = metadata_search([catalog], request)
        second = metadata_search([catalog], dict(request, offset=first['next_offset'], snapshot=first['snapshot']))
        self.assertNotEqual(first['refs'][0], second['refs'][0])
        self.assertIsNone(second['next_offset'])
        catalog['items'][1]['title'] = 'Changed'
        with self.assertRaisesRegex(ContractError, 'conflict'):
            metadata_search([catalog], dict(request, offset=1, snapshot=first['snapshot']))

    def test_depth_bytes_and_nonfinite_are_bounded(self):
        for text in ('[' * 30 + '0' + ']' * 30, '"' + 'x' * (8 * 1024 * 1024) + '"', '1e9999'):
            with self.assertRaises(ContractError):
                parse(text)

    def test_unicode_does_not_strip_accents_or_use_new_assignments(self):
        self.assertNotEqual(normalize('café'), normalize('cafe'))
        self.assertEqual(normalize('\U0001e030'), '\U0001e030')
        self.assertEqual(normalize('Σςσ'), 'σσσ')

    def test_identity_metadata_is_private_release_data(self):
        issues = check_release.inspect_sources(ROOT, [bridge.IDENTITY_PATH])
        self.assertEqual(issues, ['Private-data path included: ' + bridge.IDENTITY_PATH])


class CatalogBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'ssd'
        (self.root / 'knowledge').mkdir(parents=True)
        (self.root / 'index').mkdir()
        (self.root / 'config').mkdir()
        self.file = self.root / 'knowledge/notes.txt'
        self.file.write_text('Synthetic test text.\n')
        self.db = self.root / 'index/catalog.sqlite'
        self.index()

    def index(self, row_id=1, content_id='path:knowledge/notes.txt', path='knowledge/notes.txt'):
        with closing(sqlite3.connect(self.db)) as con:
            con.execute('CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,content_id TEXT)')
            con.execute('DELETE FROM files')
            con.execute('INSERT INTO files VALUES (?,?,?,?)', (row_id, path, 'Field Notes', content_id))
            con.commit()

    def export(self, write=False, paths=None, guard=None):
        return bridge.export_catalog(self.root, 'knowledge', paths or ['knowledge/notes.txt'],
                                     write_identities=write, guard=guard or WorkspaceGuard(self.root, require_mount=False))

    def test_preview_no_writes_then_ids_survive_reindex(self):
        before = sorted(str(p.relative_to(self.root)) for p in self.root.rglob('*'))
        self.export()
        self.assertEqual(before, sorted(str(p.relative_to(self.root)) for p in self.root.rglob('*')))
        first = self.export(True)['catalog']
        self.index(row_id=987)
        second = self.export(True)['catalog']
        self.assertEqual(first['library_id'], second['library_id'])
        self.assertEqual(first['items'][0]['id'], second['items'][0]['id'])
        self.assertEqual(first['items'][0]['revision'], second['items'][0]['revision'])
        self.assertTrue((self.root / bridge.PREVIOUS_PATH).is_file())
        self.assertFalse((self.root / 'knowledge/catalog.json').exists())

    def test_changed_bytes_increment_revision_preserve_identity(self):
        first = self.export(True)['catalog']['items'][0]
        self.file.write_text('Changed edition.\n')
        second = self.export(True)['catalog']['items'][0]
        self.assertEqual(first['id'], second['id'])
        self.assertEqual(second['revision'], '2')
        self.assertNotEqual(first['sha256'], second['sha256'])

    def test_registered_provenance_and_publisher_evidence(self):
        digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
        source = {'id': 'source-notes', 'pack': 'reference', 'connector': 'direct_https',
                  'source_url': 'https://example.invalid/notes.txt', 'destination': 'knowledge/notes.txt',
                  'license': 'Fixture', 'max_bytes': 1000, 'refresh_days': 30, 'format': 'txt',
                  'version': 'Edition 1', 'published_at': '2020-01-01T00:00:00Z',
                  'verified_at': '2026-01-01T00:00:00Z', 'publisher_sha256': digest}
        manifest = {'schema_version': 2, 'packs': [{'id': 'reference', 'description': 'Fixture'}], 'sources': [source]}
        (self.root / 'config/library-packs.json').write_text(json.dumps(manifest))
        self.index(content_id='source-notes')
        item = self.export()['catalog']['items'][0]
        self.assertEqual(item['source_id'], 'source-notes')
        self.assertEqual(item['verified_at'], source['verified_at'])
        self.assertEqual(item['published_at'], source['published_at'])
        self.assertFalse(item['publisher_sha256_verified'])
        (self.root / 'index/library-state.json').write_text(json.dumps({'assets': {'source-notes': {
            'local_sha256': digest, 'publisher_sha256_verified': True}}}))
        self.assertTrue(self.export()['catalog']['items'][0]['publisher_sha256_verified'])
        self.file.write_text('Different bytes')
        self.assertFalse(self.export()['catalog']['items'][0]['publisher_sha256_verified'])

    def test_invalid_or_incomplete_registered_source_never_becomes_personal(self):
        self.index(content_id='registered-but-registry-missing')
        with self.assertRaisesRegex(ContractError, 'conflict'):
            self.export(True)
        (self.root / 'config/library-packs.json').write_text('{}')
        with self.assertRaises(ValueError):
            self.export(True)
        self.assertFalse((self.root / 'metadata').exists())

    def test_unsafe_selections_and_symlinks_leave_sources_alone(self):
        for path in ('../secret', 'projects/private.txt', 'knowledge/.env', 'knowledge/%2e%2e/secret'):
            with self.subTest(path=path), self.assertRaises(ContractError):
                self.export(True, [path])
        original = self.file.read_bytes()
        self.file.unlink()
        outside = self.base / 'private.txt'; outside.write_bytes(original)
        self.file.symlink_to(outside)
        with self.assertRaises(OSError):
            self.export(True)
        self.assertEqual(outside.read_bytes(), original)
        self.assertFalse((self.root / 'metadata').exists())

    def test_identity_parent_symlink_rejected(self):
        outside = self.base / 'outside'; outside.mkdir()
        (self.root / 'metadata').symlink_to(outside, target_is_directory=True)
        with self.assertRaises(OSError):
            self.export(True)
        self.assertEqual(list(outside.iterdir()), [])

    def test_corrupt_empty_or_future_identity_does_not_reset_ids(self):
        self.export(True)
        path = self.root / bridge.IDENTITY_PATH
        for content in ('', 'broken', '{"schema_version":99,"libraries":[]}'):
            path.write_text(content)
            with self.subTest(content=content), self.assertRaises(ContractError):
                self.export(True)
            self.assertEqual(path.read_text(), content)

    def test_lost_identity_with_checkpoint_requires_recovery(self):
        self.export(True)
        (self.root / bridge.IDENTITY_PATH).unlink()
        with self.assertRaisesRegex(ContractError, 'conflict'):
            self.export(True)

    def test_interrupted_publication_preserves_current_identity(self):
        self.export(True)
        path = self.root / bridge.IDENTITY_PATH
        before = path.read_bytes()
        original = bridge._atomic_json
        def fail_current(fd, name, data):
            if name == 'identities.json':
                raise OSError('simulated interruption')
            return original(fd, name, data)
        with patch.object(bridge, '_atomic_json', side_effect=fail_current), self.assertRaises(OSError):
            self.export(True)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual((self.root / bridge.PREVIOUS_PATH).read_bytes(), before)
        self.export(True)

    def test_personal_move_is_not_guessed_from_hash(self):
        self.export(True)
        self.file.rename(self.root / 'knowledge/moved.txt')
        self.index(path='knowledge/moved.txt', content_id='path:knowledge/moved.txt')
        with self.assertRaisesRegex(ContractError, 'conflict'):
            self.export(True, ['knowledge/moved.txt'])

    def test_mount_change_aborts_without_identity_write(self):
        guard = WorkspaceGuard(self.root, require_mount=False)
        with patch.object(guard, 'check', side_effect=[None, RuntimeError('remounted')]), self.assertRaises(RuntimeError):
            self.export(True, guard=guard)
        self.assertFalse((self.root / 'metadata').exists())

    def test_active_sqlite_wal_refused(self):
        Path(str(self.db) + '-wal').write_bytes(b'pending')
        with self.assertRaisesRegex(ContractError, 'conflict'):
            self.export(True)

    def test_malformed_download_state_fails_without_writes(self):
        for value in ([], {'assets': []}, {'assets': {'source': None}}):
            (self.root / 'index/library-state.json').write_text(json.dumps(value))
            with self.subTest(value=value), self.assertRaises(ContractError):
                self.export(True)
        self.assertFalse((self.root / 'metadata').exists())

    def test_current_desktop_index_and_fts_remain_compatible(self):
        spec = importlib.util.spec_from_file_location('product_test_index', ROOT / 'scripts/index.py')
        index = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(index)
        self.db.unlink()
        index.ROOT, index.DB = self.root, self.db
        with redirect_stdout(io.StringIO()):
            self.assertFalse(index.scan(guard=WorkspaceGuard(self.root, require_mount=False)))
        before = self.db.read_bytes()
        catalog = self.export(True)['catalog']
        self.assertEqual(catalog['items'][0]['path'], 'notes.txt')
        self.assertEqual(self.db.read_bytes(), before)
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(index.search('Synthetic'), 0)
        self.assertIn('knowledge/notes.txt', output.getvalue())

    def test_first_publication_interruption_requires_checkpoint_recovery(self):
        original = bridge._atomic_json
        def fail_current(fd, name, data):
            if name == 'identities.json':
                raise OSError('simulated first-publication interruption')
            return original(fd, name, data)
        with patch.object(bridge, '_atomic_json', side_effect=fail_current), self.assertRaises(OSError):
            self.export(True)
        self.assertTrue((self.root / bridge.PREVIOUS_PATH).is_file())
        with self.assertRaisesRegex(ContractError, 'conflict'):
            self.export(True)

    def test_source_changed_after_hashing_aborts_publication(self):
        original = bridge.validate
        def change_source(name, value):
            result = original(name, value)
            if name == 'catalog':
                self.file.write_text('Changed after hashing')
            return result
        with patch.object(bridge, 'validate', side_effect=change_source), self.assertRaisesRegex(ContractError, 'conflict'):
            self.export(True)
        self.assertFalse((self.root / 'metadata').exists())

    def test_sqlite_view_cannot_replace_metadata_table(self):
        with closing(sqlite3.connect(self.db)) as con:
            con.execute('DROP TABLE files')
            con.execute("CREATE VIEW files AS SELECT 'knowledge/notes.txt' AS path, randomblob(999999999) AS name, '' AS content_id")
            con.commit()
        with self.assertRaises(ContractError):
            self.export(True)
        self.assertFalse((self.root / 'metadata').exists())

    def test_backup_restore_retains_identity_but_not_private_memory(self):
        first = self.export(True)['catalog']
        self.export(True)
        (self.root / 'runtime/ui').mkdir(parents=True)
        (self.root / 'runtime/ui/state.sqlite').write_text('private')
        backup = self.base / 'backup'
        guard = WorkspaceGuard(self.root, require_mount=False)
        recovery.create(self.root, backup, guard)
        entries = recovery.verify(backup)
        self.assertIn(bridge.IDENTITY_PATH, {e['path'] for e in entries})
        self.assertFalse(any(e['path'].startswith('runtime/') for e in entries))
        target = self.base / 'restored'
        recovery.restore(backup, target, guard)
        restored = json.loads((target / bridge.IDENTITY_PATH).read_text())
        self.assertEqual(restored['libraries'][0]['library_id'], first['library_id'])


if __name__ == '__main__':
    unittest.main()

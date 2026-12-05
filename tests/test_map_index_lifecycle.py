"""MAP-05 consented local index lifecycle in a disposable SSD root."""
import hashlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi import HTTPException
from offline_kit.map_index_lifecycle import IndexLifecycle
from offline_kit.web import _item_file, _root_identity


class IndexLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.region = 'pt-lisbon'
        self.edition = 'fixture-1'
        self.source = self.root / f'maps/imports/places-index/{self.region}/{self.edition}/places.sqlite'
        self.source.parent.mkdir(parents=True)
        conn = sqlite3.connect(self.source)
        conn.executescript('''CREATE TABLE places(id TEXT PRIMARY KEY,region TEXT,name TEXT,category TEXT,lon REAL,lat REAL);
            CREATE VIRTUAL TABLE names USING fts5(id UNINDEXED,name);
            INSERT INTO places VALUES ('p1','pt-lisbon','Lisboa','place',-9.1,38.7);
            INSERT INTO names VALUES ('p1','Lisboa');''')
        conn.close()
        data = self.source.read_bytes()
        self.item = {'region': self.region, 'edition': self.edition,
                     'path': f'maps/packages/places-index/{self.region}/{self.edition}/places.sqlite',
                     'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        self.manager = IndexLifecycle(self.root, _root_identity(self.root), _item_file,
                                      {self.region: self.item})
        self.installed = self.root / self.item['path']

    def tearDown(self):
        self.tmp.cleanup()

    def test_install_remove_preserves_source_and_reinstalls(self):
        with self.assertRaises(HTTPException):
            self.manager.install(self.region, False, self.item['sha256'])
        with self.assertRaises(HTTPException):
            self.manager.install(self.region, True, '0' * 64)
        result = self.manager.install(self.region, True, self.item['sha256'])
        self.assertTrue(result['installed'])
        self.assertEqual(self.installed.read_bytes(), self.source.read_bytes())
        self.assertEqual(self.manager.remove(self.region, True)['removed'], True)
        self.assertTrue(self.source.exists())
        self.assertFalse(self.installed.exists())
        self.assertTrue(self.manager.install(self.region, True, self.item['sha256'])['installed'])

    def test_changed_import_and_unsafe_target_fail_closed(self):
        self.source.write_bytes(b'changed')
        with self.assertRaises(HTTPException) as error:
            self.manager.install(self.region, True, self.item['sha256'])
        self.assertEqual(error.exception.status_code, 409)
        self.assertFalse(self.installed.exists())
        self.source.unlink()
        self.source.write_bytes(b'X' * self.item['bytes'])
        with self.assertRaises(HTTPException) as error:
            self.manager.install(self.region, True, self.item['sha256'])
        self.assertEqual(error.exception.status_code, 409)
        self.source.write_bytes(b'original')
        self.installed.parent.mkdir(parents=True)
        self.installed.symlink_to(self.source)
        with self.assertRaises(HTTPException) as error:
            self.manager.remove(self.region, True)
        self.assertEqual(error.exception.status_code, 409)
        self.assertTrue(self.source.exists())

    def test_mount_identity_change_rejected(self):
        self.manager.identity = (self.manager.identity[0], -1)
        with self.assertRaises(HTTPException) as error:
            self.manager.install(self.region, True, self.item['sha256'])
        self.assertEqual(error.exception.status_code, 503)

    def test_insufficient_storage_preserves_import(self):
        with patch('offline_kit.map_index_lifecycle.os.statvfs', return_value=SimpleNamespace(f_bavail=0, f_frsize=4096)):
            with self.assertRaises(HTTPException) as error:
                self.manager.install(self.region, True, self.item['sha256'])
        self.assertEqual(error.exception.status_code, 507)
        self.assertTrue(self.source.exists())
        self.assertFalse(self.installed.exists())

    def _update_fixture(self):
        edition = 'fixture-2'
        source = self.root / f'maps/imports/places-index/{self.region}/{edition}/places.sqlite'
        source.parent.mkdir(parents=True)
        conn = sqlite3.connect(source)
        conn.executescript('''CREATE TABLE places(id TEXT PRIMARY KEY,region TEXT,name TEXT,category TEXT,lon REAL,lat REAL);
            CREATE VIRTUAL TABLE names USING fts5(id UNINDEXED,name);
            INSERT INTO places VALUES ('p2','pt-lisbon','Lisboa Nova','place',-9.1,38.7);
            INSERT INTO names VALUES ('p2','Lisboa Nova');''')
        conn.close()
        data = source.read_bytes()
        item = {'region': self.region, 'edition': edition,
                'path': f'maps/packages/places-index/{self.region}/{edition}/places.sqlite',
                'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        self.manager = IndexLifecycle(self.root, _root_identity(self.root), _item_file,
                                      {self.region: self.item}, {self.region: {edition: item}})
        return source, item

    def test_reviewed_update_keeps_old_edition_and_rollback(self):
        source, update = self._update_fixture()
        self.manager.install(self.region, True, self.item['sha256'])
        with self.assertRaises(HTTPException):
            self.manager.update(self.region, update['edition'], True, '0' * 64)
        self.assertEqual(self.manager.active_item(self.region)[0]['edition'], self.edition)
        result = self.manager.update(self.region, update['edition'], True, update['sha256'])
        self.assertTrue(result['previous_edition_preserved'])
        self.assertEqual(self.manager.active_item(self.region)[0]['edition'], update['edition'])
        self.assertEqual(self.installed.read_bytes(), self.source.read_bytes())
        self.assertEqual((self.root / update['path']).read_bytes(), source.read_bytes())
        self.manager.rollback(self.region, True)
        self.assertEqual(self.manager.active_item(self.region)[0]['edition'], self.edition)
        self.assertTrue((self.root / update['path']).exists())

    def test_interrupted_promotion_and_bad_pointer_fall_back(self):
        _, update = self._update_fixture()
        self.manager.install(self.region, True, self.item['sha256'])
        with patch.object(self.manager, '_write_active', side_effect=OSError('simulated interruption')):
            with self.assertRaises(OSError):
                self.manager.update(self.region, update['edition'], True, update['sha256'])
        self.assertEqual(self.manager.active_item(self.region)[0]['edition'], self.edition)
        self.assertTrue((self.root / update['path']).exists())
        self.manager.update(self.region, update['edition'], True, update['sha256'])
        pointer = self.installed.parent.parent / 'active.json'
        registry = self.root / 'maps/packages/regions/registry.json'
        restarted = IndexLifecycle(self.root, _root_identity(self.root), _item_file,
                                   self.manager.catalog, self.manager.updates)
        self.assertEqual(restarted.active_item(self.region)[0], update)
        registry.unlink()  # simulate a legacy installation
        import json
        pointer.write_text(json.dumps({'edition': update['edition'], 'sha256': update['sha256']}))
        restarted.migrate(self.region, True, update['sha256'])
        pointer.write_text('{broken')
        self.assertEqual(restarted.active_item(self.region)[0], update)
        registry.unlink()
        active, recovery = self.manager.active_item(self.region)
        self.assertEqual(active['edition'], self.edition)
        self.assertEqual(recovery, 'invalid_active_pointer')

    def test_tile_registry_and_migrated_search_survive_each_others_writes(self):
        import json
        from offline_kit.map_packages import RegionPackages
        self.manager.install(self.region, True, self.item['sha256'])
        registry = self.root / 'maps/packages/regions/registry.json'
        tiles = RegionPackages(self.root, [])
        tile = {'edition': 'one', 'manifest': {'bytes': 12, 'sha256': 'a' * 64}}
        tiles._atomic_json(registry, {'tile': tile})
        self.assertEqual(self.manager.active_item(self.region)[0], self.item)
        self.assertIn('$places-index', json.loads(registry.read_text()))
        self.manager.migrate(self.region, True, self.item['sha256'])
        self.assertEqual(tiles._installed(registry), {'tile': tile})
        self.manager.remove(self.region, True)
        self.assertEqual(tiles._installed(registry), {'tile': tile})
        self.assertNotIn(self.region, json.loads(registry.read_text())['$places-index'])

    def test_update_requires_verified_previous_edition(self):
        _, update = self._update_fixture()
        with self.assertRaises(HTTPException) as missing:
            self.manager.update(self.region, update['edition'], True, update['sha256'])
        self.assertEqual(missing.exception.status_code, 409)
        self.assertFalse((self.root / update['path']).exists())


if __name__ == '__main__':
    unittest.main()

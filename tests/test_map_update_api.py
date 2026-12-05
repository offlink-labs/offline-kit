"""MAP-05 version selection and failure recovery in a disposable root."""
import hashlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi import FastAPI, HTTPException
from offline_kit.map_search import register_map_search
from offline_kit.web import _item_file, _root_identity


class VersionedSearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.region = 'fixture-region'
        self.base = self._index('one', 'Old Place')
        self.update = self._index('two', 'New Place')
        self.global_manifest = {'path': 'maps/packages/gazetteer/fixture/places.sqlite',
                           'bytes': 1, 'sha256': '0' * 64, 'edition': 'fixture'}
        self.register_routes()

    def register_routes(self):
        app = FastAPI()
        register_map_search(app, self.root, _root_identity(self.root), _item_file,
                            global_manifest=self.global_manifest,
                            regional_manifest={'packages': [self.base], 'updates': [self.update]})
        self.routes = {(route.path, method): route.endpoint for route in app.routes
                       for method in getattr(route, 'methods', set())}

    def tearDown(self):
        self.tmp.cleanup()

    def _index(self, edition, name):
        relative = f'maps/imports/places-index/{self.region}/{edition}/places.sqlite'
        source = self.root / relative
        source.parent.mkdir(parents=True)
        db = sqlite3.connect(source)
        db.executescript('''CREATE TABLE places(id TEXT PRIMARY KEY,region TEXT,name TEXT,category TEXT,lon REAL,lat REAL);
            CREATE VIRTUAL TABLE names USING fts5(id UNINDEXED,name);''')
        db.execute('INSERT INTO places VALUES (?,?,?,?,?,?)',
                   (edition, self.region, name, 'place', -9.1, 38.7))
        db.execute('INSERT INTO names VALUES (?,?)', (edition, name))
        db.commit(); db.close()
        data = source.read_bytes()
        return {'region': self.region, 'edition': edition, 'record_count': 1,
                'path': f'maps/packages/places-index/{self.region}/{edition}/places.sqlite',
                'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                'coverage': 'fixture', 'license': 'fixture', 'attribution': 'fixture'}

    def route(self, path, method='GET'):
        return self.routes[(path, method)]

    def test_update_corruption_falls_back_and_removal_recovers(self):
        prefix = '/api/maps/search/regions/{region}'
        install = self.route(prefix + '/install', 'POST')
        update = self.route(prefix + '/update', 'POST')
        rollback = self.route(prefix + '/rollback', 'POST')
        remove = self.route(prefix + '/remove', 'POST')
        search = self.route(prefix)
        install(self.region, {'consent': True, 'sha256': self.base['sha256']})
        self.assertEqual(search(self.region, 'Old')['results'][0]['name'], 'Old Place')
        update(self.region, {'edition': 'two', 'consent': True, 'sha256': self.update['sha256']})
        self.assertEqual(search(self.region, 'New')['edition'], 'two')
        updated_path = self.root / self.update['path']
        updated_path.write_bytes(b'X' * self.update['bytes'])
        recovered = search(self.region, 'Old')
        self.assertEqual(recovered['edition'], 'one')
        self.assertEqual(recovered['recovery'], 'updated_index_unavailable')
        rollback(self.region, {'consent': True})
        self.assertEqual(search(self.region, 'Old')['recovery'], None)
        remove(self.region, {'consent': True})
        with self.assertRaises(HTTPException) as missing:
            search(self.region, 'Old')
        self.assertEqual(missing.exception.status_code, 503)
        install(self.region, {'consent': True, 'sha256': self.base['sha256']})
        self.assertEqual(search(self.region, 'Old')['results'][0]['name'], 'Old Place')

    def test_selected_incompatible_update_falls_back_until_explicit_rollback(self):
        prefix = '/api/maps/search/regions/{region}'
        self.route(prefix + '/install', 'POST')(self.region, {'consent': True, 'sha256': self.base['sha256']})
        self.route(prefix + '/update', 'POST')(self.region, {'edition': 'two', 'consent': True,
                                                            'sha256': self.update['sha256']})
        self.update['schema_version'] = 4
        self.register_routes()  # restarted client can no longer read the selected edition
        listing = self.route('/api/maps/search/regions')()['indexes'][0]
        self.assertEqual(listing['selected_edition'], 'two')
        self.assertEqual(listing['edition'], 'one')
        self.assertEqual(listing['recovery'], 'incompatible_schema')
        self.assertEqual(listing['reviewed_updates'], [])
        self.assertEqual(self.route(prefix)(self.region, 'Old')['results'][0]['name'], 'Old Place')
        installed_base = self.root / self.base['path']
        moved = installed_base.rename(installed_base.with_suffix('.saved'))
        try:
            self.assertEqual(self.route('/api/maps/search/regions')()['indexes'][0]['state'], 'incompatible')
            with self.assertRaises(HTTPException) as no_fallback:
                self.route(prefix)(self.region, 'New')
            self.assertEqual(no_fallback.exception.status_code, 409)
        finally:
            moved.rename(installed_base)
        with self.assertRaises(HTTPException) as unsupported:
            self.route(prefix + '/update', 'POST')(self.region, {'edition': 'two', 'consent': True,
                                                                'sha256': self.update['sha256']})
        self.assertEqual(unsupported.exception.status_code, 409)
        self.route(prefix + '/rollback', 'POST')(self.region, {'consent': True})
        listing = self.route('/api/maps/search/regions')()['indexes'][0]
        self.assertEqual(listing['selected_edition'], 'one')
        self.assertIsNone(listing['recovery'])

    def test_incompatible_base_rejects_queries_and_install(self):
        self.base['schema_version'] = 99
        self.register_routes()
        prefix = '/api/maps/search/regions/{region}'
        self.assertEqual(self.route('/api/maps/search/regions')()['indexes'][0]['state'], 'incompatible')
        with self.assertRaises(HTTPException) as read:
            self.route(prefix)(self.region, 'Old')
        self.assertEqual(read.exception.status_code, 409)
        with self.assertRaises(HTTPException) as write:
            self.route(prefix + '/install', 'POST')(self.region, {'consent': True, 'sha256': self.base['sha256']})
        self.assertEqual(write.exception.status_code, 409)
        self.assertFalse((self.root / self.base['path']).exists())

    def test_pinned_file_with_wrong_layout_is_unavailable(self):
        import_file = self.root / self.base['path'].replace('/packages/', '/imports/')
        with sqlite3.connect(import_file) as conn:
            conn.execute('ALTER TABLE places RENAME COLUMN lon TO incompatible_longitude')
        data = import_file.read_bytes()
        self.base.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        self.register_routes()
        prefix = '/api/maps/search/regions/{region}'
        with self.assertRaises(HTTPException) as failed_install:
            self.route(prefix + '/install', 'POST')(self.region, {'consent': True, 'sha256': self.base['sha256']})
        self.assertEqual(failed_install.exception.status_code, 409)
        installed = self.root / self.base['path']
        self.assertFalse(installed.exists())
        # Simulate an older app that installed the same hash before layout checks.
        installed.parent.mkdir(parents=True, exist_ok=True)
        installed.write_bytes(data)
        self.assertEqual(self.route('/api/maps/search/regions')()['indexes'][0]['state'], 'incompatible')
        with self.assertRaises(HTTPException) as failed_read:
            self.route(prefix)(self.region, 'Old')
        self.assertEqual(failed_read.exception.status_code, 409)
        for action in ('rollback', 'migrate'):
            with self.subTest(action=action), self.assertRaises(HTTPException) as rejected:
                self.route(prefix + '/' + action, 'POST')(
                    self.region, {'consent': True, 'sha256': self.base['sha256']})
            self.assertEqual(rejected.exception.status_code, 409)

    def test_remove_recovered_update_with_incompatible_base(self):
        prefix = '/api/maps/search/regions/{region}'
        self.route(prefix + '/install', 'POST')(self.region, {'consent': True, 'sha256': self.base['sha256']})
        self.base['schema_version'] = 99
        self.register_routes()
        self.route(prefix + '/update', 'POST')(
            self.region, {'edition': 'two', 'consent': True, 'sha256': self.update['sha256']})
        self.route(prefix + '/remove', 'POST')(self.region, {'consent': True})
        self.assertFalse((self.root / self.update['path']).exists())
        listing = self.route('/api/maps/search/regions')()['indexes'][0]
        self.assertEqual((listing['edition'], listing['state']), ('one', 'incompatible'))

    def test_stale_scope_serves_verified_base_until_updated(self):
        self.base['source_snapshot_date'] = '2026-10-01'
        self.update.update(schema_version=2, source_snapshot_date='2026-11-01')
        self.register_routes()
        prefix = '/api/maps/search/regions/{region}'
        self.route(prefix + '/install', 'POST')(self.region, {'consent': True, 'sha256': self.base['sha256']})
        listing = self.route('/api/maps/search/regions')()['indexes'][0]
        self.assertEqual(listing['state'], 'stale')
        self.assertEqual(listing['latest_source_snapshot_date'], '2026-11-01')
        self.assertEqual(self.route(prefix)(self.region, 'Old')['results'][0]['name'], 'Old Place')
        self.update['schema_version'] = 99
        self.register_routes()
        self.assertEqual(self.route('/api/maps/search/regions')()['indexes'][0]['state'], 'verified')

    def test_global_schema_and_snapshot_states(self):
        location = self.root / self.global_manifest['path']
        location.parent.mkdir(parents=True)
        with sqlite3.connect(location) as conn:
            conn.executescript("""CREATE TABLE places(id, kind, name, country, admin1, lon, lat, rank);
                CREATE TABLE aliases(place_id, name);
                CREATE VIRTUAL TABLE names USING fts5(id UNINDEXED,name);
                INSERT INTO places VALUES ('city:1','city','Lisbon','Portugal','',-9.1,38.7,1);
                INSERT INTO names VALUES ('city:1','Lisbon');""")
        data = location.read_bytes()
        self.global_manifest.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                                    record_count=1, coverage='fixture', attribution='fixture', license='fixture',
                                    source_snapshot_date='2026-10-01', latest_source_snapshot_date='2026-11-01')
        self.register_routes()
        status = self.route('/api/maps/search/status')()
        self.assertTrue(status['ready'])
        self.assertEqual(status['state'], 'stale')
        self.assertEqual(self.route('/api/maps/search')('Lisbon')['results'][0]['id'], 'city:1')
        self.global_manifest['schema_version'] = 2
        self.register_routes()
        status = self.route('/api/maps/search/status')()
        self.assertFalse(status['ready'])
        self.assertEqual(status['state'], 'incompatible')
        with self.assertRaises(HTTPException) as query:
            self.route('/api/maps/search')('Lisbon')
        self.assertEqual(query.exception.status_code, 409)

    def test_mount_identity_change_fails_closed(self):
        prefix = '/api/maps/search/regions/{region}'
        self.route(prefix + '/install', 'POST')(
            self.region, {'consent': True, 'sha256': self.base['sha256']})
        moved = self.root.with_name(self.root.name + '-moved')
        self.root.rename(moved)
        self.root.mkdir()
        try:
            with self.assertRaises(HTTPException) as changed:
                self.route(prefix)(self.region, 'Old')
            self.assertEqual(changed.exception.status_code, 503)
        finally:
            self.root.rmdir()
            moved.rename(self.root)


if __name__ == '__main__':
    unittest.main()

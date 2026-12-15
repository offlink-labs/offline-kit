"""Library origins are opt-in. Legacy catalog and Search callers keep their response shape."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
try:
    from fastapi.testclient import TestClient
    from offline_kit.web import create_app
except ImportError:
    TestClient = None


@unittest.skipIf(TestClient is None, 'optional web dependencies required')
class LibraryOriginApiTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.root / 'index').mkdir()
        self.db = self.root / 'index/catalog.sqlite'
        with closing(sqlite3.connect(self.db)) as con:
            con.executescript('''
                CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,kind TEXT,
                    source_id TEXT,parse_status TEXT,duplicate_of INTEGER,sha256 TEXT,
                    size INTEGER,modified_ns INTEGER,source_url TEXT,license TEXT,
                    source_version TEXT,indexed_at REAL,body TEXT DEFAULT 'shared text');
                CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);
            ''')
        self.add_file(1, 'projects/demo/alpha.txt', 'projects')
        self.add_file(2, 'knowledge/bravo.txt')
        self.add_file(3, 'knowledge/charlie.txt')
        self.add_file(4, 'knowledge/delta.txt')
        self.client = TestClient(create_app(self.root, login_password='fixture',
                                             app_paths={'kiwix': self.root / 'missing.app'}),
                                 base_url='http://127.0.0.1')
        self.client.auth = ('kit', 'fixture')
        self.addCleanup(self.client.close)

    def add_file(self, number, path, kind='knowledge', body=b'fixture'):
        file = self.root / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(body)
        with closing(sqlite3.connect(self.db)) as con:
            con.execute('INSERT INTO files(id,path,name,kind,source_id,parse_status,sha256,size,modified_ns) '
                        'VALUES(?,?,?,?,?,?,?,?,?)', (number, path, file.name, kind, 'fixture', 'indexed',
                         hashlib.sha256(body).hexdigest(), len(body), file.stat().st_mtime_ns))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',
                        (number, file.name, path, 'shared text'))
            con.commit()

    def catalog(self, **params):
        result = self.client.get('/api/catalog', params=params)
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()

    def test_library_details_preserve_fields_and_do_not_infer_from_folder(self):
        for endpoint in ('/api/items/1', '/api/registered/app:kiwix'):
            plain = self.client.get(endpoint)
            self.assertEqual(plain.status_code, 200, plain.text)
            self.assertNotIn('origin', plain.json())
            detail = self.client.get(endpoint, params={'include_origin':True})
            self.assertEqual(detail.json(), {**plain.json(), 'origin':'unknown'})
        self.assertTrue(self.catalog(category='Apps', origin='unknown')['registered_items'])
        self.assertFalse(self.catalog(category='Apps', origin='bundled')['registered_items'])
        self.assertEqual(self.catalog(kind='projects', origin='personal')['items'], [])

    def test_shipped_sample_and_changed_file(self):
        bundle = ROOT / 'resources/sample-library'
        doc = json.loads((bundle / 'manifest.json').read_text())['documents'][0]
        self.add_file(5, doc['path'], body=(bundle / doc['file']).read_bytes())
        items = self.catalog(origin='bundled')['items']
        self.assertEqual([i['id'] for i in items], [5])
        detail = self.client.get('/api/items/5?include_origin=true').json()
        self.assertEqual(detail['origin'], 'bundled')
        self.assertFalse({'sha256','modified_ns'} & detail.keys())
        (self.root / doc['path']).write_bytes(b'changed')
        self.assertEqual(self.catalog(origin='bundled')['items'], [])
        self.assertEqual(self.client.get('/api/items/5?include_origin=true').json()['origin'], 'unknown')

    def test_combined_filters_and_identity(self):
        evidence = {1:'personal',2:'downloaded',3:'bundled',4:'unknown'}
        with patch('offline_kit.library_origin.library_origins', return_value=lambda row:evidence[row['id']]):
            for number, origin in evidence.items():
                filters = dict(q='shared', source='fixture', readiness='Ready offline',
                               category='Repos' if number==1 else 'Read', origin=origin)
                if number==1:
                    filters['kind'] = 'projects'
                page = self.catalog(**filters)
                self.assertEqual([i['id'] for i in page['items']], [number])
                self.assertEqual(page['items'][0]['origin'], origin)
                self.assertNotIn('sha256', page['items'][0])
                self.assertNotIn('modified_ns', page['items'][0])
                self.assertFalse(self.catalog(**dict(filters, source='other'))['items'])
                self.assertFalse(self.catalog(**dict(filters, readiness='Unavailable'))['items'])
                self.assertFalse(self.catalog(**dict(filters, q='absent'))['items'])
            self.assertEqual(len(self.catalog(q='shared', source='fixture', origin='all')['items']), 4)

    def test_nonmatching_rows_advance_cursor_without_consuming_page_slots(self):
        with closing(sqlite3.connect(self.db)) as con:
            con.executemany("INSERT INTO files(id,path,name,kind,parse_status) VALUES(?,?,?,'knowledge','indexed')",
                            [(i, f'knowledge/a{i}.txt', f'a{i}.txt') for i in range(10,111)])
            con.commit()
        with patch('offline_kit.library_origin.library_origins',
                   return_value=lambda row:'downloaded' if row['id'] in (2,4) else 'unknown'):
            first = self.catalog(origin='downloaded', limit=1)
            self.assertEqual((first['items'], first['next_offset']), ([],100))
            second = self.catalog(origin='downloaded', limit=1, offset=first['next_offset'])
            last = self.catalog(origin='downloaded', limit=1, offset=second['next_offset'])
            self.assertEqual([i['id'] for i in second['items']+last['items']], [2,4])
            self.assertIsNone(last['next_offset'])

    def test_default_and_search_skip_resolution(self):
        with patch('offline_kit.library_origin.library_origins', side_effect=AssertionError('unexpected read')):
            self.assertEqual(self.catalog(), self.catalog(origin='all'))
            self.assertEqual(self.client.get('/api/items/1').status_code, 200)
            self.assertNotIn('origin', self.catalog(unified=True, q='shared')['items'][0])
            for params in ({'origin':'local'}, {'origin':'bundled','unified':True}):
                self.assertEqual(self.client.get('/api/catalog', params=params).status_code, 400)


@unittest.skipIf(TestClient is None, 'optional web dependencies required')
class LegacyReaderOriginTests(unittest.TestCase):
    def test_origin_filter_preserves_item_id_position_and_bookmarks(self):
        from reader_fixture import populate
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        populate(root)  # Legacy catalog without evidence columns.
        static = root / 'dist'
        static.mkdir()
        (static / 'reader.html').write_text('fixture renderer')
        client = TestClient(create_app(root, static, app_paths={}, login_password='fixture'),
                            base_url='http://127.0.0.1')
        client.auth = ('kit', 'fixture')
        self.addCleanup(client.close)
        headers = {'origin':'http://127.0.0.1', 'x-csrf-token':client.get('/api/session').json()['csrf_token']}
        endpoint = '/api/items/1/reading-state'
        saved = client.get(endpoint).json()
        saved['location'] = 'epubcfi(/6/2!/4/2)'
        saved['bookmarks'] = [{'location':saved['location'], 'label':'Start'}]
        self.assertEqual(client.put(endpoint, headers=headers, json=saved).status_code, 200)
        before = client.get(endpoint).json()
        for origin in ('personal', 'unknown', 'all'):
            page = client.get('/api/catalog', params={'origin':origin}).json()
            self.assertEqual(1 in [item['id'] for item in page['items']], origin != 'personal')
        detail = client.get('/api/items/1?include_origin=true').json()
        self.assertEqual((detail['id'], detail['origin']), (1, 'unknown'))
        self.assertEqual(client.get(endpoint).json(), before)

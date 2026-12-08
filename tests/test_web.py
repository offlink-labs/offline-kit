"""Web API checks against a disposable catalog and content root."""
from contextlib import closing
import hashlib
import sqlite3
import json
import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
try:
    from fastapi.testclient import TestClient
    from offline_kit.web import create_app
except ImportError:
    TestClient = None
    create_app = None


@unittest.skipIf(TestClient is None, 'optional web test dependencies are not installed')
class WebTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'kit'
        (self.root / 'index').mkdir(parents=True)
        (self.root / 'knowledge').mkdir()
        (self.root / 'knowledge/guide.txt').write_text('offline guide\n' + 'safe text\n' * 30)
        (self.root / 'knowledge/fixture.zim').write_bytes(b'not real zim data')
        (self.root / 'projects/demo').mkdir(parents=True)
        (self.root / 'projects/demo/main.py').write_text('print("fixture")\n')
        self.db = self.root / 'index/catalog.sqlite'
        with closing(sqlite3.connect(self.db)) as con:
            con.executescript('''CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,kind TEXT,
                source_url TEXT,source_version TEXT,license TEXT,parse_status TEXT,indexed_at REAL,
                source_id TEXT,duplicate_of INTEGER);
                CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);
                INSERT INTO files VALUES(1,'knowledge/guide.txt','guide.txt','knowledge',
                  'https://example.invalid/guide','v1','CC0','indexed',123,'docs',NULL);
                INSERT INTO files VALUES(2,'projects/demo/main.py','main.py','projects',
                  NULL,NULL,NULL,'indexed',123,NULL,NULL);
                INSERT INTO files VALUES(3,'knowledge/fixture.zim','fixture.zim','knowledge',
                  NULL,NULL,NULL,'unsupported',123,NULL,NULL);
                INSERT INTO files_fts(rowid,name,path,body) VALUES(1,'guide.txt','knowledge/guide.txt','offline guide');''')
        self.static = self.root / 'dist'
        self.static.mkdir()
        (self.static / 'index.html').write_text('<html>local UI</html>')
        (self.static / 'assets').mkdir()
        (self.static / 'assets/app.js').write_text('console.log("local")')
        self.apps = {'retroarch': Path(self.tmp.name) / 'apps/RetroArch.app',
                     'kiwix': Path(self.tmp.name) / 'apps/Kiwix.app',
                     'vscode': Path(self.tmp.name) / 'apps/Visual Studio Code.app',
                     'onlyoffice': Path(self.tmp.name) / 'apps/ONLYOFFICE.app',
                     'libreoffice': Path(self.tmp.name) / 'apps/LibreOffice.app',
                     'vlc': Path(self.tmp.name) / 'apps/VLC.app',
                     'calibre': Path(self.tmp.name) / 'apps/calibre.app/Contents/ebook-viewer.app',
                     'preview': Path(self.tmp.name) / 'apps/Preview.app'}
        for app_path in self.apps.values():
            app_path.mkdir(parents=True)
        self.launches = []
        self.reveals = []
        self.client = TestClient(create_app(self.root, self.static, self.apps,
            self.record_launch,
            login_password='fixture-only', revealer=lambda path: self.reveals.append(path)),
            base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})

    def record_launch(self, app_reference, document_reference):
        app = next(path for path in self.apps.values() if path.exists() and path.samefile(app_reference))
        document = next(path for path in self.root.rglob('*') if path.is_file() and path.samefile(document_reference))
        self.launches.append((app, document))

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def handoff_client(self):
        app = create_app(self.root, self.static, self.apps, login_password='fixture-only')
        client = TestClient(app, base_url='http://127.0.0.1')
        client.auth = ('kit', 'fixture-only')
        self.addCleanup(client.close)
        headers = {'origin': 'http://127.0.0.1', 'x-csrf-token': client.get('/api/session').json()['csrf_token']}
        return client, headers

    @unittest.skipUnless(sys.platform == 'darwin', 'macOS signing framework required')
    def test_unsigned_named_app_refused_at_configuration_and_at_launch(self):
        client, headers = self.handoff_client()
        body = {'confirm': True, 'app_paths': {'vscode': str(self.apps['vscode'])}}
        self.assertEqual(client.put('/api/runtime', json=body, headers=headers).status_code, 403)
        response = client.post('/api/items/2/open', json={'app': 'vscode'}, headers=headers)
        self.assertEqual(response.status_code, 403)

    def test_handoff_retains_open_document_and_application_identity(self):
        client, headers = self.handoff_client()
        original = self.root / 'projects/demo/main.py'
        renamed = original.with_name('renamed.py')
        app = self.apps['vscode']
        moved_app = app.with_name('moved.app')

        def receive(key, app_reference, document_reference):
            original.rename(renamed)
            original.write_text('replacement')
            app.rename(moved_app)
            app.mkdir()
            self.assertEqual(key, 'vscode')
            self.assertTrue(app_reference.samefile(moved_app))
            self.assertTrue(document_reference.samefile(renamed))
            document_reference.write_text('edited original')

        with mock.patch('offline_kit.web.native_handoff', side_effect=receive) as handoff:
            response = client.post('/api/items/2/open', json={'app': 'vscode'}, headers=headers)
        self.assertEqual(response.status_code, 200)
        handoff.assert_called_once()
        self.assertEqual(renamed.read_text(), 'edited original')
        self.assertEqual(original.read_text(), 'replacement')

    def test_search_and_item_metadata_are_local_and_read_only(self):
        response = self.client.get('/api/search', params={'q':'offline'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['items'][0]['id'], 1)
        self.assertEqual(self.client.get('/api/items/1').json()['license'], 'CC0')
        self.assertEqual(self.client.get('/api/items/99').status_code, 404)
        self.assertEqual(self.client.post('/api/items/1').status_code, 405)

    def test_subject_category_visibility_tracks_indexed_content(self):
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("ALTER TABLE files ADD COLUMN body TEXT DEFAULT ''")
        def inventory():
            response = self.client.get('/api/categories')
            self.assertEqual(response.status_code, 200, response.text)
            return {item['name']: item for item in response.json()['categories']}

        initial = inventory()
        self.assertFalse(initial['Programming']['visible'])
        self.assertFalse(initial['Medical']['visible'])
        self.assertTrue(initial['Read']['visible'])
        self.assertEqual(initial['Kiwix']['count'], 1)
        self.assertEqual(initial['Read']['count'], 2)
        paths = ['knowledge/programming/python.zip', 'knowledge/data-science/numpy.html',
                 'knowledge/programming-extra/other.html', 'knowledge/programming/python.zip.part',
                 'knowledge/medical/guide.pdf', 'knowledge/medical/copy.pdf']
        with closing(sqlite3.connect(self.db)) as con:
            for item_id, path in enumerate(paths, 10):
                (self.root / path).parent.mkdir(parents=True, exist_ok=True)
                (self.root / path).write_bytes(b'fixture content')
                con.execute("INSERT INTO files(id,path,name,kind,source_url,source_version,license,parse_status,indexed_at,source_id,duplicate_of) VALUES(?,?,?,'knowledge',NULL,NULL,NULL,'unsupported',123,NULL,?)",
                            (item_id, path, Path(path).name, 14 if item_id == 15 else None))
            con.commit()
        populated = inventory()
        self.assertEqual(populated['Programming']['count'], 2)
        self.assertTrue(populated['Programming']['visible'])
        self.assertEqual(populated['Medical']['count'], 1)
        self.assertTrue(populated['Medical']['visible'])
        # Searching for an absent term must not hide populated categories.
        self.client.get('/api/catalog', params={'q': 'no-such-title', 'category': 'Medical'})
        self.assertEqual(inventory(), populated)
        for scope in ('all', 'folder'):
            response = self.client.get('/api/catalog', params={'category': 'Programming', 'scope': scope})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual({item['path'] for item in response.json()['items']}, set(paths[:2]))
        medical = self.client.get('/api/items/14').json()
        self.assertEqual(medical['categories'], ['Medical', 'Docs', 'Read'])
        # Simulate the catalog's completed removal refresh.
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("DELETE FROM files WHERE path LIKE 'knowledge/medical/%'")
            con.commit()
        self.assertFalse(inventory()['Medical']['visible'])

    def test_subject_import_destinations_and_all_zip_routing(self):
        headers = {'origin': 'http://127.0.0.1',
                   'x-csrf-token': self.client.get('/api/session').json()['csrf_token']}
        for category, name, expected in [('Medical', 'reference.pdf', 'knowledge/medical/reference.pdf'),
                                         ('Global Info', 'contacts.txt', 'knowledge/global-info/contacts.txt'),
                                         ('All', 'reference.zip', 'knowledge/programming/reference.zip')]:
            response = self.client.put('/api/library/files', content=b'fixture',
                headers={**headers, 'x-library-category': category, 'x-file-name': name})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()['path'], expected)
            self.assertTrue((self.root / expected).is_file())

    def test_catalog_categories_readiness_and_sources(self):
        def ids(**params):
            response = self.client.get('/api/catalog', params=params)
            self.assertEqual(response.status_code, 200)
            return {x['id'] for x in response.json()['items']}
        self.assertEqual(ids(category='Repos'), {2})
        self.assertEqual(ids(category='Kiwix'), {3})
        self.assertEqual(ids(category='Read'), {1, 3})
        self.assertEqual(ids(source='docs'), {1})
        self.apps['kiwix'].rmdir()
        self.assertEqual(ids(category='Kiwix', readiness='App needed'), {3})
        self.assertEqual(ids(category='Kiwix', readiness='Ready offline'), set())
        item = self.client.get('/api/items/3').json()
        self.assertFalse(item['preview_available'])
        self.assertEqual(item['readiness'], 'App needed')
        self.assertIsNone(item['source_verified_at'])
        self.assertEqual(self.client.get('/api/catalog', params={'category':'made-up'}).status_code, 400)
        self.assertEqual(self.client.get('/api/catalog', params={'readiness':'green'}).status_code, 400)

    def test_map_package_assets_are_hidden_from_all_content_surfaces(self):
        files = [
            (10, 'maps/packages/global-overview/fonts/Noto Sans Regular/0-255.pbf'),
            (11, 'maps/packages/global-overview/text/256-511.pbf'),
            (12, 'maps/raw/region.osm.pbf'),
            (13, 'maps/text/512-767.pbf'),
            (14, 'maps/packages/global-overview/world.pmtiles'),
            (15, 'maps/packages/global-overview/internal.txt'),
        ]
        with closing(sqlite3.connect(self.db)) as con:
            for item_id, relative in files:
                path = self.root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'fixture')
                con.execute('INSERT INTO files(id,path,name,kind,parse_status) VALUES(?,?,?,?,?)',
                            (item_id, relative, path.name, 'maps', 'indexed' if item_id == 15 else 'unsupported'))
            con.execute("UPDATE files SET source_id='map-package-only' WHERE id=15")
            con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(15,'internal.txt','maps/packages/global-overview/internal.txt','packagesecretmarker')")
            con.commit()
        for params in ({'category': 'Maps'}, {}):
            response = self.client.get('/api/catalog', params=params)
            self.assertEqual(response.status_code, 200)
            ids = {item['id'] for item in response.json()['items']}
            self.assertIn(12, ids)
            self.assertNotIn(10, ids)
            self.assertNotIn(11, ids)
            self.assertNotIn(13, ids)
            self.assertNotIn(14, ids)
            self.assertNotIn(15, ids)
            self.assertNotIn('map-package-only', response.json()['sources'])
        self.assertEqual(self.client.get('/api/search', params={'q': 'packagesecretmarker'}).json()['items'], [])
        self.assertNotIn(15, {item['id'] for item in self.client.get('/api/search').json()['items']})
        self.assertNotIn(15, {item['id'] for item in self.client.get('/api/home').json()['ready']})
        self.assertEqual(self.client.get('/api/items/15').status_code, 404)
        self.assertEqual(self.client.get('/api/items/15/preview').status_code, 404)

    def test_catalog_snippets_missing_files_and_pagination(self):
        data = self.client.get('/api/catalog', params={'q':'offline'}).json()
        self.assertEqual(data['items'][0]['id'], 1)
        self.assertIn('offline', data['items'][0]['excerpt'])
        self.assertEqual(data['items'][0]['size'], (self.root/'knowledge/guide.txt').stat().st_size)
        (self.root/'knowledge/guide.txt').unlink()
        data = self.client.get('/api/catalog', params={'readiness':'Unavailable'}).json()
        self.assertEqual([x['id'] for x in data['items']], [1])
        self.assertFalse(data['items'][0]['locate_available'])
        page = self.client.get('/api/catalog', params={'limit':1}).json()
        self.assertEqual(len(page['items']), 1)
        self.assertIsNotNone(page['next_offset'])
        next_page = self.client.get('/api/catalog', params={'limit':1,'offset':page['next_offset']}).json()
        self.assertNotEqual(page['items'][0]['id'], next_page['items'][0]['id'])

    def test_readiness_pagination_can_continue_past_a_batch_without_matches(self):
        with sqlite3.connect(self.db) as con:
            for number in range(100):
                con.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                            (number+10,f'knowledge/absent-{number}.txt',f'absent-{number:03}.txt','knowledge',None,None,None,'indexed',123,'paged',None))
            con.execute('INSERT INTO files VALUES(200,?,?,?,?,?,?,?,?,?,?)',
                        ('knowledge/guide.txt','zzz-guide.txt','knowledge',None,None,None,'indexed',123,'paged',None))
        first=self.client.get('/api/catalog',params={'source':'paged','readiness':'Ready offline'}).json()
        self.assertEqual(first['items'],[])
        self.assertEqual(first['next_offset'],100)
        second=self.client.get('/api/catalog',params={'source':'paged','readiness':'Ready offline','offset':100}).json()
        self.assertEqual([value['id'] for value in second['items']],[200])
        self.assertIsNone(second['next_offset'])

    def test_locate_requires_confirmation_origin_and_safe_file(self):
        headers = {'origin':'http://127.0.0.1','x-csrf-token':self.client.get('/api/session').json()['csrf_token']}
        self.assertEqual(self.client.post('/api/items/1/locate',json={'confirm':True}).status_code,403)
        self.assertEqual(self.client.post('/api/items/1/locate',json={'confirm':False},headers=headers).status_code,400)
        response = self.client.post('/api/items/1/locate',json={'confirm':True},headers=headers)
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.reveals,[self.root/'knowledge/guide.txt'])
        (self.root/'knowledge/guide.txt').unlink()
        (self.root/'knowledge/guide.txt').symlink_to('/etc/hosts')
        self.assertEqual(self.client.post('/api/items/1/locate',json={'confirm':True},headers=headers).status_code,404)
        self.assertEqual(len(self.reveals),1)

    def test_category_file_import_on_disposable_root(self):
        token = self.client.get('/api/session').json()['csrf_token']
        headers = {'origin': 'http://127.0.0.1', 'x-csrf-token': token,
                   'x-library-category': 'Read', 'x-file-name': 'book.pdf'}
        response = self.client.put('/api/library/files', content=b'fixture', headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['path'], 'knowledge/read/book.pdf')
        self.assertEqual((self.root / 'knowledge/read/book.pdf').read_bytes(), b'fixture')
        self.assertEqual(self.client.put('/api/library/files', content=b'other', headers=headers).status_code, 409)
        for filename in ('music.mp3', '../escape.pdf'):
            self.assertEqual(self.client.put('/api/library/files', content=b'fixture',
                headers={**headers, 'x-file-name': filename}).status_code, 400)
        response = self.client.put('/api/library/files', content=b'music',
            headers={**headers, 'x-library-category': 'Music', 'x-file-name': 'song.mp3'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['path'], 'knowledge/music/song.mp3')
        self.assertEqual((self.root / 'knowledge/music/song.mp3').read_bytes(), b'music')
        outside = Path(self.tmp.name) / 'outside'
        outside.mkdir()
        (self.root / 'knowledge/movies').symlink_to(outside, target_is_directory=True)
        response = self.client.put('/api/library/files', content=b'video',
            headers={**headers, 'x-library-category': 'Movies', 'x-file-name': 'film.mp4'})
        self.assertEqual(response.status_code, 503)
        self.assertFalse((outside / 'film.mp4').exists())

    def test_user_zim_copy_and_confirmed_delete_on_disposable_root(self):
        (self.root / 'config').mkdir()
        (self.root / 'config/library-packs.json').write_text(json.dumps({
            'schema_version': 2,
            'packs': [{'id': 'test', 'description': 'Fixture'}],
            'sources': [],
        }))
        token = self.client.get('/api/session').json()['csrf_token']
        authorized = {'origin': 'http://127.0.0.1', 'x-csrf-token': token}
        payload = b'Disposable ZIM copy fixture; not a real archive.'
        upload_headers = {**authorized, 'x-file-name': 'fixture-copy.zim',
                          'content-type': 'application/octet-stream'}
        response = self.client.put('/api/library/zim', content=payload, headers=upload_headers)
        self.assertEqual(response.status_code, 200)
        copied = self.root / 'knowledge/kiwix/fixture-copy.zim'
        self.assertEqual(copied.read_bytes(), payload)
        self.assertEqual(response.json()['sha256'], hashlib.sha256(payload).hexdigest())
        self.assertEqual(self.client.put('/api/library/zim', content=payload,
                                         headers=upload_headers).status_code, 409)
        self.assertEqual(copied.read_bytes(), payload)
        self.assertEqual(self.client.put('/api/library/zim', content=payload,
                                         headers={**upload_headers, 'x-file-name': '../escape.zim'}).status_code, 400)
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("INSERT INTO files VALUES(4,'knowledge/kiwix/fixture-copy.zim',"
                        "'fixture-copy.zim','knowledge',NULL,NULL,NULL,'unsupported',123,NULL,NULL)")
            con.commit()
        self.assertTrue(self.client.get('/api/items/4').json()['delete_available'])
        url = '/api/items/4'
        self.assertEqual(self.client.request('DELETE', url, json={'confirm': True}).status_code, 403)
        self.assertTrue(copied.exists())
        self.assertEqual(self.client.request('DELETE', url, json={'confirm': False},
                                             headers=authorized).status_code, 400)
        self.assertTrue(copied.exists())
        self.assertEqual(self.client.request('DELETE', url, json={'confirm': True},
                                             headers=authorized).status_code, 200)
        self.assertFalse(copied.exists())
        self.assertTrue((self.root / 'knowledge/guide.txt').exists())

    def test_missing_registered_content_offers_only_a_review_handoff(self):
        (self.root/'config').mkdir()
        (self.root/'config/library-packs.json').write_text(json.dumps({
            'schema_version':2,'packs':[{'id':'reference','description':'Fixture reference pack'}],
            'sources':[{'id':'guide','pack':'reference','connector':'direct_https',
                'source_url':'https://example.invalid/guide.txt','destination':'knowledge/guide.txt',
                'format':'txt','max_bytes':1000,'estimated_bytes':500,'refresh_days':30,'license':'CC0'}]}))
        (self.root/'knowledge/guide.txt').unlink()
        item=self.client.get('/api/items/1').json()
        self.assertEqual(item['readiness'],'Download needed')
        self.assertEqual(item['download_pack'],'reference')
        self.assertFalse(item['locate_available'])
        self.assertEqual(self.launches,[])

    def test_registered_apps_and_installers_are_distinct_and_guarded(self):
        (self.root/'config').mkdir()
        (self.root/'installers').mkdir()
        (self.root/'installers/viewer.pkg').write_bytes(b'fixture only')
        (self.root/'config/provisioning.json').write_text(json.dumps({'schema_version':1,'artifacts':[
            {'id':'viewer','kind':'host_tool','path':'installers/viewer.pkg','version':'1','license':'Not recorded'},
            {'id':'escape','kind':'runtime','path':'../outside.pkg','version':'1'}]}))
        data = self.client.get('/api/catalog',params={'category':'Apps'}).json()
        records={x['id']:x for x in data['registered_items']}
        self.assertEqual(records['app:kiwix']['app_state'],'Installed app')
        self.assertEqual(records['installer:viewer']['app_state'],'Installer staged')
        self.assertFalse(records['installer:escape']['locate_available'])
        headers={'origin':'http://127.0.0.1','x-csrf-token':self.client.get('/api/session').json()['csrf_token']}
        self.assertEqual(self.client.post('/api/registered/installer:viewer/locate',json={'confirm':True},headers=headers).status_code,200)
        self.assertEqual(self.reveals,[self.root/'installers/viewer.pkg'])
        self.assertEqual(self.client.post('/api/registered/installer:escape/locate',json={'confirm':True},headers=headers).status_code,404)
        (self.root/'installers/viewer.pkg').unlink()
        (self.root/'installers/viewer.pkg').symlink_to('/etc/hosts')
        self.assertEqual(self.client.post('/api/registered/installer:viewer/locate',json={'confirm':True},headers=headers).status_code,404)
        original=self.root/'config/provisioning.json'
        original.rename(self.root/'outside-registry.json')
        original.symlink_to(self.root/'outside-registry.json')
        unsafe=self.client.get('/api/catalog',params={'category':'Apps'}).json()
        self.assertTrue(unsafe['warnings'])
        self.assertTrue(all(value['entry_type']=='app' for value in unsafe['registered_items']))

    def test_home_uses_available_files_and_guarded_recent_history(self):
        response = self.client.get('/api/home')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(response.json()['recent'], [])
        self.assertEqual({x['id'] for x in response.json()['ready']}, {1, 2, 3})
        self.assertEqual(self.client.post('/api/items/1/recent').status_code, 403)
        headers = {'origin': 'http://127.0.0.1',
                   'x-csrf-token': self.client.get('/api/session').json()['csrf_token']}
        self.assertEqual(self.client.post('/api/items/1/recent', headers=headers).status_code, 200)
        self.assertEqual(self.client.get('/api/home').json()['recent'][0]['id'], 1)
        # Reindexing must not let a recycled catalog ID resume a different file.
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE files SET path='projects/demo/main.py',kind='projects' WHERE id=1")
        self.assertEqual(self.client.get('/api/home').json()['recent'], [])
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE files SET path='knowledge/guide.txt',kind='knowledge' WHERE id=1")
        self.apps['kiwix'].rmdir()
        (self.root / 'knowledge/guide.txt').unlink()
        data = self.client.get('/api/home').json()
        self.assertEqual(data['recent'], [])
        self.assertEqual([x['id'] for x in data['ready']], [2])
        self.assertEqual(self.client.post('/api/items/1/recent', headers=headers).status_code, 404)

    def test_home_omits_unsafe_files_and_browse_validates_empty_query(self):
        (self.root / 'knowledge/guide.txt').unlink()
        (self.root / 'knowledge/guide.txt').symlink_to('/etc/hosts')
        self.assertNotIn(1, [x['id'] for x in self.client.get('/api/home').json()['ready']])
        self.assertEqual(self.client.get('/api/search', params={'kind': '../escape'}).status_code, 400)
        items = self.client.get('/api/search', params={'kind': 'projects'}).json()['items']
        self.assertEqual([x['id'] for x in items], [2])
        self.db.unlink()
        self.assertEqual(self.client.get('/api/home').status_code, 503)

    def test_search_rejects_bad_kind_and_does_not_interpret_query_as_sql(self):
        self.assertEqual(self.client.get('/api/search', params={'q':'offline', 'kind':'../projects'}).status_code, 400)
        self.assertEqual(self.client.get('/api/search', params={'q':'" OR 1=1 --'}).status_code, 200)

    def test_missing_catalog_and_bundle_report_readiness(self):
        self.db.unlink()
        self.assertEqual(self.client.get('/api/health').json()['status'], 'catalog_missing')
        self.assertEqual(self.client.get('/api/search', params={'q':'offline'}).status_code, 503)
        (self.static / 'index.html').unlink()
        self.assertEqual(self.client.get('/').status_code, 503)

    def test_html_uses_local_content_policy(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn("default-src 'self'", response.headers['content-security-policy'])
        self.assertIn("frame-ancestors 'none'", response.headers['content-security-policy'])
        self.assertEqual(response.headers['x-frame-options'], 'DENY')
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(self.client.get('/api/items/1').headers['cache-control'], 'no-store')
        self.assertEqual(self.client.get('/assets/app.js').status_code, 200)
        self.assertEqual(self.client.get('/assets/../index.html').status_code, 404)

    def test_other_host_cannot_read_catalog(self):
        response = self.client.get('/api/items/1', headers={'host': 'offline-kit.example'})
        self.assertEqual(response.status_code, 400)

    def test_bounded_text_preview_and_unsupported_format(self):
        record = self.client.get('/api/items/1').json()
        self.assertTrue(record['preview_available'])
        response = self.client.get('/api/items/1/preview')
        self.assertEqual(response.status_code, 200)
        self.assertIn('offline guide', response.json()['text'])
        self.assertFalse(response.json()['truncated'])
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertFalse(self.client.get('/api/items/3').json()['preview_available'])
        self.assertEqual(self.client.get('/api/items/3/preview').status_code, 415)
        (self.root / 'knowledge/guide.txt').write_text('a' * 70_000)
        response = self.client.get('/api/items/1/preview')
        self.assertEqual(len(response.json()['text']), 64_000)
        self.assertTrue(response.json()['truncated'])
        (self.root / 'knowledge/guide.txt').write_text('a' * 512_001)
        self.assertEqual(self.client.get('/api/items/1/preview').status_code, 413)

    def test_preview_rejects_symlink_and_catalog_traversal(self):
        outside = Path(self.tmp.name) / 'outside.txt'
        outside.write_text('private')
        (self.root / 'knowledge/link.txt').symlink_to(outside)
        outside_dir = Path(self.tmp.name) / 'outside-dir'
        outside_dir.mkdir()
        (outside_dir / 'secret.txt').write_text('private')
        (self.root / 'knowledge/escape').symlink_to(outside_dir, target_is_directory=True)
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("INSERT INTO files VALUES(4,'knowledge/link.txt','link.txt','knowledge',NULL,NULL,NULL,'indexed',123,NULL,NULL)")
            con.execute("INSERT INTO files VALUES(5,'knowledge/../outside.txt','outside.txt','knowledge',NULL,NULL,NULL,'indexed',123,NULL,NULL)")
            con.execute("INSERT INTO files VALUES(6,'knowledge/escape/secret.txt','secret.txt','knowledge',NULL,NULL,NULL,'indexed',123,NULL,NULL)")
            con.commit()
        self.assertEqual(self.client.get('/api/items/4/preview').status_code, 404)
        self.assertEqual(self.client.get('/api/items/5/preview').status_code, 403)
        self.assertEqual(self.client.get('/api/items/6/preview').status_code, 404)

    def test_handoff_requires_named_app_same_origin_and_csrf(self):
        item = self.client.get('/api/items/2').json()
        self.assertEqual(item['handoffs'], [{'app':'vscode','label':'Open in VS Code','available':True}])
        token = self.client.get('/api/session').json()['csrf_token']
        url = '/api/items/2/open'
        body = {'app':'vscode'}
        self.assertEqual(self.client.post(url, json=body).status_code, 403)
        headers = {'origin':'http://127.0.0.1', 'x-csrf-token': token}
        self.assertEqual(self.client.post(url, json=body, headers={'origin':'https://evil.example', 'x-csrf-token':token}).status_code, 403)
        self.assertEqual(self.client.post(url, json=body, headers={**headers, 'sec-fetch-site':'cross-site'}).status_code, 403)
        self.assertEqual(self.client.post(url, json={'app':'other'}, headers=headers).status_code, 400)
        self.assertEqual(self.client.post('/api/items/1/open', json=body, headers=headers).status_code, 400)
        self.assertEqual(self.launches, [])
        response = self.client.post(url, json=body, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.launches, [(self.apps['vscode'], self.root / 'projects/demo/main.py')])
        self.apps['kiwix'].rmdir()
        self.assertEqual(self.client.post('/api/items/3/open', json={'app':'kiwix'}, headers=headers).status_code, 503)

    def test_google_copy_requires_confirmation_and_unchanged_source(self):
        import hashlib
        import time
        (self.root/'projects/demo/report.docx').write_bytes(b'original')
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("INSERT INTO files VALUES(4,'projects/demo/report.docx','report.docx','projects',NULL,NULL,NULL,'unsupported',123,NULL,NULL)")
            con.commit()
        drive = self.client.app.state.google_drive
        drive.token, drive.account, drive.expires = 'test-token', 'fixture@example.invalid', time.time()+60
        calls = []
        drive.transport = lambda *args, **kwargs: calls.append((args,kwargs)) or {'id':'new-copy'}
        headers={'origin':'http://127.0.0.1','x-csrf-token':self.client.get('/api/session').json()['csrf_token']}
        url='/api/items/4/google/upload'
        body={'confirm':True,'sha256':hashlib.sha256(b'original').hexdigest(),'account':drive.account}
        self.assertEqual(self.client.post(url,json=body).status_code,403)
        self.assertEqual(self.client.post(url,json={**body,'confirm':False},headers=headers).status_code,400)
        self.assertEqual(self.client.post(url,json={**body,'sha256':'wrong'},headers=headers).status_code,409)
        self.assertEqual(self.client.post('/api/items/2/google/preview',headers=headers).status_code,400)
        self.assertEqual(calls,[])
        preview=self.client.post('/api/items/4/google/preview',headers=headers).json()
        self.assertEqual(preview['account'],drive.account)
        self.assertEqual(preview['sha256'],body['sha256'])
        self.assertEqual(self.client.post(url,json=body,headers=headers).status_code,200)
        self.assertEqual(len(calls),1)
        self.assertEqual((self.root/'projects/demo/report.docx').read_bytes(),b'original')

    def test_microsoft_handoffs_match_office_document_types(self):
        from offline_kit.web import _handoff_names
        for extension, app in [('docx','word'),('doc','word'),('odt','word'),('xlsx','excel'),('xls','excel'),('ods','excel'),('pptx','powerpoint'),('ppt','powerpoint'),('odp','powerpoint')]:
            self.assertEqual(_handoff_names('projects', 'demo/file.' + extension), ('onlyoffice','libreoffice',app))
        self.assertEqual(_handoff_names('projects', 'demo/file.pdf'), ('preview',))

    def test_catalog_names_all_configured_apps(self):
        items = self.client.get('/api/catalog', params={'category':'Apps'}).json()['registered_items']
        names = {item['id']: item['name'] for item in items}
        self.assertEqual(names['app:onlyoffice'], 'ONLYOFFICE')
        self.assertEqual(names['app:libreoffice'], 'LibreOffice')
        self.assertEqual(names['app:vlc'], 'VLC')

    def test_office_documents_prefer_onlyoffice_with_libreoffice_fallback(self):
        (self.root / 'projects/demo/report.docx').write_bytes(b'fixture document')
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("INSERT INTO files VALUES(4,'projects/demo/report.docx','report.docx','projects',NULL,NULL,NULL,'unsupported',123,NULL,NULL)")
            con.commit()
        item = self.client.get('/api/items/4').json()
        self.assertEqual(item['handoffs'], [
            {'app':'onlyoffice','label':'Open in ONLYOFFICE','available':True},
            {'app':'libreoffice','label':'Open in LibreOffice','available':True},
            {'app':'word','label':'Open in Word','available':False}])
        self.assertFalse(item['preview_available'])
        token = self.client.get('/api/session').json()['csrf_token']
        headers = {'origin':'http://127.0.0.1','x-csrf-token':token}
        response = self.client.post('/api/items/4/open',json={'app':'libreoffice'},headers=headers)
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.launches,[(self.apps['libreoffice'],self.root/'projects/demo/report.docx')])
        self.assertEqual(self.client.post('/api/items/2/open',json={'app':'libreoffice'},headers=headers).status_code,400)
        self.assertEqual(self.client.post('/api/items/4/open',json={'app':'onlyoffice'},headers=headers).status_code,200)
        self.assertEqual(self.launches[-1],(self.apps['onlyoffice'],self.root/'projects/demo/report.docx'))
        self.assertEqual(self.client.post('/api/items/2/open',json={'app':'onlyoffice'},headers=headers).status_code,400)
        self.apps['onlyoffice'].rmdir()
        item = self.client.get('/api/items/4').json()
        self.assertEqual(next(x['app'] for x in item['handoffs'] if x['available']), 'libreoffice')
        self.assertEqual(item['readiness'], 'Ready offline')
        self.assertEqual(self.client.post('/api/items/4/open',json={'app':'onlyoffice'},headers=headers).status_code,503)
        self.apps['libreoffice'].rmdir()
        self.assertEqual(self.client.get('/api/items/4').json()['readiness'], 'App needed')

    def test_game_boy_handoff(self):
        token = self.client.get('/api/session').json()['csrf_token']
        headers = {'origin': 'http://127.0.0.1', 'x-csrf-token': token}
        paths = ('knowledge/games/Tobu Tobu Girl.gb', 'knowledge/games/µCity.gbc',
                 'knowledge/games/other.iso', 'knowledge/other.gb')
        for item_id, path in enumerate(paths, 4):
            game = self.root / path
            game.parent.mkdir(exist_ok=True)
            game.write_bytes(b'fixture game')
            with closing(sqlite3.connect(self.db)) as con:
                con.execute("INSERT INTO files VALUES(?,?,?,'knowledge',NULL,NULL,NULL,'unsupported',123,NULL,NULL)",
                            (item_id, path, game.name))
                con.commit()
            response = self.client.post(f'/api/items/{item_id}/open', headers=headers, json={'app':'retroarch'})
            self.assertEqual(response.status_code, 200 if item_id < 6 else 400)
        self.assertEqual(self.launches, [(self.apps['retroarch'], self.root / path) for path in paths[:2]])
        self.assertFalse(self.client.get('/api/items/4').json()['handoffs'][0]['available'])
        with mock.patch('offline_kit.web.verified_core', return_value=b'verified fixture'):
            item = self.client.get('/api/items/4').json()
            self.assertEqual(item['readiness'], 'Ready offline')
            self.assertTrue(item['handoffs'][0]['available'])
        self.apps['retroarch'].rmdir()
        self.assertEqual(self.client.get('/api/items/4').json()['readiness'], 'App needed')

    def test_vlc_handoff_is_limited_to_supported_library_media_files(self):
        (self.root / 'knowledge/music').mkdir(parents=True)
        (self.root / 'knowledge/movies').mkdir(parents=True)
        (self.root / 'knowledge/games').mkdir(parents=True)
        fixtures = [
            (4, 'knowledge/music/sample.mp3', 'sample.mp3'),
            (5, 'knowledge/movies/sample.mkv', 'sample.mkv'),
            (6, 'knowledge/games/sample.rom', 'sample.rom'),
            (7, 'knowledge/other/sample.mp3', 'sample.mp3'),
        ]
        with closing(sqlite3.connect(self.db)) as con:
            for item_id, path, name in fixtures:
                (self.root / path).parent.mkdir(parents=True, exist_ok=True)
                (self.root / path).write_bytes(b'fixture media')
                con.execute('INSERT INTO files VALUES(?,?,?,\'knowledge\',NULL,NULL,NULL,\'unsupported\',123,NULL,NULL)',
                            (item_id, path, name))
            con.commit()
        for item_id, _, _ in fixtures[:2]:
            item = self.client.get(f'/api/items/{item_id}').json()
            self.assertEqual(item['handoffs'], [{'app':'vlc','label':'Open in VLC','available':True}])
            self.assertFalse(item['preview_available'])
        self.apps['vlc'].rmdir()
        missing = self.client.get('/api/items/4').json()
        self.assertEqual(missing['readiness'], 'App needed')
        self.assertEqual(missing['ready_action'], 'Install or configure VLC to play this media file.')
        self.apps['vlc'].mkdir()
        self.assertEqual(self.client.get('/api/items/6').json()['handoffs'], [])
        self.assertEqual(self.client.get('/api/items/7').json()['handoffs'], [])
        token = self.client.get('/api/session').json()['csrf_token']
        headers = {'origin':'http://127.0.0.1','x-csrf-token':token}
        for item_id, path, _ in fixtures[:2]:
            response = self.client.post(f'/api/items/{item_id}/open',json={'app':'vlc'},headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(self.launches[-1],(self.apps['vlc'],self.root/path))
        self.assertEqual(self.client.post('/api/items/6/open',json={'app':'vlc'},headers=headers).status_code,400)
        self.assertEqual(self.client.post('/api/items/7/open',json={'app':'vlc'},headers=headers).status_code,400)
        self.assertEqual(self.client.post('/api/items/2/open',json={'app':'vlc'},headers=headers).status_code,400)

    def test_reader_signature_requirements(self):
        from offline_kit.web import native_handoff
        with mock.patch('offline_kit.web.subprocess.run') as run:
            native_handoff('preview', Path('/System/Applications/Preview.app'))
            self.assertEqual(run.call_args.args[0][-1], 'anchor apple and identifier "com.apple.Preview"')
            native_handoff('calibre', self.apps['calibre'])
            requirement = run.call_args.args[0][-1]
            self.assertIn('anchor apple generic', requirement)
            self.assertIn('certificate leaf[subject.OU] = "NTY7FVCEKP"', requirement)
            self.assertIn('identifier "com.calibre-ebook.ebook-viewer"', requirement)

    def test_external_readers_in_docs_and_read(self):
        headers = {'origin': 'http://127.0.0.1',
                   'x-csrf-token': self.client.get('/api/session').json()['csrf_token']}
        fixtures = []
        with closing(sqlite3.connect(self.db)) as con:
            for folder in ('docs', 'read'):
                (self.root / 'knowledge' / folder).mkdir()
                for suffix, app in (('epub', 'calibre'), ('mobi', 'calibre'), ('PDF', 'preview')):
                    item_id = 4 + len(fixtures)
                    path = f'knowledge/{folder}/book.{suffix}'
                    (self.root / path).write_bytes(b'fixture book')
                    con.execute("INSERT INTO files VALUES(?,?,?,'knowledge',NULL,NULL,NULL,'unsupported',123,NULL,NULL)",
                                (item_id, path, Path(path).name))
                    fixtures.append((item_id, path, app))
            con.commit()
        for item_id, path, app in fixtures:
            item = self.client.get(f'/api/items/{item_id}').json()
            self.assertEqual(item['handoffs'], [{'app': app, 'label': 'Open in ' + ('Calibre' if app == 'calibre' else 'Preview'), 'available': True}])
            self.assertEqual(item['readiness'], 'Ready offline')
            self.assertIn('Docs', item['categories'])
            self.assertIn('Read', item['categories'])
            response = self.client.post(f'/api/items/{item_id}/open', json={'app': app}, headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(self.launches[-1], (self.apps[app], self.root / path))
            other = 'preview' if app == 'calibre' else 'calibre'
            self.assertEqual(self.client.post(f'/api/items/{item_id}/open', json={'app': other}, headers=headers).status_code, 400)
        for category in ('Docs', 'Read'):
            items = self.client.get('/api/catalog', params={'category': category, 'scope': 'folder'}).json()['items']
            self.assertEqual(len(items), 3)
        self.apps['calibre'].rmdir()
        missing = self.client.get('/api/items/4').json()
        self.assertEqual(missing['readiness'], 'App needed')
        self.assertIn('Install Calibre', missing['ready_action'])
        self.assertEqual(self.client.post('/api/items/4/open', json={'app': 'calibre'}, headers=headers).status_code, 503)
        self.apps['calibre'].mkdir()
        self.assertEqual(self.client.get('/api/items/4').json()['readiness'], 'Ready offline')
        self.assertEqual(self.client.post('/api/items/4/open', json={'app': 'calibre'}).status_code, 403)
        (self.root / fixtures[0][1]).unlink()
        (self.root / fixtures[0][1]).symlink_to(self.static / 'index.html')
        self.assertNotEqual(self.client.post('/api/items/4/open', json={'app': 'calibre'}, headers=headers).status_code, 200)

    def test_mount_replacement_fails_closed(self):
        old_root = Path(self.tmp.name) / 'old-kit'
        self.root.rename(old_root)
        self.root.mkdir()
        # Browser-session storage rejects the replaced mount before any API handler.
        for endpoint in ('/api/health', '/api/home', '/api/items/1/preview'):
            response = self.client.get(endpoint)
            self.assertEqual(response.status_code, 503, endpoint)
            self.assertIn('SSD mount changed', response.json()['detail'])
            self.assertNotIn('set-cookie', response.headers)
        self.assertFalse((self.root / 'runtime').exists())
        self.assertTrue((old_root / 'knowledge/guide.txt').is_file())

    def test_symlinked_catalog_is_refused(self):
        other = Path(self.tmp.name) / 'other.sqlite'
        self.db.rename(other)
        self.db.symlink_to(other)
        response = self.client.get('/api/items/1/preview')
        self.assertEqual(response.status_code, 503)
        self.assertIn('unsafe', response.json()['detail'])
        self.assertEqual(self.client.get('/api/health').json()['status'], 'catalog_unsafe')

    def test_symlinked_catalog_directory_is_refused(self):
        other = self.root / 'index-original'
        self.db.parent.rename(other)
        (self.root / 'index').symlink_to(other, target_is_directory=True)
        response = self.client.get('/api/items/1/preview')
        self.assertEqual(response.status_code, 503)
        self.assertIn('unsafe', response.json()['detail'])
        self.assertEqual(self.client.get('/api/health').json()['status'], 'catalog_unsafe')

    def test_view_installed_app_in_finder_reveals_without_launching(self):
        route = '/api/registered/app:kiwix/locate'
        self.assertEqual(self.client.post(route, json={'confirm': True}).status_code, 403)
        headers = {'origin': 'http://127.0.0.1',
                   'x-csrf-token': self.client.get('/api/session').json()['csrf_token']}
        self.assertEqual(self.client.post(route, json={'confirm': True}, headers=headers).status_code, 200)
        self.assertEqual(self.reveals, [self.apps['kiwix']])
        self.assertEqual(self.launches, [])
        self.apps['kiwix'].rmdir()
        self.assertEqual(self.client.post(route, json={'confirm': True}, headers=headers).status_code, 404)
        self.assertEqual(len(self.reveals), 1)

    def test_existing_catalog_hides_glyphs_and_application_source(self):
        hidden = [
            'maps/packages/global-overview/fonts/Noto Sans/0-255.pbf',
            'projects/offline-lab/main.py',
            'repositories/offline-kit/src/main.py',
            'knowledge/docs/OFFLINK-Docs-PDF-verification.pdf',
        ]
        with closing(sqlite3.connect(self.db)) as con:
            for item_id, path in enumerate(hidden, 20):
                name = 'hiddenfixture'
                con.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                            (item_id, path, name, path.split('/')[0], None, None, None,
                             'unsupported', 123, None, None))
                con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',
                            (item_id, name, path, name))
        for endpoint in ('/api/catalog?q=hiddenfixture', '/api/search?q=hiddenfixture'):
            self.assertEqual(self.client.get(endpoint).json()['items'], [])
        self.assertFalse({item['path'] for item in self.client.get('/api/catalog').json()['items']} & set(hidden))
        for item_id in range(20, 24):
            self.assertEqual(self.client.get(f'/api/items/{item_id}').status_code, 404)

    def test_app_provenance_and_installed_version(self):
        import plistlib
        for app_path in self.apps.values():
            (app_path / 'Contents').mkdir()
            (app_path / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleShortVersionString':'2.3.4','CFBundleVersion':'123'}))
        items = self.client.get('/api/catalog?category=Apps').json()['registered_items']
        for item in items:
            self.assertTrue(item['website_url'].startswith('https://'))
            self.assertTrue(item['download_url'].startswith('https://') if item['download_url'] else item['id'] == 'app:preview')
            self.assertTrue(item['license'])
            self.assertTrue(item['license_url'].startswith('https://'))
            self.assertEqual(item['source_version'], '2.3.4')
        path = self.apps['kiwix'] / 'Contents/Info.plist'
        path.write_bytes(plistlib.dumps({'CFBundleVersion':'456'}))
        self.assertEqual(self.client.get('/api/registered/app:kiwix').json()['source_version'], '456')
        path.write_bytes(b'<?xml version="1.0"?><plist><dict>')
        self.assertIsNone(self.client.get('/api/registered/app:kiwix').json()['source_version'])
        path.write_bytes(b'not a plist')
        self.assertIsNone(self.client.get('/api/registered/app:kiwix').json()['source_version'])
        path.unlink()
        path.symlink_to(self.apps['vscode'] / 'Contents/Info.plist')
        self.assertIsNone(self.client.get('/api/registered/app:kiwix').json()['source_version'])
        path.unlink()
        path.write_bytes(b'a' * 1_000_001)
        self.assertIsNone(self.client.get('/api/registered/app:kiwix').json()['source_version'])

    def test_linux_bundle_path_does_not_use_macos_alias(self):
        from offline_kit.web import _app_version
        with mock.patch('offline_kit.web.sys.platform', 'linux'), \
             mock.patch('offline_kit.web.os.open', side_effect=[10, OSError('fixture stop')]) as opened, \
             mock.patch('offline_kit.web.os.close'):
            self.assertIsNone(_app_version(Path('/tmp/example.app')))
        self.assertEqual(opened.call_args_list[1].args[0], 'tmp')

    def test_app_metadata_covers_supported_apps_and_tools(self):
        from offline_kit.web import APP_METADATA, DEFAULT_APP_PATHS
        # Metadata may also cover apps enabled by newer integrated checkouts.
        self.assertLessEqual(set(DEFAULT_APP_PATHS), set(APP_METADATA['apps']))
        manifest = json.loads((Path(__file__).resolve().parents[1] / 'config/provisioning.json').read_text())
        for artifact in manifest['artifacts']:
            if artifact['kind'] in {'host_tool', 'runtime'}:
                self.assertIn(artifact['id'], APP_METADATA['installers'])

    def test_category_folder_scope_and_expansion(self):
        folder = self.root / 'knowledge/docs/nested'
        folder.mkdir(parents=True)
        (folder / 'guide.txt').write_text('local guide')
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("INSERT INTO files VALUES(4,'knowledge/docs/nested/guide.txt','guide.txt','knowledge',NULL,NULL,NULL,'indexed',123,NULL,NULL)")
            con.commit()
        scoped = self.client.get('/api/catalog?category=Docs&scope=folder&limit=1').json()
        self.assertEqual([item['id'] for item in scoped['items']], [4])
        self.assertIsNone(scoped['next_offset'])
        self.assertEqual(scoped['registered_items'], [])
        expanded = self.client.get('/api/catalog?category=Docs&scope=all').json()
        self.assertEqual({item['id'] for item in expanded['items']}, {1, 4})
        self.assertEqual(self.client.get('/api/catalog?category=Music&scope=folder').json()['items'], [])
        self.assertEqual(self.client.get('/api/catalog?scope=folder').status_code, 400)
        self.assertEqual(self.client.get('/api/catalog?scope=invalid').status_code, 400)

    def test_category_formats_apply_to_folder_and_see_more(self):
        from offline_kit.web import CATEGORY_FORMATS, _category_accepts
        for category, rule in CATEGORY_FORMATS.items():
            for extension in rule['extensions']:
                self.assertTrue(_category_accepts('example' + extension.upper(), category))
            self.assertFalse(_category_accepts('example.unknown', category))
        with closing(sqlite3.connect(self.db)) as con:
            for item_id, path in enumerate(['knowledge/docs/not-text.txt.exe',
                                          'knowledge/elsewhere/not-text.exe',
                                          'knowledge/docs/notes.TXT'], 10):
                file = self.root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text('fixture')
                con.execute('INSERT INTO files VALUES(?,?,?,?,NULL,NULL,NULL,?,123,NULL,NULL)',
                            (item_id, path, file.name, 'knowledge', 'indexed'))
            con.commit()
        for scope in ['folder', 'all']:
            items = self.client.get('/api/catalog', params={'category':'Docs', 'scope':scope}).json()['items']
            ids = {item['id'] for item in items}
            self.assertIn(12, ids)
            self.assertTrue(ids.isdisjoint({10, 11}))

    def test_large_text_explains_preview_limit(self):
        (self.root / 'knowledge/guide.txt').write_text('a' * 512_001)
        item = self.client.get('/api/items/1').json()
        self.assertEqual(item['readiness'], 'Limited support')
        self.assertIn('512,000-byte text preview limit', item['ready_action'])
        self.assertFalse(item['preview_available'])

    def test_vlc_handoff_is_limited_to_supported_media_files(self):
        (self.root / 'media/music').mkdir(parents=True)
        (self.root / 'media/movies').mkdir(parents=True)
        (self.root / 'media/games').mkdir(parents=True)
        fixtures = [
            (4, 'media/music/sample.mp3', 'sample.mp3'),
            (5, 'media/movies/sample.mkv', 'sample.mkv'),
            (6, 'media/games/sample.rom', 'sample.rom'),
        ]
        with closing(sqlite3.connect(self.db)) as con:
            for item_id, path, name in fixtures:
                (self.root / path).write_bytes(b'fixture media')
                con.execute('INSERT INTO files VALUES(?,?,?,\'media\',NULL,NULL,NULL,\'unsupported\',123,NULL,NULL)',
                            (item_id, path, name))
            con.commit()
        for item_id, _, _ in fixtures[:2]:
            item = self.client.get(f'/api/items/{item_id}').json()
            self.assertEqual(item['handoffs'], [{'app':'vlc','label':'Open in VLC','available':True}])
            self.assertFalse(item['preview_available'])
        self.apps['vlc'].rmdir()
        missing = self.client.get('/api/items/4').json()
        self.assertEqual(missing['readiness'], 'App needed')
        self.assertEqual(missing['ready_action'], 'Install or configure VLC to play this media file.')
        self.apps['vlc'].mkdir()
        self.assertEqual(self.client.get('/api/items/6').json()['handoffs'], [])
        token = self.client.get('/api/session').json()['csrf_token']
        headers = {'origin':'http://127.0.0.1','x-csrf-token':token}
        for item_id, path, _ in fixtures[:2]:
            response = self.client.post(f'/api/items/{item_id}/open',json={'app':'vlc'},headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(self.launches[-1],(self.apps['vlc'],self.root/path))
        self.assertEqual(self.client.post('/api/items/6/open',json={'app':'vlc'},headers=headers).status_code,400)
        self.assertEqual(self.client.post('/api/items/2/open',json={'app':'vlc'},headers=headers).status_code,400)


if __name__ == '__main__': unittest.main()

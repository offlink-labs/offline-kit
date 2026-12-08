import base64
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from fastapi.testclient import TestClient

from offline_kit.mobi_metadata import mobi_metadata
from offline_kit.launcher_sessions import LauncherSessions
from offline_kit.runtime_context import RuntimeContext
from offline_kit.ui_memory import UIMemory
from offline_kit.web import create_app
from reader_fixture import epub, mobi, populate


class BooksTests(unittest.TestCase):
    authorization = {'Authorization': 'Basic ' + base64.b64encode(b'kit:fixture').decode()}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        populate(self.root)
        self.static = self.root / 'dist'
        self.static.mkdir()
        for file in ('reader.html', 'index.html'):
            (self.static / file).write_text('fixture')
        self.app = create_app(self.root, self.static, app_paths={}, login_password='fixture',
                              cli_reader_ports=(8027, 8028))
        self.app_url = 'http://127.0.0.1:8027'
        self.client = TestClient(self.app, base_url=self.app_url, headers=self.authorization)
        self.addCleanup(self.client.close)
        self.csrf = {'Origin': self.app_url, 'X-CSRF-Token': self.client.get('/api/session').json()['csrf_token']}

    def test_shell_is_served_only_by_the_renderer_listener(self):
        self.assertEqual(self.client.get('/api/session').json()['reader_origin'], 'http://127.0.0.1:8028')
        self.assertEqual(self.client.get('/reader').status_code, 403)
        self.assertIn('frame-src http://127.0.0.1:8028;', self.client.get('/').headers['content-security-policy'])
        with TestClient(self.app, base_url='http://127.0.0.1:8028') as renderer:
            page = renderer.get('/reader')
            self.assertEqual(page.status_code, 200)
            self.assertIn('frame-ancestors http://127.0.0.1:8027', page.headers['content-security-policy'])
            self.assertNotIn('www-authenticate', page.headers)
            self.assertEqual(renderer.get('/api/books', headers=self.authorization).status_code, 403)
            self.assertEqual(renderer.get('/reader', headers={'Host': 'localhost:8028'}).status_code, 403)

    def test_default_http_port_accepts_the_browser_host_header(self):
        app = create_app(self.root, self.static, app_paths={}, login_password='fixture',
                         cli_reader_ports=(80, 8028))
        with TestClient(app, base_url='http://127.0.0.1:80', headers=self.authorization) as client:
            response = client.get('/api/session', headers={'Host': '127.0.0.1'})
            self.assertEqual(response.json()['reader_origin'], 'http://127.0.0.1:8028')
        with TestClient(app, base_url='http://127.0.0.1:8028') as renderer:
            self.assertEqual(renderer.get('/reader', headers={'Origin': 'http://127.0.0.1'}).status_code, 200)

    def test_books_import_preserves_destinations_and_uses_read_category(self):
        url = '/api/books/import'
        header = {**self.csrf, 'X-File-Name': 'Copy%20of%20field.EPUB', 'X-Library-Category': 'Music'}
        content = epub()
        self.assertEqual(self.client.put(url, content=content, headers={'X-File-Name': 'field.epub'}).status_code, 403)
        response = self.client.put(url, content=content, headers=header)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['path'], 'knowledge/read/Copy of field.EPUB')
        target = self.root / response.json()['path']
        self.assertEqual(self.client.put(url, content=b'other', headers=header).status_code, 409)
        self.assertEqual(target.read_bytes(), content)
        for filename in ('guide.pdf', 'music.mp3', 'directory%2Fnotes.mobi'):
            self.assertEqual(self.client.put(url, content=b'fixture', headers={**header, 'X-File-Name': filename}).status_code, 400)
        self.assertEqual(self.client.put(url, content=b'', headers=header).status_code, 413)
        self.assertEqual(self.client.put(url, content=b'x', headers={**header, 'Content-Length': str(32 * 1024**2 + 1)}).status_code, 413)
        with patch('os.fstatvfs') as space:
            space.return_value.f_bavail = 0
            space.return_value.f_frsize = 1024
            no_space = self.client.put(url, content=mobi(), headers={**header, 'X-File-Name': 'new.mobi'})
        self.assertEqual(no_space.status_code, 507)
        self.assertFalse((target.parent / 'new.mobi').exists())
        self.assertEqual(list(target.parent.glob('*.upload.part')), [])

    def test_packaged_allowlist_grants_only_books_uploads(self):
        fixture = self.root / 'packaged'
        fixture.mkdir()
        workspace = fixture / 'kit'
        workspace.mkdir()
        populate(workspace)
        resources = Path(__file__).resolve().parents[1]
        runtime = RuntimeContext(resources, workspace, fixture / 'state', self.static, require_mount=False)
        sessions = LauncherSessions(8029, reader_port=8030)
        app = create_app(runtime_context=runtime, launcher_sessions=sessions)
        token = sessions.consume(sessions.handoff().split('#')[1])
        with TestClient(app, base_url=sessions.origin) as client:
            auth = {'Authorization': f'Bearer {token}'}
            csrf = client.get('/api/session', headers=auth).json()['csrf_token']
            headers = {**auth, 'Origin': sessions.origin, 'X-CSRF-Token': csrf, 'X-File-Name': 'portable.MOBI'}
            self.assertEqual(client.put('/api/library/files', content=mobi(), headers=headers).status_code, 503)
            self.assertEqual(client.put('/api/books/import', content=b'fixture', headers={**headers, 'X-File-Name': 'other.pdf'}).status_code, 400)
            result = client.put('/api/books/import', content=mobi(), headers=headers)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual((workspace / result.json()['path']).read_bytes(), mobi())
            runtime.invalidate()
            self.assertIn(client.put('/api/books/import', content=mobi(), headers={**headers, 'X-File-Name': 'new.mobi'}).status_code, (401, 503))
            self.assertFalse((workspace / 'knowledge/read/new.mobi').exists())

    def test_title_author_pagination_and_stale_resume(self):
        from contextlib import closing
        with closing(sqlite3.connect(self.root / 'index/catalog.sqlite')) as db, db:
            db.executescript('''ALTER TABLE files ADD COLUMN size INTEGER;
                ALTER TABLE files ADD COLUMN modified_ns INTEGER;
                CREATE TABLE book_tags(path TEXT,size INTEGER,modified_ns INTEGER,title TEXT,authors TEXT);
                UPDATE files SET size=12,modified_ns=34 WHERE id=1;
                INSERT INTO book_tags VALUES('knowledge/read/field.epub',12,34,'Field Notes','["Renée Writer"]');''')
        self.assertEqual(self.client.get('/api/books', params={'q': 'RENÉE field'}).json()['items'][0]['title'], 'Field Notes')
        page = self.client.get('/api/books', params={'limit': 1}).json()
        self.assertEqual(page['next_offset'], 1)
        self.assertNotEqual(page['items'][0]['id'], self.client.get('/api/books', params={'offset': 1, 'limit': 1}).json()['items'][0]['id'])
        state = self.client.get('/api/items/1/reading-state').json()
        state.update(location='fixture-position', chapter='Trail notes', fraction=.42)
        self.assertEqual(self.client.put('/api/items/1/reading-state', json=state, headers=self.csrf).status_code, 200)
        shelf = self.client.get('/api/books', params={'q': 'no-match', 'in_progress': True}).json()
        self.assertEqual(shelf['items'], [])
        self.assertEqual((shelf['resume']['id'], shelf['resume']['chapter'], shelf['resume']['fraction']), (1, 'Trail notes', .42))
        self.assertNotIn('book_path', self.client.get('/api/items/1/reading-state').json())
        (self.root / 'knowledge/read/field.epub').write_bytes(b'replacement')
        self.assertIsNone(self.client.get('/api/books').json()['resume'])

    def test_pre_ebk_positions_remain_resumable_without_invented_progress(self):
        state = self.client.get('/api/items/2/reading-state').json()
        old = {key: state[key] for key in ('version', 'bookmarks', 'preferences')}
        UIMemory(self.root).save_reading_state(state['version'], {**old, 'location': 'saved-position'})
        shelf = self.client.get('/api/books', params={'in_progress': True}).json()
        self.assertEqual([book['id'] for book in shelf['items']], [2])
        self.assertIsNone(shelf['resume']['fraction'])
        self.assertEqual(self.client.get('/api/items/2/reading-state').json()['location'], 'saved-position')

    def test_mobi_metadata_reads_local_title_and_handles_missing_cover(self):
        with (self.root / 'knowledge/read/notes.mobi').open('rb') as source:
            self.assertEqual(mobi_metadata(source, cover=True), ('MOBI notes', [], None))

    def test_epub_cover_is_a_bounded_authenticated_raster(self):
        png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a6XQAAAAASUVORK5CYII=')
        path = self.root / 'knowledge/read/field.epub'
        with zipfile.ZipFile(path) as archive:
            members = {name: archive.read(name) for name in archive.namelist()}
        members['book.opf'] = members['book.opf'].replace(b'<manifest>', b'<manifest><item id="cover" href="cover.png" properties="cover-image"/>')
        with zipfile.ZipFile(path, 'w') as archive:
            for name, data in {**members, 'cover.png': png}.items():
                archive.writestr(name, data)
        response = self.client.get('/api/items/1/book-cover')
        self.assertEqual((response.status_code, response.headers['content-type'], response.content), (200, 'image/png', png))
        self.assertEqual(self.client.get('/api/items/2/book-cover').status_code, 404)
        with TestClient(self.app, base_url=self.app_url) as guest:
            self.assertEqual(guest.get('/api/items/1/book-cover').status_code, 401)

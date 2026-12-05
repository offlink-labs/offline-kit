"""Music acceptance against generated tones on a disposable fake SSD."""
import base64
import hashlib
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / 'src')]
from fastapi.testclient import TestClient
from offline_kit.web import create_app
from music_fixture import populate, tone


class MusicTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='music-test-')
        self.root = Path(self.temp.name) / 'kit'
        populate(self.root)
        self.app = create_app(self.root, app_paths={}, login_password='fixture-only')
        self.client = self.make_client(self.app)
        self.headers = {'origin': 'http://127.0.0.1', 'x-csrf-token': self.client.get('/api/session').json()['csrf_token']}

    def make_client(self, app):
        token = base64.b64encode(b'kit:fixture-only').decode()
        return TestClient(app, base_url='http://127.0.0.1', headers={'Authorization': 'Basic ' + token})

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def scan(self):
        response = self.client.post('/api/music/scan', headers=self.headers)
        self.assertEqual(response.status_code, 202, response.text)
        for _ in range(200):
            status = self.client.get('/api/music/scan').json()
            if status['state'] != 'running':
                return status
            time.sleep(.01)
        self.fail('Scan timed out')

    def tracks(self, q=''):
        return self.client.get('/api/music/tracks', params={'q': q}).json()['items']

    def test_import_scan_search_and_source_integrity(self):
        raw = tone(2)
        response = self.client.put('/api/library/files', headers={**self.headers, 'x-file-name': 'Second.wav', 'x-library-category': 'Music'}, content=raw)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.scan()['state'], 'completed')
        track = self.tracks('Second')[0]
        self.assertTrue(track['playable'])
        self.assertEqual(track['duration_ms'], 2000)
        self.assertEqual((self.root / 'knowledge/music/Second.wav').read_bytes(), raw)
        self.assertEqual(self.client.get(f"/api/music/tracks/{track['track_id']}/audio").content, raw)
        self.assertEqual(self.client.put('/api/library/files', headers={**self.headers, 'x-file-name': 'Second.wav', 'x-library-category': 'Music'}, content=b'overwrite').status_code, 409)

    def test_ranges_head_and_authentication(self):
        self.assertEqual(self.scan()['state'], 'completed')
        track = self.tracks()[0]
        url = f"/api/music/tracks/{track['track_id']}/audio"
        raw = self.client.get(url).content
        for value, expected in [('bytes=0-15', raw[:16]), ('bytes=-12', raw[-12:]), ('bytes=100-', raw[100:])]:
            response = self.client.get(url, headers={'range': value})
            self.assertEqual(response.status_code, 206)
            self.assertEqual(response.content, expected)
            self.assertEqual(int(response.headers['content-length']), len(expected))
        for value in ['bytes=99999999-', 'bytes=4-2', 'bytes=-0', 'bytes=0-2,4-6', 'bytes=-', 'nope']:
            response = self.client.get(url, headers={'range': value})
            self.assertEqual(response.status_code, 416)
            self.assertEqual(response.headers['content-range'], f'bytes */{len(raw)}')
        response = self.client.head(url, headers={'range': 'bytes=0-15'})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.content, b'')
        self.assertEqual(response.headers['content-length'], '16')
        self.assertEqual(response.headers['cache-control'], 'no-store')
        with TestClient(self.app, base_url='http://127.0.0.1') as anonymous:
            self.assertEqual(anonymous.get(url).status_code, 401)
        self.assertEqual(self.client.get(url, headers={'origin': 'http://evil.invalid'}).status_code, 403)
        self.assertEqual(self.client.post('/api/music/scan').status_code, 403)

    def test_rebuild_remount_and_copies_preserve_identity(self):
        self.assertEqual(self.scan()['state'], 'completed')
        first = self.tracks()[0]['track_id']
        self.assertEqual(self.scan()['state'], 'completed')
        self.assertEqual(self.tracks()[0]['track_id'], first)
        raw = (self.root / 'knowledge/music/Field Notes/Morning Light.wav').read_bytes()
        (self.root / 'knowledge/music/Copy.wav').write_bytes(raw)
        self.scan()
        self.assertEqual(len({t['track_id'] for t in self.tracks()}), 2)
        (self.root / 'index/catalog.sqlite').unlink()
        self.assertEqual(self.scan()['state'], 'completed')
        self.assertEqual(self.tracks('Morning')[0]['track_id'], first)
        self.client.close()
        moved = self.root.with_name('different-mount')
        self.root.rename(moved)
        self.root = moved
        self.app = create_app(moved, app_paths={}, login_password='fixture-only')
        self.client = self.make_client(self.app)
        self.headers['x-csrf-token'] = self.client.get('/api/session').json()['csrf_token']
        self.assertEqual(self.scan()['state'], 'completed')
        self.assertEqual(self.tracks('Morning')[0]['track_id'], first)

    def test_missing_root_cancel_and_missing_file(self):
        self.scan()
        music = self.root / 'knowledge/music'
        music.rename(music.with_name('held'))
        self.assertEqual(self.scan()['state'], 'failed')
        self.assertTrue(self.tracks()[0]['available'])
        music.with_name('held').rename(music)
        library = self.app.state.music
        library.cancel.set()
        library.lock.acquire()
        library.scan()
        self.assertEqual(library.job['state'], 'cancelled')
        self.assertTrue(self.tracks()[0]['available'])
        (music / 'Field Notes/Morning Light.wav').unlink()
        self.assertEqual(self.scan()['state'], 'completed')
        self.assertFalse(self.tracks()[0]['available'])

    def test_corrupt_unsupported_symlink_and_changed_file(self):
        music = self.root / 'knowledge/music'
        (music / 'bad.wav').write_bytes(b'bad')
        (music / 'unsupported.mp3').write_bytes(b'not mp3')
        (music / 'escape.wav').symlink_to('/etc/hosts')
        (music / 'loop').symlink_to(music, target_is_directory=True)
        self.assertEqual(self.scan()['state'], 'completed')
        self.assertEqual(len(self.tracks()), 3)
        self.assertFalse(self.tracks('bad')[0]['playable'])
        track = self.tracks('Morning')[0]
        url = f"/api/music/tracks/{track['track_id']}/audio"
        path = music / 'Field Notes/Morning Light.wav'
        path.write_bytes(b'changed')
        self.assertEqual(self.client.get(url).status_code, 409)
        path.unlink()
        path.symlink_to('/etc/hosts')
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get('/api/music/tracks/unknown/audio').status_code, 404)

    def test_interrupted_catalog_commit_replays_identity(self):
        library = self.app.state.music
        original = library.identities
        def fail_after_identity(records):
            original(records)
            raise OSError('simulated interruption')
        with patch.object(library, 'identities', side_effect=fail_after_identity):
            self.assertEqual(self.scan()['state'], 'failed')
        import json
        ids = json.loads((self.root / 'metadata/product/identities.json').read_text())
        expected = ids['libraries'][0]['items'][0]['id']
        self.assertEqual(self.scan()['state'], 'completed')
        self.assertEqual(self.tracks()[0]['track_id'], expected)

    def test_unicode_pagination_and_no_document_body(self):
        self.scan()
        with sqlite3.connect(self.root / 'index/catalog.sqlite') as con:
            self.assertEqual(con.execute("SELECT count(*) FROM files WHERE path LIKE 'knowledge/music/%'").fetchone()[0], 0)
            self.assertEqual(con.execute('SELECT count(*) FROM music_fts').fetchone()[0], 1)
        self.assertEqual(self.client.get('/api/music/tracks?limit=1000').status_code, 422)
        self.assertEqual(self.tracks('" OR *'), [])

    def test_indexed_duration_and_handoff_match_the_scanned_file(self):
        relative = 'knowledge/music/Recorded.m4a'
        path = self.root / relative
        path.write_bytes(b'fixture')
        self.scan()
        info = path.stat()
        with sqlite3.connect(self.root / 'index/catalog.sqlite') as con:
            item_id = con.execute(
                'INSERT INTO files(path,name,size,modified_ns,kind,duration_seconds) VALUES(?,?,?,?,?,?)',
                (relative, path.name, info.st_size, info.st_mtime_ns, 'knowledge', 263.125)
            ).lastrowid
        track = self.tracks('Recorded')[0]
        self.assertEqual(track['duration_ms'], 263125)
        self.assertEqual(track['catalog_id'], item_id)
        self.assertFalse(track['playable'])
        self.assertEqual(self.client.get('/api/music/tracks/' + track['track_id']).json(), track)
        path.write_bytes(b'replacement fixture')
        self.scan()
        changed = self.tracks('Recorded')[0]
        self.assertIsNone(changed['duration_ms'])
        self.assertIsNone(changed['catalog_id'])

    def test_bridge_identity_and_global_search_are_canonical(self):
        from offline_kit.product.bridge import export_catalog
        from scripts.storage import WorkspaceGuard
        self.scan()
        track = self.tracks()[0]
        relative = 'knowledge/music/Field Notes/Morning Light.wav'
        with sqlite3.connect(self.root / 'index/catalog.sqlite') as con:
            con.execute('INSERT INTO files(path,name,size,modified_ns,kind,content_id) VALUES(?,?,?,?,?,?)',
                        (relative, 'Morning Light.wav', 100, 1, 'knowledge', 'path:' + relative))
        exported = export_catalog(self.root, 'knowledge/music', [relative], write_identities=True,
                                  guard=WorkspaceGuard(self.root, require_mount=False))['catalog']
        self.assertEqual(exported['library_id'], track['library_id'])
        self.assertEqual(exported['items'][0]['id'], track['track_id'])
        generic = self.client.get('/api/catalog', params={'q': 'Morning', 'music_results': 'true'}).json()
        self.assertEqual(generic['items'], [])
        self.assertEqual(len(self.tracks('Morning')), 1)
        generic = self.client.get('/api/catalog', params={'q': 'Morning'}).json()
        self.assertEqual(len(generic['items']), 1)  # Library file actions preserved.

    def test_scan_coalescing_and_unsafe_database(self):
        library = self.app.state.music
        library.lock.acquire()
        try:
            self.assertEqual(self.client.post('/api/music/scan', headers=self.headers).status_code, 409)
        finally:
            library.lock.release()
        (self.root / 'index/catalog.sqlite').unlink()
        (self.root / 'index/catalog.sqlite').symlink_to('/etc/hosts')
        self.assertEqual(self.client.get('/api/music/tracks').status_code, 503)


if __name__ == '__main__':
    unittest.main()

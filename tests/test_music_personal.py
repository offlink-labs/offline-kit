"""Personal Music API coverage against an authenticated, disposable SSD."""
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from uuid import uuid4

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / 'src')]
from fastapi.testclient import TestClient
from music_fixture import populate
from offline_kit.web import create_app


def uid():
    return str(uuid4())


class PersonalMusicTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='music-personal-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'kit'
        populate(self.root)
        self.start()
        # Run the same service synchronously without polling a fixture job.
        library = self.app.state.music
        library.lock.acquire()
        library.scan()
        self.assertEqual(library.job['state'], 'completed')
        self.track_id = self.get('tracks')['items'][0]['track_id']
        self.entry = {'id': uid(), 'track_id': self.track_id}
        self.path = 'playlists/' + uid()
        self.playback = {'queue': [self.entry], 'active_id': self.entry['id'], 'position': 1.5,
                         'volume': .4, 'muted': False, 'shuffle': True, 'repeat': 'one',
                         'order': [self.entry['id']], 'previous': [self.entry['id']]}
        self.listen = {'session_id': uid(), 'track_id': self.track_id, 'listened_seconds': 6,
                       'history_revision': 0}

    def start(self):
        self.app = create_app(self.root, app_paths={}, login_password='fixture-only')
        token = base64.b64encode(b'kit:fixture-only').decode()
        self.client = TestClient(self.app, base_url='http://127.0.0.1', headers={'Authorization': 'Basic ' + token})
        self.addCleanup(self.client.close)
        self.headers = {'Origin': 'http://127.0.0.1', 'X-CSRF-Token': self.client.get('/api/session').json()['csrf_token']}

    def get(self, path):
        response = self.client.get('/api/music/' + path)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        return response.json()

    def change(self, path, body=None, *, method='PUT', code=200):
        response = self.client.request(method, '/api/music/' + path, headers=self.headers, json=body)
        self.assertEqual(response.status_code, code, response.text)
        return response.json()

    def test_playlist_retries_duplicates_reorder_conflict_and_tombstone(self):
        second = {'id': uid(), 'track_id': self.track_id}
        create = {'name': '  Road trip  ', 'revision': 0, 'items': [self.entry, second]}
        detail = self.change(self.path, create)
        self.assertEqual(detail['name'], 'Road trip')
        self.assertEqual(detail['items'], create['items'])
        self.assertEqual(self.change(self.path, create), detail)
        self.assertEqual(self.get('playlists')['items'][0]['count'], 2)
        edit = {**create, 'revision': 1, 'name': 'Winter', 'items': [second, self.entry]}
        self.assertEqual(self.change(self.path, edit)['revision'], 2)
        self.change(self.path, {**edit, 'name': 'Stale edit'}, code=409)
        self.assertEqual(self.get(self.path)['items'], [second, self.entry])
        self.change(self.path + '?revision=1', method='DELETE', code=409)
        self.change(self.path + '?revision=2', method='DELETE')
        self.change(self.path + '?revision=2', method='DELETE')
        self.change(self.path, create, code=409)
        self.assertEqual(self.get('playlists')['items'], [])
        self.assertEqual(len(list((self.root / 'knowledge/music').rglob('*.wav'))), 1)

    def test_competing_playlist_writers_are_serialized(self):
        self.change(self.path, {'revision': 0, 'name': 'First', 'items': []})
        def write(name):
            return self.client.put('/api/music/' + self.path, headers=self.headers,
                                   json={'revision': 1, 'name': name, 'items': [self.entry]}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(write, ['New order', 'Alternate order'])), [200, 409])
        self.assertEqual(self.get(self.path)['revision'], 2)

    def test_history_threshold_deduplication_paging_and_clear_race(self):
        self.assertEqual(self.change('history', {**self.listen, 'listened_seconds': 5.9}, method='POST'), {'saved': False})
        self.assertFalse(self.get('history')['items'])
        for _ in range(2):
            self.assertEqual(self.change('history', self.listen, method='POST'), {'saved': True})
        second = {**self.listen, 'session_id': uid()}
        self.change('history', second, method='POST')
        page = self.get('history?limit=1')
        self.assertEqual(page['items'][0]['session_id'], second['session_id'])
        self.assertEqual(self.get('history?limit=1&offset=1')['items'][0]['session_id'], self.listen['session_id'])
        self.assertEqual(page['next_offset'], 1)
        self.change('playback', {'revision': 0, 'state': self.playback})
        self.change('history', method='DELETE')
        self.assertEqual(self.get('playback')['state'], self.playback)
        self.change('history', self.listen, method='POST', code=409)
        self.assertEqual(self.get('history')['items'], [])

    def test_restored_state_and_retry_after_catalog_loss_or_replacement(self):
        self.assertIsNone(self.get('playback')['state'])
        request = {'revision': 0, 'state': self.playback}
        saved = self.change('playback', request)
        self.assertEqual(self.change('playback', request), saved)
        self.change('playback', {**request, 'state': {**self.playback, 'volume': 0}}, code=409)
        self.change(self.path, {'revision': 0, 'name': 'Offline', 'items': [self.entry]})
        for _ in range(2):
            self.change('favorites/' + self.track_id, {'favorite': True})
        self.client.close()
        moved = self.root.with_name('remounted')
        self.root.rename(moved)
        self.root = moved
        (moved / 'index/catalog.sqlite').unlink()
        self.start()
        self.assertEqual(self.get('favorites')['items'], [self.track_id])
        self.assertEqual(self.get(self.path)['items'], [self.entry])
        self.assertEqual(self.get('playback')['state'], self.playback)
        # A retained reference remains valid while rebuilding the derived catalog.
        self.change('playback', {'revision': 1, 'state': {**self.playback, 'volume': 0}})
        self.change(self.path, {'revision': 1, 'name': 'Renamed', 'items': [self.entry]})
        original = moved.with_name('original')
        moved.rename(original)
        moved.mkdir()
        response = self.client.get('/api/music/playlists')
        self.assertEqual(response.status_code, 503)
        self.assertFalse((moved / 'runtime/ui/state.sqlite').exists())

    def test_restored_backup_reconciles_durable_refs_with_rebuilt_catalog(self):
        self.change(self.path, {'revision': 0, 'name': 'Backed up', 'items': [self.entry]})
        self.change('favorites/' + self.track_id, {'favorite': True})
        self.change('playback', {'revision': 0, 'state': self.playback})
        self.change('history', self.listen, method='POST')
        self.client.close()
        restored = self.root.with_name('restored-backup')
        shutil.copytree(self.root / 'knowledge/music', restored / 'knowledge/music')
        shutil.copytree(self.root / 'metadata/product', restored / 'metadata/product')
        state_dir = restored / 'runtime/ui'
        state_dir.mkdir(parents=True)
        with closing(sqlite3.connect(self.root / 'runtime/ui/state.sqlite')) as source:
            with closing(sqlite3.connect(state_dir / 'state.sqlite')) as destination:
                source.backup(destination)
        # Rebuild entirely from the restored sources and identity registry.
        self.root = restored
        self.start()
        library = self.app.state.music
        library.lock.acquire()
        library.scan()
        self.assertEqual(library.job['state'], 'completed')
        track = self.get(self.path)['items'][0]['track_id']
        self.assertEqual(self.get('favorites')['items'], [track])
        self.assertEqual(self.get('history')['items'][0]['track_id'], track)
        self.assertEqual(self.get('playback')['state']['queue'][0]['track_id'], track)
        self.assertEqual(self.get('tracks/' + track)['title'], 'Morning Light')

    def test_private_settings_retention_and_atomic_delete_memory(self):
        self.change('favorites/' + self.track_id, {'favorite': True})
        self.change(self.path, {'revision': 0, 'name': 'Keep', 'items': [self.entry]})
        self.change('history', self.listen, method='POST')
        self.change('playback', {'revision': 0, 'state': self.playback})
        with closing(sqlite3.connect(self.root / 'runtime/ui/state.sqlite')) as con, con:
            con.execute("UPDATE music_history SET played_at='2001-01-01T00:00:00+00:00'")
        response = self.client.put('/api/settings', headers=self.headers, json={'retention_days': 2, 'auto_save': False})
        self.assertEqual(response.status_code, 200)
        with closing(sqlite3.connect(self.root / 'runtime/ui/state.sqlite')) as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM music_history').fetchone()[0], 0)
        self.assertFalse(self.change('history', self.listen, method='POST')['saved'])
        self.assertFalse(self.change('playback', {'revision': 1, 'state': None})['saved'])
        self.assertEqual(self.get('playback')['state'], self.playback)
        self.assertEqual(self.client.post('/api/settings/reset', headers=self.headers).status_code, 200)
        self.change('history', self.listen, method='POST', code=409)
        latest = {**self.listen, 'session_id': uid(), 'history_revision': self.get('history')['history_revision']}
        self.change('history', latest, method='POST')
        self.assertEqual(self.client.delete('/api/memory', headers=self.headers).status_code, 200)
        self.assertIsNone(self.get('playback')['state'])
        self.assertEqual(self.get('history')['items'], [])
        self.change('history', self.listen, method='POST', code=409)
        self.change('playback', {'revision': 1, 'state': self.playback}, code=409)
        self.assertEqual(self.get('favorites')['items'], [self.track_id])
        self.assertEqual(self.get(self.path)['name'], 'Keep')

    def test_invalid_references_inputs_or_untrusted_writes_preserve_state(self):
        self.change(self.path, {'name': 'Test', 'revision': 0, 'items': [{**self.entry, 'track_id': uid()}]}, code=404)
        self.change(self.path, {'name': 'Test', 'revision': 0, 'items': [self.entry, self.entry]}, code=422)
        self.change('favorites/' + uid(), {'favorite': True}, code=404)
        for changes in [{'queue': [self.entry, self.entry]}, {'order': []}, {'active_id': uid()},
                        {'position': -1}, {'previous': [uid()]}, {'repeat': 'sometimes'}]:
            self.change('playback', {'revision': 0, 'state': {**self.playback, **changes}}, code=422)
        self.assertIsNone(self.get('playback')['state'])
        self.assertEqual(self.client.put('/api/music/favorites/' + self.track_id, json={'favorite': True}).status_code, 403)
        with TestClient(self.app, base_url='http://127.0.0.1') as anonymous:
            self.assertEqual(anonymous.get('/api/music/playback').status_code, 401)
        self.assertEqual(self.get('favorites')['items'], [])

    def test_existing_schema_is_atomic_and_rejects_unrecognized_version(self):
        self.get('playback')
        with closing(sqlite3.connect(self.root / 'runtime/ui/state.sqlite')) as con, con:
            con.execute('UPDATE music_private SET schema_version=999')
        response = self.client.get('/api/music/playlists')
        self.assertEqual(response.status_code, 503)

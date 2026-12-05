"""Stable-ID native actions for newly copied songs, before a general reindex."""
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]
from music_fixture import populate
from offline_kit.web import create_app


class NativeMusicTests(unittest.TestCase):
    def test_unindexed_track_and_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            populate(root)
            app_dir = root/'VLC.app'
            app_dir.mkdir()
            opened, located = [], []
            song = root/'knowledge/music/Field Notes/Morning Light.wav'
            def launch(app, document):
                self.assertTrue(app.samefile(app_dir))
                self.assertTrue(document.samefile(song))
                opened.append(True)
            app = create_app(root,app_paths={'vlc':app_dir},login_password='fixture-only',launcher=launch,revealer=located.append)
            with TestClient(app,base_url='http://127.0.0.1',headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='}) as client:
                headers={'origin':'http://127.0.0.1','x-csrf-token':client.get('/api/session').json()['csrf_token']}
                client.post('/api/music/scan',headers=headers).raise_for_status()
                for _ in range(200):
                    if client.get('/api/music/scan').json()['state']!='running':
                        break
                    time.sleep(.01)
                track = client.get('/api/music/tracks').json()['items'][0]
                self.assertIsNone(track['catalog_id'])
                self.assertEqual(track['relative_path'],str(song.relative_to(root)))
                base = '/api/music/tracks/'+track['track_id']
                self.assertEqual(client.post(base+'/open-vlc').status_code,403)
                client.post(base+'/open-vlc',headers=headers).raise_for_status()
                client.post(base+'/locate',headers=headers,json={'confirm':True}).raise_for_status()
                self.assertEqual(opened,[True])
                self.assertEqual(located,[song])
                # A same-size, same-mtime replacement is a different source.
                stat = song.stat()
                moved = song.with_suffix('.old')
                song.rename(moved)
                song.write_bytes(moved.read_bytes())
                os.utime(song,ns=(stat.st_atime_ns,stat.st_mtime_ns))
                self.assertEqual(client.post(base+'/open-vlc',headers=headers).status_code,409)
                self.assertEqual(client.get(base+'/audio').status_code,409)
                self.assertEqual(opened,[True])

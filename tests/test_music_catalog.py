"""Catalog acceptance using generated audio, local tags and original cover pixels."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier
import base64
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / 'src')]
from fastapi.testclient import TestClient
from offline_kit.web import create_app
from offline_kit import music_metadata as metadata
from music_fixture import populate


def png(width=1, height=1):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b'\0\xe0\x10\x40')) + chunk(b'IEND', b''))


class MusicCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='music-catalog-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        populate(self.root)
        self.music = self.root / 'knowledge/music'
        self.app = create_app(self.root, app_paths={}, login_password='fixture')
        self.client = TestClient(self.app, base_url='http://127.0.0.1',
                                 headers={'authorization':'Basic '+base64.b64encode(b'kit:fixture').decode()})
        self.addCleanup(self.client.close)
        self.lib = self.app.state.music

    def scan(self):
        self.lib.lock.acquire()
        self.lib.scan()
        self.assertEqual(self.lib.job['state'], 'completed')

    def get(self, endpoint, **params):
        response = self.client.get('/api/music/' + endpoint, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_simultaneous_first_open_initializes_music_once(self):
        start = Barrier(8)
        def open_catalog(_):
            start.wait(timeout=10)
            with closing(self.lib.connect()) as con:
                return con.execute('SELECT MAX(version) FROM music_schema').fetchone()[0]
        with patch.object(self.lib, 'migrate', wraps=self.lib.migrate) as migration:
            with ThreadPoolExecutor(max_workers=8) as pool:
                self.assertEqual(list(pool.map(open_catalog, range(8))), [3] * 8)
            migration.assert_called_once()

    def test_incremental_scan_and_cover_revalidation(self):
        self.scan()
        song = self.get('tracks')['items'][0]
        cover = self.music / 'Field Notes/cover.png'
        cover.write_bytes(png())
        with patch.object(self.lib, 'inspect', side_effect=AssertionError('unchanged audio reopened')):
            self.scan()
        current = self.get('tracks')['items'][0]
        self.assertEqual(current['track_id'], song['track_id'])
        self.assertEqual(self.client.get('/api/music/artwork/'+current['artwork_id']).content, png())
        cover.write_bytes(png(100000,1))
        self.scan()
        self.assertIsNone(self.get('tracks')['items'][0]['artwork_id'])
        self.assertEqual(self.client.get('/api/music/artwork/'+current['artwork_id']).status_code, 404)
        cover.unlink()
        external = self.root / 'other.png'
        external.write_bytes(png())
        cover.symlink_to(external)
        self.scan()
        self.assertIsNone(self.get('tracks')['items'][0]['artwork_id'])

    def test_confident_rename_and_ambiguous_copies(self):
        self.scan()
        initial = self.get('tracks')['items'][0]
        path = self.music / 'Field Notes/Morning Light.wav'
        moved = path.with_name('Renamed.wav')
        path.rename(moved)
        self.scan()
        renamed = self.get('tracks')['items'][0]
        self.assertEqual(renamed['track_id'], initial['track_id'])
        self.assertEqual(renamed['title'], 'Renamed')
        (self.music / 'Copy.wav').write_bytes(moved.read_bytes())
        self.scan()
        before = {track['track_id'] for track in self.get('tracks')['items']}
        moved.rename(path.with_name('Ambiguous.wav'))
        self.scan()
        rows = self.get('tracks')['items']
        new = next(row for row in rows if row['title'] == 'Ambiguous')
        self.assertNotIn(new['track_id'],before)
        self.assertFalse(next(row for row in rows if row['track_id']==initial['track_id'])['available'])
        self.assertTrue(self.lib.job['warnings'])
        self.assertEqual(len(self.get('tracks/by-id',ids=','.join(before))['items']), 2)
        self.assertEqual(self.client.get('/api/music/tracks/by-id',params={'ids':','.join(['x']*49)}).status_code,400)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'local FFmpeg tools required')
    def test_codecs_tags_credits_and_embedded_art(self):
        source = self.music / 'Field Notes/Morning Light.wav'
        cover = self.root / 'owned.png'
        cover.write_bytes(png())
        for suffix, encoder in [('mp3','libmp3lame'),('m4a','aac'),('aac','aac'),('flac','flac'),('opus','libopus'),('ogg','vorbis')]:
            args = ['ffmpeg','-nostdin','-loglevel','error','-i',str(source)]
            if suffix == 'mp3':
                args += ['-i',str(cover),'-map','0:a','-map','1:v','-c:v','copy','-disposition:v','attached_pic']
            args += ['-c:a',encoder,'-ar','48000','-ac','2','-strict','experimental',
                     '-metadata','title=Fixture '+suffix,'-metadata','artist=First;Second',
                     '-metadata','album=Shared name','-metadata','album_artist=Various',
                     '-metadata','track=2/3','-metadata','disc=1/2',str(self.music / ('encoded.'+suffix))]
            subprocess.run(args, check=True, capture_output=True)
        self.scan()
        tracks = self.get('tracks',limit=48)['items']
        self.assertEqual(len(tracks),7)
        self.assertTrue(all(row['playable'] and row['duration_ms']>0 for row in tracks), tracks)
        mp3 = next(row for row in tracks if row['codec']=='mp3')
        self.assertEqual(mp3['disc_number'],1)
        self.assertEqual(mp3['track_number'],2)
        self.assertEqual(mp3['album_artist'],'Various')
        self.assertEqual(mp3['artists'],['First','Second'])
        self.assertEqual(self.client.get('/api/music/artwork/'+mp3['artwork_id']).content, png())
        artist = self.get('artists',q='SECOND')['items'][0]
        albums = self.get('albums',q='shared name')['items']
        self.assertEqual(len(albums),1)
        self.assertEqual(self.get('albums',artist_id=artist['artist_id'])['items'], albums)
        self.assertEqual(self.get('albums',artist_id='missing')['items'], [])
        self.assertEqual(len(self.get('tracks',artist_id=artist['artist_id'])['items']), artist['track_count'])
        self.assertIn(mp3['track_id'],[row['track_id'] for row in self.get('tracks',q='Second Various')['items']])
        self.assertEqual(len(self.get('tracks',album_id=mp3['album_id'],sort='sequence')['items']),albums[0]['track_count'])
        self.assertEqual(self.client.get('/api/music/tracks?sort=invalid').status_code,400)
        for row in tracks:
            resp=self.client.get('/api/music/tracks/'+row['track_id']+'/audio',headers={'range':'bytes=0-15'})
            self.assertEqual(resp.status_code,206)
            self.assertEqual(len(resp.content),16)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'local FFmpeg tools required')
    def test_protected_aac_remains_unavailable_for_streaming(self):
        source = self.music / 'Field Notes/Morning Light.wav'
        protected = self.music / 'Protected.m4a'
        subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-i',str(source),'-c:a','aac',
                        '-encryption_scheme','cenc-aes-ctr','-encryption_key','00'*16,
                        '-encryption_kid','01'*16,str(protected)], check=True)
        self.scan()
        song = self.get('tracks',q='Protected')['items'][0]
        self.assertFalse(song['playable'])
        self.assertEqual(self.client.get('/api/music/tracks/'+song['track_id']+'/audio').status_code,415)

    @unittest.skipUnless(sys.platform=='darwin' and shutil.which('ffmpeg'), 'macOS and a fixture encoder required')
    def test_native_scanning_without_ffmpeg_runtime(self):
        source = self.music / 'Field Notes/Morning Light.wav'
        cover = self.root / 'sample.png'
        cover.write_bytes(png())
        formats = [('mp3','libmp3lame','mp3'),('m4a','aac','aac'),('aac','aac','aac'),('flac','flac','flac'),
                   ('ogg','vorbis','vorbis'),('opus','libopus','opus')]
        for suffix,encoder,codec in formats:
            dest = self.music / ('Fallback.'+suffix)
            cmd = ['ffmpeg','-nostdin','-v','error','-i',str(source)]
            if suffix in ('mp3','m4a','flac'):
                cmd+=['-i',str(cover),'-map','0:a','-map','1:v','-c:v','copy','-disposition:v','attached_pic']
            cmd+=['-ar','48000','-ac','2','-c:a',encoder,'-strict','experimental','-metadata','title=Fallback '+suffix,
                  '-metadata','artist=One;Two','-metadata','album_artist=One','-metadata','album=Cobalt',
                  '-metadata','track=7','-metadata','disc=2',str(dest)]
            subprocess.run(cmd,check=True,capture_output=True)
        with patch.object(metadata, 'local_tool', return_value=None):
            self.scan()
        songs=self.get('tracks')['items']
        self.assertEqual(len(songs),7)
        for suffix,_,codec in formats:
            with self.subTest(suffix=suffix):
                name = 'Fallback' if suffix=='aac' else 'Fallback '+suffix
                song=next(t for t in songs if t['title']==name)
                self.assertTrue(song['playable'],song)
                self.assertEqual(song['codec'],codec)
                self.assertAlmostEqual(song['duration_ms'],12000,delta=300)
                if suffix!='aac':
                    self.assertEqual(song['artists'],['One','Two'])
                    self.assertEqual(song['album_artist'],'One')
                    self.assertEqual(song['track_number'],7)
                    self.assertEqual(song['disc_number'],2)
                if suffix in ('mp3','m4a','flac'):
                    self.assertIsNotNone(song['artwork_id'])
                    self.assertEqual(self.client.get('/api/music/artwork/'+song['artwork_id']).content,png())

    def test_copy_then_delete_does_not_impersonate_a_rename(self):
        self.scan()
        old = self.get('tracks')['items'][0]
        path = self.music / 'Field Notes/Morning Light.wav'
        copy = self.music / 'Copied.wav'
        shutil.copyfile(path, copy)
        path.unlink()
        self.scan()
        current = self.get('tracks',q='Copied')['items'][0]
        self.assertNotEqual(current['track_id'], old['track_id'])
        self.assertFalse(self.get('tracks/'+old['track_id'])['available'])

    def test_migrate_v1_catalog_and_keep_track_identity(self):
        self.scan()
        expected = self.get('tracks')['items'][0]
        with sqlite3.connect(self.root / 'index/catalog.sqlite') as con:
            # Preserve the exact columns recorded by the v1 catalog.
            fields = ('track_id,library_id,relative_path,title,artist,album,album_id,size_bytes,'
                      'mtime_ns,sha256,duration_ms,mime,playable,reason,available')
            con.execute('CREATE TABLE legacy AS SELECT '+fields+' FROM music_tracks')
            con.execute('DROP TABLE music_tracks')
            con.execute('ALTER TABLE legacy RENAME TO music_tracks')
            con.execute('CREATE UNIQUE INDEX legacy_id ON music_tracks(track_id)')
            con.execute('CREATE UNIQUE INDEX legacy_path ON music_tracks(relative_path)')
            con.execute('DROP TABLE music_artwork')
            con.execute('DROP TABLE music_artist_tracks')
            con.execute('DELETE FROM music_schema')
            con.execute('INSERT INTO music_schema VALUES(1)')
        self.assertEqual(self.get('tracks')['items'][0]['artists'], ['Unknown Artist'])
        self.scan()
        current = self.get('tracks')['items'][0]
        self.assertEqual(current['track_id'], expected['track_id'])
        self.assertEqual(current['codec'], 'pcm_s16le')
        resp = self.client.get('/api/music/tracks/'+current['track_id']+'/audio',
                               headers={'range':'bytes='+'9'*100+'-'})
        self.assertEqual(resp.status_code,416)

    def test_unchanged_identity_registry_and_schema_version(self):
        self.scan()
        registry = self.root / 'metadata/product/identities.json'
        initial = registry.read_bytes()
        self.scan()
        self.assertEqual(initial, registry.read_bytes())
        with sqlite3.connect(self.root / 'index/catalog.sqlite') as con:
            con.execute('INSERT INTO music_schema VALUES(55)')
        self.assertEqual(self.client.get('/api/music/tracks').status_code,503)

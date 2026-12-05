"""Reproducible offline Music measurements with an isolated, synthetic library."""
import asyncio
import base64
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import platform
import resource
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import tracemalloc

repo = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(repo/'src'), str(repo)]
from fastapi.testclient import TestClient
from music_fixture import populate, tone
from offline_kit.web import create_app
from offline_kit.music_metadata import local_tool


async def stream(app, track_id, authorization):
    """Consume HTTP response messages at the ASGI boundary without buffering a file."""
    path = '/api/music/tracks/' + track_id + '/audio'
    scope = dict(type='http', asgi={'version':'3.0','spec_version':'2.4'}, http_version='1.1', method='GET',
                 scheme='http', path=path, raw_path=path.encode(), query_string=b'',
                 headers=[(b'host',b'127.0.0.1'),(b'authorization',authorization.encode())],
                 server=('127.0.0.1',80), client=('127.0.0.1',1), root_path='')
    count = 0
    largest = 0
    checksum = hashlib.sha256()
    disconnect = asyncio.Event()
    async def receive():
        await disconnect.wait()
        return {'type':'http.disconnect'}
    async def send(message):
        nonlocal count, largest
        if message['type'] == 'http.response.start':
            assert message['status'] == 200
        elif message['type'] == 'http.response.body':
            chunk = message['body']
            checksum.update(chunk)
            count += len(chunk)
            largest = max(largest, len(chunk))
            if not message.get('more_body'):
                disconnect.set()
    await app(scope, receive, send)
    return count, largest, checksum.hexdigest()


def main():
    with tempfile.TemporaryDirectory(prefix='music-metrics-') as temporary:
        root = Path(temporary)
        populate(root)
        folder = root / 'knowledge/music'
        raw = tone(1)
        for i in range(32):
            (folder / f'Tone {i}.wav').write_bytes(raw)
        app = create_app(root, app_paths={}, login_password='generated-fixture')
        music = app.state.music
        started = time.perf_counter()
        music.lock.acquire()
        music.scan()
        scan_time = time.perf_counter() - started
        assert music.job['state'] == 'completed'
        count = music.job['done']
        assert count == 33
        started = time.perf_counter()
        music.lock.acquire()
        music.scan()
        rescan_time = time.perf_counter() - started
        assert music.job['state'] == 'completed'
        large = folder/'Long tone.wav'
        data_length = 128 * 1024**2
        header = bytearray(raw[:44])
        struct.pack_into('<I',header,4,36+data_length)
        struct.pack_into('<I',header,40,data_length)
        with large.open('wb') as file:
            file.write(header)
            file.truncate(44+data_length)
        music.lock.acquire()
        music.scan()
        assert music.job['state'] == 'completed'
        large_track = music.tracks('Long')['items'][0]['track_id']
        with closing(music.connect()) as con, con:
            # Vary title/album/artist and path; general file content stays empty.
            def rows():
                for i in range(10000-34):
                    yield (f'synthetic-{i}','generated-library',f'knowledge/music/generated-{i}.wav',
                           f'Song {i}',f'Artist {i%31}',f'Album {i%127}',f'album-{i%127}',0,0,'generated',
                           'audio/wav',1,'',i)
            con.executemany('''INSERT INTO music_tracks(track_id,library_id,relative_path,title,artist,album,album_id,
                            size_bytes,mtime_ns,sha256,mime,playable,reason,added_at)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',rows())
            con.execute("""INSERT INTO music_fts SELECT track_id,title,artist,album FROM music_tracks
                           WHERE track_id LIKE 'synthetic-%'""")
            assert con.execute('SELECT count(*) FROM music_tracks').fetchone()[0] == 10000
        auth = 'Basic ' + base64.b64encode(b'kit:generated-fixture').decode()
        with TestClient(app,base_url='http://127.0.0.1',headers={'Authorization': auth}) as client:
            times = []
            for i in range(101):
                started=time.perf_counter()
                response=client.get('/api/music/tracks',params={'q':f'Artist {i%31}','limit':24})
                assert response.status_code == 200 and len(response.json()['items']) == 24
                times.append((time.perf_counter()-started)*1000)
            page_times=[]
            for offset in (0,480,4800,9952):
                started=time.perf_counter()
                response=client.get('/api/music/tracks',params={'offset':offset,'limit':48})
                assert response.status_code == 200 and len(response.json()['items']) == 48
                page_times.append(round((time.perf_counter()-started)*1000,2))
        tracemalloc.start()
        baseline=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        size,max_chunk,sha=asyncio.run(stream(app,large_track,auth))
        peak=tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        growth=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - baseline
        growth *= 1 if sys.platform == 'darwin' else 1024
        assert size==large.stat().st_size and max_chunk<=65536
        with large.open('rb') as file:
            assert hashlib.file_digest(file,'sha256').hexdigest() == sha
        probe = local_tool('ffprobe')
        result={
            'system':platform.system(),'os_version':platform.mac_ver()[0] or platform.release(),
            'architecture':platform.machine(),'python':platform.python_version(),
            'ffprobe':subprocess.check_output([probe,'-version'],text=True).splitlines()[0] if probe else None,
            'storage':'Temporary directory on host filesystem',
            'scan':{'files':count,'elapsed_s':round(scan_time,3),'unchanged_rescan_s':round(rescan_time,3)},
            'search':{'catalog_rows':10000,'transport':'authenticated in-process HTTP',
                      'first_request_ms':round(times[0],2),'warm_requests':len(times)-1,
                      'warm_p95_ms':round(sorted(times[1:])[math.ceil(.95*(len(times)-1))-1],2),
                      'os_caches':'uncontrolled','page_offsets':[0,480,4800,9952],'page_ms':page_times},
            'stream':{'file_bytes':size,'max_body_chunk_bytes':max_chunk,'sha256_verified':True,
                      'process_peak_rss_increase_bytes':growth,'python_peak_alloc_bytes':peak,
                      'transport':'authenticated ASGI response consumed incrementally in-process'},
        }
        print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()

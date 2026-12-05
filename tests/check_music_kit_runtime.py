"""Exercise authenticated Music routes with the shipped interpreter and native parsers."""
import asyncio
import base64
import json
import os
from pathlib import Path
import platform
import sqlite3
import sys
import tempfile
from unittest.mock import patch

import fastapi
import pydantic

repo = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(repo), str(repo/'src'), str(repo/'tests/ui')]
from measure_music_codecs import generate, digests
from offline_kit import music_metadata
from offline_kit.web import create_app


async def request(app, path, headers):
    scope = dict(type='http', asgi={'version':'3.0','spec_version':'2.4'}, http_version='1.1',
                 method='GET', scheme='http', path=path, raw_path=path.encode(), query_string=b'',
                 headers=[(b'host',b'127.0.0.1'),*headers], server=('127.0.0.1',80), client=('127.0.0.1',1),root_path='')
    status = None
    data = bytearray()
    ready = asyncio.Event()
    async def receive():
        await ready.wait()
        return {'type':'http.disconnect'}
    async def send(msg):
        nonlocal status
        if msg['type']=='http.response.start':
            status=msg['status']
        elif msg['type']=='http.response.body':
            data.extend(msg.get('body',b''))
            if not msg.get('more_body'):
                ready.set()
    await app(scope, receive, send)
    return status, bytes(data)


def main():
    with tempfile.TemporaryDirectory(prefix='music-runtime-') as tmp:
        root=Path(tmp)
        folder=generate(root)  # Offline development fixture generation only.
        before=digests(folder)
        auth=[(b'authorization',b'Basic '+base64.b64encode(b'kit:temporary-fixture'))]
        with patch.object(music_metadata, 'local_tool',return_value=None), patch.dict(os.environ,PATH='/usr/bin:/bin'):
            app=create_app(root,app_paths={},login_password='temporary-fixture')
            music=app.state.music
            music.lock.acquire()
            music.scan()
            assert music.job['state']=='completed',music.job
            assert asyncio.run(request(app,'/api/music/tracks',[]))[0]==401
            status, data = asyncio.run(request(app,'/api/music/tracks',auth))
            assert status==200
            tracks=json.loads(data)['items']
            assert len(tracks)==7 and all(t['playable'] and 3500<t['duration_ms']<4500 for t in tracks)
            for track in tracks:
                status,content=asyncio.run(request(app,'/api/music/tracks/'+track['track_id']+'/audio',
                                                   [*auth,(b'range',b'bytes=0-15')]))
                assert status==206 and len(content)==16
        assert digests(folder)==before
        report = {'os':platform.mac_ver()[0],'architecture':platform.machine(),'python':platform.python_version(),
                  'fastapi':fastapi.__version__,'pydantic':pydantic.__version__,'sqlite':sqlite3.sqlite_version,
                  'metadata_backend':'macOS afinfo and bounded local container readers; FFmpeg disabled after fixture generation',
                  'unauthenticated_status':401,'authenticated_catalog_status':200,'range_status':206,
                  'original_checksums_preserved':True,
                  'tracks':[{'fixture':t['title'],'codec':t['codec'],'duration_ms':t['duration_ms']} for t in tracks]}
        print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()

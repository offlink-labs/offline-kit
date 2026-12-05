"""Pinned MAP-01 assets. No remote fetches or arbitrary file serving."""
from contextlib import ExitStack
import hashlib
import json
import os
import re
import threading

from fastapi import HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from starlette.background import BackgroundTask

PREFIX = 'maps/packages/global-overview/'
MAX_RANGE = 4 * 1024 * 1024


def register_maps(app, root, identity, open_file):
    # Trusted application configuration, separate from downloaded content.
    from pathlib import Path
    config = json.loads((Path(__file__).resolve().parents[2] / 'config/map-viewer.json').read_text())
    assets = config['assets']
    verified = {}
    lock = threading.Lock()
    slots = threading.BoundedSemaphore(8)

    def signature(st):
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns

    def check(fd, st, name):
        expected = assets[name]
        sig = signature(st)
        with lock:
            if verified.get(name) == sig:
                return
            if st.st_size != expected['bytes']:
                raise HTTPException(409, 'Map package is incomplete or changed; restore the pinned package')
            digest = hashlib.sha256()
            while chunk := os.read(fd, 256 * 1024):
                digest.update(chunk)
            if digest.hexdigest() != expected['sha256'] or signature(os.fstat(fd)) != sig:
                raise HTTPException(409, 'Map integrity check failed; restore the pinned package')
            if name == 'world.pmtiles':
                if os.pread(fd, 8, 0) != b'PMTiles\x03':
                    raise HTTPException(409, 'Unsupported map archive')
            verified[name] = sig

    @app.get('/api/maps/status')
    def status():
        try:
            for name in assets:
                with open_file(root, identity, PREFIX + name, 'maps') as (fd, _, st):
                    check(fd, st, name)
        except HTTPException as exc:
            return {'ready': False, 'detail': exc.detail,
                    'recovery': 'Reconnect the SSD or follow the MAP-01 setup instructions, then retry.'}
        return {'ready': True, 'name': config['name'], 'edition': config['edition'],
                'max_zoom': config['max_zoom'], 'bytes': sum(a['bytes'] for a in assets.values()),
                'source_url': config['source_url'], 'attribution': config['attribution']}

    @app.api_route('/api/maps/assets/{name:path}', methods=['GET', 'HEAD'])
    def asset(name: str, request: Request):
        if name not in assets:
            raise HTTPException(404, 'Unknown map asset')
        if not slots.acquire(timeout=2):
            raise HTTPException(503, 'Map reads busy; retry', headers={'Retry-After': '1'})
        stack = ExitStack()
        stack.callback(slots.release)
        try:
            fd, _, st = stack.enter_context(open_file(root, identity, PREFIX + name, 'maps'))
            check(fd, st, name)
            etag = '"' + assets[name]['sha256'] + '"'
            headers = {'Accept-Ranges': 'bytes', 'ETag': etag, 'Cache-Control': 'no-store'}
            size = st.st_size
            start, end, code = 0, size - 1, 200
            requested = request.headers.get('range')
            if request.headers.get('if-none-match') == etag:
                stack.close()
                return Response(status_code=304, headers=headers)
            if requested and request.headers.get('if-range', etag) == etag:
                match = re.fullmatch(r'bytes=(\d{0,20})-(\d{0,20})', requested)
                if not match or not any(match.groups()):
                    raise HTTPException(416, 'One byte range required', headers={'Content-Range': f'bytes */{size}'})
                a, b = match.groups()
                if a:
                    start, end = int(a), min(int(b), size - 1) if b else size - 1
                else:
                    start, end = max(0, size - int(b)), size - 1
                if start > end or start >= size or end - start + 1 > MAX_RANGE:
                    raise HTTPException(416, 'Range outside asset or exceeds 4 MiB', headers={'Content-Range': f'bytes */{size}'})
                code = 206
                headers['Content-Range'] = f'bytes {start}-{end}/{size}'
            headers['Content-Length'] = str(end - start + 1)
            mime = 'application/json' if name.endswith('.json') else 'image/png' if name.endswith('.png') else 'application/octet-stream'
            if request.method == 'HEAD':
                stack.close()
                return Response(status_code=code, headers=headers, media_type=mime)

            def chunks():
                try:
                    offset = start
                    while offset <= end:
                        # Re-check mount identity and file revision while streaming.
                        with open_file(root, identity, PREFIX + name, 'maps') as (_, _, current):
                            if signature(current) != signature(st):
                                raise OSError('Map asset changed during read')
                        data = os.pread(fd, min(65536, end - offset + 1), offset)
                        if not data:
                            raise OSError('Incomplete map read')
                        offset += len(data)
                        yield data
                finally:
                    stack.close()
            return StreamingResponse(chunks(), status_code=code, headers=headers, media_type=mime,
                                     background=BackgroundTask(stack.close))
        except BaseException:
            stack.close()
            raise

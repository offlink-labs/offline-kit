"""Measure real HTML audio startup and seek for generated files using the local Music API."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import platform
import re
import secrets
import socket
import statistics
import subprocess
import sys
import tempfile
from threading import Event, Thread
import time

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / 'src')]
from offline_kit.browser_session import BrowserLogin
from offline_kit.web import create_app


ENCODERS = {
    'AAC-ADTS.aac': ['-c:a', 'aac', '-f', 'adts'],
    'AAC-M4A.m4a': ['-c:a', 'aac'],
    'FLAC.flac': ['-c:a', 'flac'],
    'MP3.mp3': ['-c:a', 'libmp3lame'],
    'Opus.opus': ['-c:a', 'libopus'],
    'Vorbis.ogg': ['-c:a', 'vorbis', '-strict', 'experimental'],
    'WAV.wav': ['-c:a', 'pcm_s16le'],
}


def generate(root):
    folder = root / 'knowledge/music'
    folder.mkdir(parents=True)
    for name, args in ENCODERS.items():
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i',
                        'sine=frequency=220:sample_rate=48000:duration=4', '-ac', '2', '-af',
                        'volume=0.01', *args, str(folder / name)], check=True)
    return folder


def digests(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


def command(*args):
    result = subprocess.run(args, capture_output=True, text=True, check=True)
    return result.stdout.strip()


@contextmanager
def serve(app, port=0):
    sock = socket.socket()
    sock.bind(('127.0.0.1', port))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level='error', access_log=False))
    thread = Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 15
        while not server.started:
            if not thread.is_alive() or time.monotonic() >= deadline:
                raise RuntimeError('Fixture server failed to start')
            time.sleep(.03)
        yield 'http://127.0.0.1:' + str(port)
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()


def fixture(root):
    password = secrets.token_urlsafe(24)
    login = BrowserLogin(password)
    real = create_app(root, app_paths={}, login_password=password,
                      model_probe=lambda _: False, model_list_probe=lambda: [])
    host = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    done, report = Event(), {}
    nonce = secrets.token_urlsafe(24)
    prefix = '/measure/' + nonce
    assets = HTMLResponse(f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>Music codec check</title>
        <button disabled>Start playback checks</button><p role="status">Scanning the fixture library.</p>
        <audio preload="none" playsinline></audio><script src="{prefix}/probe.js"></script></html>''',
        headers={'Cache-Control': 'no-store', 'Content-Security-Policy':
                 "default-src 'none'; script-src 'self'; connect-src 'self'; media-src 'self'; frame-ancestors 'none'"})

    @host.get('/')
    def page(request: Request):
        if not login.valid(request.headers.get('authorization', '')):
            raise HTTPException(401, headers={'WWW-Authenticate': 'Basic realm="OFFLINE-KIT"'})
        return assets

    @host.get(prefix + '/probe.js')
    def script():
        return Response(Path(__file__).with_name('music_codec_probe.js').read_text(), media_type='application/javascript')

    @host.post(prefix + '/result')
    async def collect(request: Request):
        if request.headers.get('origin') != str(request.base_url).rstrip('/'):
            raise HTTPException(403)
        value = await request.body()
        if len(value) > 24000:
            raise HTTPException(413)
        report.update(json.loads(value))
        done.set()
        return {'ok': True}

    host.mount('/', real)
    return host, '/', password, done, report


def measure(browser, root, wait):
    folder = generate(root)
    before = digests(folder)
    app, path, password, done, report = fixture(root)
    external_requests = []
    with serve(app) as origin:
        url = origin + path
        if browser == 'safari':
            print('Open the Safari fixture and press Start playback checks:', url, flush=True)
            print('Fixture login: username kit, password', password, flush=True)
            if not done.wait(wait):
                raise RuntimeError('Safari fixture timed out without a result')
        else:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as playwright:
                engine = playwright.chromium.launch(channel='chrome' if browser == 'chrome' else None)
                try:
                    context = engine.new_context(service_workers='block',
                                                 http_credentials={'username':'kit', 'password':password, 'origin':origin})
                    def route(req):
                        if req.request.url.startswith(origin + '/'):
                            req.continue_()
                        else:
                            external_requests.append(req.request.url.split(':')[0])
                            req.abort()
                    context.route('**/*', route)
                    page = context.new_page()
                    page.goto(url)
                    page.get_by_role('button', name='Start playback checks').click(timeout=30000)
                    page.get_by_text('Completed', exact=True).wait_for(timeout=wait * 1000)
                    report['browser_version'] = engine.version
                finally:
                    engine.close()
    if not done.is_set() or before != digests(folder):
        raise RuntimeError('Incomplete probe or changed audio bytes')
    if browser == 'safari':
        match = re.search(r'Version/([^ ]+) Safari/', report['user_agent'])
        if not match:
            raise RuntimeError('Run the Safari probe in the installed Safari application')
        report['browser_version'] = match[1]
    if {row['format'] for row in report['formats']} != {Path(name).stem for name in ENCODERS}:
        raise RuntimeError('Incomplete codec matrix')
    report.update(browser=browser, os=platform.mac_ver()[0], hardware=command('sysctl', '-n', 'hw.model'),
                  cpu=command('sysctl', '-n', 'machdep.cpu.brand_string'),
                  ram_bytes=int(command('sysctl', '-n', 'hw.memsize')), fixture='temporary host volume; generated quiet stereo tones',
                  ffmpeg=command('ffmpeg', '-version').splitlines()[0], sha256_before_after=before,
                  external_requests=(len(external_requests) if browser != 'safari' else None))
    report['date'] = time.strftime('%Y-%m-%d')
    values = [entry['start_ms'] for track in report['formats'] for entry in track['runs']]
    report['startup_ms_summary'] = {'runs': len(values), 'max_ms': max(values, default=None),
                                    'median_ms': statistics.median(values) if values else None}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', choices=('chromium', 'chrome', 'safari'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--wait', type=int, default=120)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='music-codecs-') as temp:
        report = measure(args.browser, Path(temp), args.wait)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    for item in report['formats']:
        print(item['format'], item.get('error') or ('ms ' + str([r['start_ms'] for r in item['runs']])))
    if report['external_requests'] or any(
        'error' in row or len(row['runs']) != 3 or any(run['start_ms'] >= 1000 for run in row['runs'])
        for row in report['formats']
    ):
        sys.exit(2)


if __name__ == '__main__':
    main()

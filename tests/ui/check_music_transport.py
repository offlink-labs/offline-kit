"""Run real playback/transport/restoration checks in an isolated browser and disposable SSD."""
import argparse
from contextlib import closing
import io
from pathlib import Path
import re
import secrets
import sqlite3
import sys
import tempfile
import threading
import time
from urllib.parse import urlparse
from zipfile import ZipFile

from playwright.sync_api import sync_playwright, expect
import uvicorn

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'tests'), str(REPO / 'src'), str(REPO)]
from music_fixture import populate, tone
from offline_kit.web import create_app


def book(root):
    """A minimal original EPUB lets the test enter the real reader."""
    out = io.BytesIO()
    with ZipFile(out, 'w') as epub:
        epub.writestr('mimetype', 'application/epub+zip')
        epub.writestr('META-INF/container.xml', '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        epub.writestr('book.opf', '<package version="3.0" xmlns="http://www.idpf.org/2007/opf" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">music-fixture</dc:identifier><dc:title>Local reading</dc:title><dc:language>en</dc:language></metadata><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/></spine></package>')
        epub.writestr('a.xhtml', '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Local reading</title></head><body><p>A local reading fixture.</p></body></html>')
    path = root / 'knowledge/read/Local reading.epub'
    path.parent.mkdir()
    path.write_bytes(out.getvalue())
    with closing(sqlite3.connect(root / 'index/catalog.sqlite')) as con, con:
        con.execute('INSERT INTO files(path,name,size,modified_ns,kind) VALUES(?,?,?,?,?)',
                    (str(path.relative_to(root)), path.name, path.stat().st_size, path.stat().st_mtime_ns, 'knowledge'))


def run(dist):
    with tempfile.TemporaryDirectory(prefix='music-transport-') as temp, sync_playwright() as p:
        root = Path(temp)
        populate(root)
        book(root)
        for name in ('Amber', 'Copper', 'Jade'):
            (root / f'knowledge/music/{name}.wav').write_bytes(tone(24))
        password = secrets.token_urlsafe(24)
        app = create_app(root, dist, app_paths={}, login_password=password, model_probe=lambda _: False, model_list_probe=lambda: [])
        server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=0, log_level='error'))
        worker = threading.Thread(target=server.run, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 12
            while not server.started and time.monotonic() < deadline:
                time.sleep(.05)
            port = server.servers[0].sockets[0].getsockname()[1]
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(http_credentials={'username':'kit','password':password})
            errors, external = [], []
            def local(route):
                if urlparse(route.request.url).scheme in {'http','https'} and urlparse(route.request.url).hostname not in {'127.0.0.1','localhost'}:
                    external.append(urlparse(route.request.url).hostname)
                    route.abort()
                else:
                    route.continue_()
            ctx.route('**/*', local)
            page = ctx.new_page()
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            page.goto(f'http://127.0.0.1:{port}')
            def wait_for(expression, timeout=12):
                deadline=time.monotonic()+timeout
                while time.monotonic()<deadline:
                    if page.evaluate(expression):
                        return
                    time.sleep(.1)
                raise AssertionError('Browser state did not reach '+expression)
            nav = page.get_by_role('navigation',name='Main navigation')
            def category(name):
                nav.get_by_role('button',name='Library',exact=True).click()
                page.get_by_role('group',name='Library categories').get_by_role('button',name=name,exact=True).click()
            category('Music')
            page.get_by_role('button',name='Songs',exact=True).click()
            attempts = []
            def history_post(route):
                if route.request.method != 'POST':
                    route.continue_()
                    return
                attempts.append((time.monotonic(), route.request.post_data_json))
                if len(attempts) == 1:
                    route.fulfill(status=503, json={'detail': 'Temporary storage interruption'})
                else:
                    route.continue_()
            page.route('**/api/music/history', history_post)
            page.get_by_role('button',name='Play Morning Light',exact=True).click(timeout=15000)
            wait_for("""async()=>{const r=await (await fetch('/api/music/history?limit=3')).json();return r.items.length===1}""",timeout=15)
            assert len(attempts)==2, attempts
            first_time, first = attempts[0]
            retry_time, retry = attempts[1]
            assert retry_time-first_time >= .9
            assert first['session_id']==retry['session_id'] and first['history_revision']==retry['history_revision']
            assert 6 <= first['listened_seconds'] < retry['listened_seconds']
            page.unroute('**/api/music/history', history_post)
            page.get_by_role('button',name='Play Amber',exact=True).click(timeout=15000)
            dock=page.get_by_role('region',name='Music player')
            wait_for('document.querySelector("audio").duration===24 && document.querySelector("audio").currentTime > .3')
            end=page.locator('audio').evaluate('audio=>audio.duration')
            page.get_by_label('Seek',exact=True).fill(str(end-.4))
            expect(dock.locator('.music-now strong')).to_have_text('Copper',timeout=10000)
            page.get_by_role('button',name='Play Amber',exact=True).click()
            wait_for('document.querySelector("audio").currentTime > .3')
            page.evaluate('window.testAudio=document.querySelector("audio")')
            for name in ('Copper','Jade'):
                page.get_by_label('Queue actions for '+name).click()
                page.get_by_role('button',name='Add to queue',exact=True).click()
                page.get_by_label('Queue actions for '+name).click()
            dock.get_by_role('button',name='Shuffle',exact=True).click()
            dock.get_by_role('button',name='Next song').click()
            expect(dock.locator('.music-now strong')).not_to_have_text('Amber')
            dock.get_by_role('button',name='Previous song').click()
            expect(dock.locator('.music-now strong')).to_have_text('Amber')
            dock.get_by_role('button',name='Shuffle',exact=True).click()
            dock.get_by_role('button',name='Repeat: off').click()
            dock.get_by_role('button',name='Repeat: all').click()
            page.get_by_label('Seek',exact=True).fill('23.6')
            wait_for('window.testAudio.currentTime < 2 && !window.testAudio.paused')
            expect(dock.locator('.music-now strong')).to_have_text('Amber')
            dock.get_by_role('button',name='Mute',exact=True).click()
            assert page.locator('audio').evaluate('a=>a.muted')
            dock.get_by_role('button',name='Repeat: one').click()
            nav.get_by_role('button',name='Chat',exact=True).click()
            nav.get_by_role('button',name='Search',exact=True).click()
            category('Read')
            page.get_by_role('button',name=re.compile('Local reading.epub')).first.click()
            page.get_by_role('button',name='Read book',exact=True).click()
            expect(page.locator('iframe').first).to_be_visible(timeout=15000)
            expect(page.get_by_role('dialog',name='Reading Local reading.epub')).to_be_visible()
            expect(page.get_by_role('button',name='Contents',exact=True)).to_be_enabled()
            assert page.evaluate('!window.testAudio.paused')
            page.get_by_role('button',name=re.compile('Back to library',re.I)).click()
            category('Maps')
            expect(page.locator('.catalog-view')).to_be_visible()
            assert page.evaluate('window.testAudio===document.querySelector("audio") && !window.testAudio.paused && window.testAudio.currentTime>0')
            dock.get_by_role('button',name='Pause',exact=True).click()
            page.get_by_label('Seek',exact=True).fill('7')
            wait_for('''async()=>{const r=await (await fetch('/api/music/playback')).json();return r.state?.position>=6.9 && r.state.queue.length===6 && r.state.muted}''',timeout=12)
            page.reload()
            expect(dock.locator('.music-now strong')).to_have_text('Amber')
            wait_for('document.querySelector("audio").currentTime>=6.9')
            assert page.locator('audio').evaluate('a=>a.paused && a.muted')
            assert not errors and not external,(errors,external)
            dock.get_by_role('button',name='Close player').click()
            expect(dock).to_have_count(0)
            assert page.locator('audio').evaluate('a=>a.paused && !a.getAttribute("src")')
            wait_for('''async()=>{const r=await (await fetch('/api/music/playback')).json();return r.state?.queue.length===0}''')
            page.reload()
            expect(page.get_by_role('region',name='Music player')).to_have_count(0)
            print('Passed actual audio progression, stable shuffle/previous, repeat-one, seek, mute, Chat/Search/Reader/Maps continuity and paused restoration.', browser.version)
            browser.close()
        finally:
            server.should_exit=True
            worker.join(7)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,default=REPO/'frontend/dist')
    run(parser.parse_args().dist.resolve())

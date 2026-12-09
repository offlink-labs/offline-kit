"""Exercise ebook import, recovery, and restart against an isolated CLI or signed app."""

import argparse
from contextlib import contextmanager
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
import uuid

from playwright.sync_api import Error as BrowserError, expect, sync_playwright

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / 'tests'), str(REPO / 'scripts')]
from reader_fixture import epub, mobi
from validate_launcher_backend import Backend, listener_closed


@contextmanager
def launch(workspace, host, kit, resources):
    if resources is not None:
        runtime = resources / 'python/bin/python3'
        command = [str(runtime), '-I', '-B', str(resources / 'backend/scripts/serve_packaged.py'),
                   '--launcher-mode', '--resource-root', str(resources / 'backend'),
                   '--workspace', str(workspace), '--host-state-root', str(host / 'state'),
                   '--static-root', str(resources / 'ui'),
                   '--expected-workspace-identity', kit['workspace_identity'],
                   '--expected-kit-id', kit['kit_id'], '--expected-volume-uuid', kit['volume_uuid']]
        backend = Backend(command, dict(os.environ), host)
        try:
            ready = backend.event()
            assert ready.get('event') == 'ready', 'Packaged backend did not start'
            port = ready['port']
            backend.send('open', str(uuid.uuid4()))
            event = backend.event()
            assert event.get('event') == 'session', 'No packaged handoff'
            try:
                yield port, event['url'], None
            finally:
                backend.send('stop')
                assert backend.event().get('event') == 'stopped'
                assert backend.wait() == 0
        finally:
            backend.close()
    else:
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        read_fd, write_fd = os.pipe()
        env = {**os.environ, 'PYTHONPATH': str(workspace / 'src'), 'PYTHONDONTWRITEBYTECODE': '1',
               'OFFLINE_KIT_LOGIN_OUTPUT_FD': str(write_fd)}
        with (host / 'cli.log').open('wb') as log:
            process = subprocess.Popen([sys.executable, '-m', 'offline_kit.cli_server', '--port', str(port)],
                                       pass_fds=(write_fd,), env=env, cwd=workspace, stderr=log)
            os.close(write_fd)
            try:
                with os.fdopen(read_fd) as password_file:
                    password = password_file.readline().strip()
                assert password, 'CLI did not supply a login'
                yield port, f'http://127.0.0.1:{port}/', {'username': 'kit', 'password': password}
            finally:
                process.terminate()
                process.wait(timeout=12)
    assert listener_closed(port), 'App listener remained open'

def prepare(source, parent, host, resources):
    if resources is None:
        for rel in ('src', 'scripts', 'config', 'packages', 'schemas', 'frontend/dist'):
            shutil.copytree(source / rel, parent / rel, ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
        subprocess.run([sys.executable, 'scripts/index.py', 'run'], cwd=parent, check=True, capture_output=True)
        return parent, None
    runtime = resources / 'python/bin/python3'

    def setup(request):
        result = subprocess.run([str(runtime), '-I', '-B', str(resources / 'backend/scripts/workspace_setup.py')],
                                input=json.dumps(request), cwd=host, check=True, text=True, capture_output=True)
        final = next(event for line in reversed(result.stdout.splitlines())
                     if 'ok' in (event := json.loads(line)))
        assert final['ok'], 'Packaged fixture setup failed'
        return final['result']
    info = setup({'action': 'inspect', 'path': str(parent)})
    kit = setup({'action': 'create', 'parent': str(parent), 'name': 'EBK Fixture',
                 'expected_parent_identity': info['parent_identity']})
    return Path(kit['workspace']), kit

def connect(browser, url, credentials, faults=None):
    context = browser.new_context(http_credentials=credentials, viewport={'width': 1360, 'height': 880})
    blocked = []
    faults = faults if faults is not None else {}

    def route(call):
        target = urlsplit(call.request.url)
        if target.hostname != '127.0.0.1':
            blocked.append(target.hostname)
            call.abort()
        elif target.path == '/api/jobs/index' and faults.pop('index', False):
            call.fulfill(status=503, json={'detail': 'Index was unavailable.'})
        elif target.path == '/api/books/import' and call.request.headers.get('x-file-name') == faults.get('pause_import'):
            faults['paused_request'] = call
        elif target.path.endswith('/reading-state') and call.request.method == 'PUT' and faults.get('save'):
            call.fulfill(status=503, json={'detail': 'Workspace unavailable'})
        else:
            call.continue_()
    context.route('**/*', route)
    page = context.new_page()
    page.goto(url)
    navigation = page.get_by_role('navigation', name='Main navigation')
    expect(navigation.get_by_role('button', name='Books', exact=True)).to_have_count(0)
    navigation.get_by_role('button', name='Library', exact=True).click()
    page.get_by_role('group', name='Library categories').get_by_role('button', name='Books', exact=True).click()
    expect(page.get_by_role('heading', name='Books', exact=True)).to_be_visible()
    return context, page, blocked

def pick(page, files):
    with page.expect_file_chooser() as event:
        page.get_by_role('button', name='Import books').click()
    event.value.set_files([str(file) for file in files])

def state(page, endpoint):
    return page.evaluate("""async endpoint => {
      const token = sessionStorage.getItem('offlink.launcher.session');
      const response = await fetch(endpoint, {headers: token ? {Authorization:'Bearer '+token}: {}});
      if (!response.ok) throw Error('Reading state unavailable');
      return await response.json();
    }""", endpoint)

def chapter(reader, page):
    expect(reader.get_by_role('button', name='Contents', exact=True)).to_be_enabled()
    reader.get_by_role('button', name='Contents', exact=True).click()
    reader.get_by_role('button', name='Trail notes', exact=True).click()
    expect(page.locator('.reader-progress')).to_contain_text('Trail notes')
    expect(reader.get_by_role('button', name='Trail notes', exact=True)).to_have_attribute('aria-current', 'location')
    reader.get_by_role('button', name='Close panel').click()


def cancel_batch(page, files, workspace, faults):
    selection = [(files / name, mobi()) for name in ('01-completed.mobi', '02-cancelled.mobi', '03-pending.mobi')]
    for path, content in selection:
        path.write_bytes(content)
    faults['pause_import'] = selection[1][0].name
    pick(page, [path for path, _ in selection])
    results = page.get_by_role('region', name='Import results')
    expect(results.get_by_role('status')).to_have_text('Copying 2 of 3…')
    expect(results.get_by_text('Copied to the SSD.', exact=True)).to_have_count(1)
    page.get_by_role('button', name='Cancel import').click()
    expect(results.get_by_text('Cancelled before copying.', exact=True)).to_be_visible()
    expect(results.get_by_text('Copy cancelled.', exact=False)).to_be_visible()
    expect(results.get_by_role('status')).to_have_text('Books shelf updated.', timeout=30000)
    pending = faults.pop('paused_request')
    faults.pop('pause_import')
    try:
        pending.abort()
    except BrowserError:
        # Chromium may have already discarded the aborted browser request.
        pass
    for index, (path, content) in enumerate(selection):
        assert path.read_bytes() == content, 'Import changed a selected original'
        target = workspace / 'knowledge/read' / path.name
        if index == 0:
            assert target.read_bytes() == content, 'A completed copy was lost on cancel'
        else:
            assert not target.exists(), 'A cancelled file was published'
    assert not list((workspace / 'knowledge/read').glob('.*.upload.part'))


def bookmark_saved(reader):
    reader.get_by_role('button', name='Bookmarks', exact=True).click()
    expect(reader.get_by_role('button', name='Remove current bookmark')).to_be_visible()
    reader.get_by_role('button', name='Close panel').click()


def check_entries(page, item_id, saved):
    navigation = page.get_by_role('navigation', name='Main navigation')
    for view, label in [('Library', 'Back to library'), ('Search', 'Back to Search')]:
        navigation.get_by_role('button', name=view, exact=True).click()
        item = page.locator(f'#catalog-item-{item_id}')
        if view == 'Library':
            page.get_by_role('group', name='Library categories').get_by_role('button', name='Read', exact=True).click()
            page.get_by_role('button', name='Browse files').click()
            item.click()
            trigger = page.get_by_label('Open field.epub with')
            trigger.select_option('offline-kit')
        else:
            search = page.get_by_label('Search your local catalog')
            search.fill('field.epub')
            search.press('Enter')
            if page.get_by_role('button', name='Card view', exact=True).count():
                page.get_by_role('button', name='Card view', exact=True).click()
            trigger = page.locator('.search-result').filter(has=item).get_by_role('button', name='Read book')
            trigger.click()
        reader = page.get_by_role('dialog', name='Reading field.epub')
        expect(reader.get_by_role('button', name='Contents', exact=True)).to_be_enabled()
        expect(page.locator('.reader-progress')).to_contain_text('Trail notes')
        bookmark_saved(reader)
        reader.get_by_role('button', name=label, exact=False).click()
        expect(trigger).to_be_focused()
        current = state(page, f'/api/items/{item_id}/reading-state')
        assert current['location'] == saved['location'] and current['bookmarks'] == saved['bookmarks']
    navigation.get_by_role('button', name='Library', exact=True).click()
    page.get_by_role('group', name='Library categories').get_by_role('button', name='Read', exact=True).click()


def check_save_recovery(page, endpoint, workspace, faults, mode, trigger):
    reader = page.get_by_role('dialog', name='Reading Field Notes')
    before = state(page, endpoint)
    disconnected = workspace.with_name(workspace.name + '-unavailable')
    if mode == 'cli':
        # Move only the disposable root. The real CLI sees its pinned workspace disappear.
        workspace.rename(disconnected)
    else:
        # An invalidated packaged session requires a new connection. Model the failed
        # write for testing the shared dialog without invalidating the session itself.
        faults['save'] = True
    try:
        reader.get_by_role('button', name='Reading appearance').click()
        reader.get_by_label('Theme', exact=True).select_option('dark')
        reader.get_by_role('button', name='Back to Books', exact=False).click()
        expect(reader.get_by_role('alert')).to_contain_text('Reading progress could not be saved')
        expect(reader.get_by_role('button', name='Close without saving')).to_be_visible()
    finally:
        if mode == 'cli':
            disconnected.rename(workspace)
        faults['save'] = False

    assert state(page, endpoint)['preferences'] == before['preferences'], 'A failed write changed saved preferences'
    reader.get_by_role('button', name='Retry saving').click()
    expect(reader.get_by_role('button', name='Retry saving')).to_have_count(0)
    expect(reader.get_by_text('Reading progress could not be saved', exact=False)).to_have_count(0)
    assert state(page, endpoint)['preferences']['theme'] == 'dark', 'Retry did not persist the pending save'

    faults['save'] = True
    try:
        reader.get_by_label('Theme', exact=True).select_option('light')
        reader.get_by_role('button', name='Back to Books', exact=False).click()
        expect(reader.get_by_role('button', name='Close without saving')).to_be_visible()
        reader.get_by_role('button', name='Close without saving').click()
        expect(trigger).to_be_focused()
    finally:
        faults['save'] = False
    assert state(page, endpoint)['preferences']['theme'] == 'dark', 'Closing discarded the wrong state'

def check(browser, source, parent, host, resources):
    workspace, kit = prepare(source, parent, host, resources)
    mode = 'cli' if resources is None else 'packaged'
    files = host / 'selection'
    files.mkdir()
    origins = [('field.epub', epub()), ('notes.mobi', mobi()), ('guide.pdf', b'%PDF-fixture')]
    for name, content in origins:
        (files / name).write_bytes(content)
    browser_version = browser.version
    with launch(workspace, host, kit, resources) as (port, url, credentials):
        faults = {'index': True}
        context, page, blocked = connect(browser, url, credentials, faults)
        pick(page, [files / name for name, _ in origins])
        expect(page.get_by_role('button', name='Retry indexing')).to_be_visible()
        expect(page.get_by_text('Choose an EPUB or MOBI file.', exact=True)).to_be_visible()
        expect(page.get_by_text('Copied to the SSD.', exact=True)).to_have_count(2)
        page.get_by_role('button', name='Retry indexing').click()
        expect(page.get_by_text('Books shelf updated.', exact=True)).to_be_visible(timeout=30000)
        pick(page, [files / 'field.epub'])
        expect(page.get_by_text('A file with that name already exists', exact=False)).to_be_visible()
        assert (workspace/'knowledge/read/field.epub').read_bytes() == origins[0][1]
        assert (workspace/'knowledge/read/notes.mobi').read_bytes() == mobi()
        assert not (workspace/'knowledge/read/guide.pdf').exists()
        for name, content in origins:
            assert (files/name).read_bytes() == content

        begin = page.get_by_role('button', name='Read Field Notes', exact=True)
        begin.click()
        reader = page.get_by_role('dialog', name='Reading Field Notes')
        chapter(reader, page)
        renderer = urlsplit(next(frame.url for frame in page.frames if frame.url.endswith('/reader')))
        assert renderer.hostname == '127.0.0.1' and renderer.port != port
        connection = HTTPConnection('127.0.0.1', renderer.port, timeout=2)
        connection.request('GET', '/api/books')
        assert connection.getresponse().status == 403
        connection.close()
        reader.get_by_role('button', name='Bookmarks', exact=True).click()
        reader.get_by_role('button', name='Bookmark this location').click()
        expect(reader.get_by_role('button', name='Remove current bookmark')).to_be_visible()
        reader.get_by_role('button', name='Reading appearance').click()
        for theme in ('dark', 'light', 'sepia'):
            reader.get_by_label('Theme', exact=True).select_option(theme)
            expect(reader).to_have_class(f'offlink-reader theme-{theme}')
        reader.get_by_role('button', name='Close panel').press('Escape')
        expect(reader.get_by_role('button', name='Reading appearance')).to_be_focused()
        reader.get_by_role('button', name='Back to Books', exact=False).click()
        expect(begin).to_be_focused()
        shelf = state(page, '/api/books')
        epub_id = next(book['id'] for book in shelf['items'] if book['format'].lower() == 'epub')
        endpoint = f'/api/items/{epub_id}/reading-state'
        saved = state(page, endpoint)
        assert saved['location'] and saved['bookmarks'][0]['location'] == saved['location']
        assert saved['preferences']['theme'] == 'sepia'
        context.close()
        assert not blocked, blocked
    assert listener_closed(renderer.port), 'Renderer listener remained open'
    with launch(workspace, host, kit, resources) as (_, url, credentials):
        faults = {}
        context, page, blocked = connect(browser, url, credentials, faults)
        page.get_by_role('button', name='Resume reading').click()
        reader = page.get_by_role('dialog', name='Reading Field Notes')
        expect(reader.get_by_role('button', name='Contents', exact=True)).to_be_enabled()
        expect(page.locator('.reader-progress')).to_contain_text('Trail notes')
        expect(reader).to_have_class('offlink-reader theme-sepia')
        reader.get_by_role('button', name='Bookmarks', exact=True).click()
        expect(reader.get_by_role('button', name='Remove current bookmark')).to_be_visible()
        reader.get_by_role('button', name='Back to Books', exact=False).click()
        restored = state(page, endpoint)
        assert restored['bookmarks'] == saved['bookmarks'] and restored['location'] == saved['location']
        check_entries(page, epub_id, saved)
        page.get_by_role('button', name='Read MOBI notes', exact=True).click()
        reader = page.get_by_role('dialog', name='Reading MOBI notes')
        expect(reader.get_by_role('button', name='Find', exact=True)).to_be_enabled()
        page.set_viewport_size({'width': 390, 'height': 820})
        reader.get_by_role('button', name='Contents', exact=True).click()
        assert reader.evaluate('element => element.scrollWidth <= element.clientWidth')
        reader.get_by_role('button', name='Find', exact=True).click()
        reader.get_by_label('Search text').fill('Compass')
        reader.get_by_role('button', name='Search book').click()
        expect(reader.get_by_text('1 matches', exact=True)).to_be_visible()
        renderer = urlsplit(next(frame.url for frame in page.frames if frame.url.endswith('/reader')))
        reader.get_by_role('button', name='Back to Books', exact=False).click()
        page.set_viewport_size({'width': 1360, 'height': 880})
        trigger = page.get_by_role('button', name='Read Field Notes', exact=True)
        trigger.click()
        expect(page.get_by_role('dialog', name='Reading Field Notes').get_by_role('button', name='Contents', exact=True)).to_be_enabled()
        check_save_recovery(page, endpoint, workspace, faults, mode, trigger)
        cancel_batch(page, files, workspace, faults)
        context.close()
        assert not blocked, blocked
    assert listener_closed(renderer.port)
    print(json.dumps({'mode': mode, 'browser_version': browser_version, 'result': 'passed',
                      'external_browser_requests': 0, 'formats': ['EPUB', 'MOBI']}), flush=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace-parent', type=Path, required=True,
                        help='Directory on a mounted SSD for a temporary library')
    parser.add_argument('--source', type=Path, default=REPO,
                        help='CLI source and its already built frontend/dist')
    parser.add_argument('--app', type=Path, help='Use a signed development .app and its bundled backend')
    args = parser.parse_args()
    parent = args.workspace_parent.resolve(strict=True)
    source = args.source.resolve(strict=True)
    resources = args.app.resolve(strict=True) / 'Contents/Resources' if args.app else None
    if not parent.is_dir() or parent.parts[:2] != ('/', 'Volumes') or len(parent.parts) < 3:
        parser.error('Choose a fixture parent on a mounted SSD under /Volumes')
    if resources is None and not (source / 'frontend/dist/reader.html').is_file():
        parser.error('Build frontend/dist from the selected source first')
    if resources is not None:
        subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(args.app)], check=True)
    with tempfile.TemporaryDirectory(prefix='.ebk-fixture-', dir=parent) as fixture, \
            tempfile.TemporaryDirectory(prefix='ebk-host-') as host, sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            check(browser, source, Path(fixture), Path(host), resources)
        finally:
            browser.close()


if __name__ == '__main__':
    main()

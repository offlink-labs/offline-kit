"""Subject visibility lifecycle using synthetic APIs; never reads real content."""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

repo = Path(__file__).resolve().parents[2]
build = Path(os.environ['OFFLINE_KIT_UI_BUILD_DIR'])
rules = json.loads((repo / 'packages/contracts/category-formats.json').read_text())['categories']
counts = {}
state = {'jobs': 0, 'categories': 0, 'imported': False}
errors = []


def handle(route):
    url = urlparse(route.request.url)
    path = url.path
    if path == '/api/music/playback':
        return route.fulfill(json={'revision': 0, 'history_revision': 0, 'state': None})
    if path == '/api/music/favorites':
        return route.fulfill(json={'items': []})
    if path == '/api/music/history':
        return route.fulfill(json={'items': [], 'history_revision': 0})
    if path == '/api/repositories':
        return route.fulfill(json={'items': [], 'warnings': []})
    if path == '/api/music/scan':
        return route.fulfill(json={'id': 'scan', 'state': 'completed', 'done': 0, 'errors': []})
    if path in ('/api/music/tracks', '/api/music/playlists'):
        return route.fulfill(json={'items': [], 'next_offset': None})
    if path == '/api/categories':
        state['categories'] += 1
        return route.fulfill(json={'categories': [dict(name=name, count=counts.get(name, 0),
            visible=not rule.get('hide_when_empty') or counts.get(name, 0) > 0)
            for name, rule in rules.items()]})
    if path == '/api/catalog':
        return route.fulfill(json=dict(items=[], registered_items=[], next_offset=None, sources=[], warnings=[]))
    if path == '/api/library/packs':
        return route.fulfill(json={'packs':[], 'documents':[], 'index_current':True, 'index_state':'completed', 'total':0, 'next_offset':None})
    if path == '/api/health':
        return route.fulfill(json={'status': 'ready'})
    if path == '/api/session':
        return route.fulfill(json={'csrf_token': 'synthetic'})
    if path == '/api/library/files':
        state['imported'] = True
        counts['Books'] = 1
        return route.fulfill(json={'path': 'knowledge/books/fixture.txt', 'bytes': 8, 'sha256': '0'*64})
    if path == '/api/jobs/index':
        state['jobs'] += 1
        return route.fulfill(json={'id': f"fixture-{state['jobs']}", 'kind': 'index', 'state': 'completed', 'done': 1})
    if path.startswith('/api/'):
        return route.fulfill(status=503, json={'detail': 'Not part of this fixture'})
    asset = build / (path.lstrip('/') or 'index.html')
    assert asset.resolve().is_relative_to(build.resolve())
    return route.fulfill(body=asset.read_bytes(), content_type=mimetypes.guess_type(str(asset))[0] or 'application/octet-stream')


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    page.route('**/*', handle)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto('http://category-fixture.test/')
    for category in [name for name, rule in rules.items() if not rule.get('hide_when_empty')]:
        page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Library', exact=True).click()
        chips = page.get_by_role('group', name='Library categories')
        for subject, rule in rules.items():
            if rule.get('hide_when_empty'):
                expect(chips.get_by_role('button', name=subject, exact=True)).to_have_count(0)
        chips.get_by_role('button', name=category, exact=True).click()
        if category == 'Maps':
            page.get_by_role('button', name='View regional files on this SSD').click()
        table = page.get_by_role('table', name='Library items', exact=True)
        expect(table).to_be_visible()
        expect(table.get_by_role('columnheader')).to_have_text(['Name','Type','Size','Format','Source','Readiness'])
        expect(table.get_by_text('No matching items', exact=True)).to_be_visible()
        expect(page.get_by_text('0 items shown', exact=True)).to_be_visible()
    assert not errors, errors
    browser.close()
print('PASS: all nine empty base categories retain six-column table and zero count; empty subjects hidden.')

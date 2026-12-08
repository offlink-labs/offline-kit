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
counts = {'Medical': 1}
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
    home_query = page.get_by_label('Search your local catalog', exact=True)
    home_query.fill('  fixture term  ')
    home_query.press('Enter')
    catalog_query = page.locator('#catalog-query')
    expect(catalog_query).to_have_value('fixture term')
    page.locator('.catalog-search').get_by_role('button', name='Clear', exact=True).click()
    expect(catalog_query).to_have_value('')
    expect(catalog_query).to_be_focused()
    page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Library', exact=True).click()
    chips = page.get_by_role('group', name='Library categories')
    expect(chips.get_by_role('button', name='Medical', exact=True)).to_be_visible()
    for name in ['Programming', 'Survival', 'Books', 'Travel', 'Global Info']:
        expect(chips.get_by_role('button', name=name, exact=True)).to_have_count(0)
    chips.get_by_role('button', name='Medical', exact=True).click()
    page.get_by_label('Search this library', exact=True).fill('no matching content')
    page.locator('.catalog-search').get_by_role('button', name='Search', exact=True).click()
    expect(page.get_by_text('No matching items', exact=True)).to_be_visible()
    expect(chips.get_by_role('button', name='Medical', exact=True)).to_be_visible()
    counts['Programming'] = 1
    maintenance = page.locator('.catalog-maintenance')
    maintenance.locator('summary').click()
    trigger = maintenance.get_by_role('button', name='Reindex now', exact=True)
    decision = page.get_by_role('dialog', name='Reindex now', exact=True)
    trigger.click()
    expect(decision.get_by_role('button', name='Cancel')).to_be_focused()
    page.keyboard.press('Escape')
    expect(decision).to_have_count(0)
    expect(trigger).to_be_focused()
    assert state['jobs'] == 0
    trigger.click()
    decision.get_by_role('button', name='Reindex now', exact=True).click()
    expect(chips.get_by_role('button', name='Programming', exact=True)).to_be_visible()
    counts['Medical'] = 0
    trigger.click()
    decision.get_by_role('button', name='Reindex now', exact=True).click()
    expect(chips.get_by_role('button', name='Medical', exact=True)).to_have_count(0)
    expect(chips.get_by_role('button', name='All', exact=True)).to_have_attribute('aria-pressed', 'true')
    expect(page.get_by_text('Medical has no indexed content. Showing all categories.', exact=True)).to_be_visible()
    page.get_by_label('Add files', exact=True).set_input_files({'name': 'fixture.txt', 'mimeType': 'text/plain', 'buffer': b'synthetic'})
    expect(chips.get_by_role('button', name='Books', exact=True)).to_be_visible()
    assert state['imported'] and state['jobs'] == 3, state
    assert not errors, errors
    browser.close()
print('PASS: populated subjects visible; empty subjects hidden; no-result search preserves categories; maintenance reveals content and hides removed category; import refreshes visibility; no browser errors.')

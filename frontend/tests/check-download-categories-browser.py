"""Mocked download/category lifecycle; no network, downloads, or SSD index writes.

Run with OFFLINE_KIT_UI_BUILD_DIR pointing at a staged production build.
"""
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect

build = Path(os.environ['OFFLINE_KIT_UI_BUILD_DIR']).resolve()


def run(browser, scenario):
    page = browser.new_page(viewport={'width':1440,'height':1000})
    state = {'indexes': 0, 'allow_completion': scenario != 'remount', 'catalog_queries': []}
    errors = []
    asset = dict(id='medical-fixture', status='PLANNED', estimated_bytes=10,
                 max_bytes=100, destination='knowledge/medical/guide.pdf',
                 source_url='https://example.invalid/guide.pdf', license='Fixture')
    pack = dict(id='medical', description='Synthetic medical reference',
                estimated_bytes=10, max_bytes=100, assets=[asset],
                plan_id='f' * 64, storage_bytes=500)

    def job(kind, status, number=1):
        return dict(id=f'{kind}-{number}', kind=kind, state=status,
                    progress=100 if status == 'completed' else 0, done=1, total=1,
                    error='Synthetic failure' if status == 'failed' else None)

    def handle(route):
        url = urlparse(route.request.url)
        path = url.path
        if path == '/api/music/playback':
            return route.fulfill(json={'revision':0, 'history_revision':0, 'state':None})
        if path == '/api/music/favorites':
            return route.fulfill(json={'items':[]})
        if path == '/api/music/history':
            return route.fulfill(json={'history_revision':0, 'items':[]})
        if path == '/api/packs':
            return route.fulfill(json={'packs': [pack]})
        if path == '/api/library/packs':
            return route.fulfill(json={'packs':[], 'documents':[], 'index_current':True, 'index_state':'completed', 'total':0, 'next_offset':None})
        if path == '/api/health':
            return route.fulfill(json={'status': 'ready', 'free_bytes': 100000})
        if path == '/api/session':
            return route.fulfill(json={'csrf_token': 'fixture'})
        if path == '/api/jobs/download':
            assert route.request.post_data_json['plan_id'] == pack['plan_id']
            return route.fulfill(json=job('download', 'queued'))
        if path == '/api/jobs/download-1':
            return route.fulfill(json=job('download', 'failed' if scenario == 'failed-download' else 'completed'))
        if path == '/api/jobs/index':
            state['indexes'] += 1
            status = 'failed' if scenario == 'retry' and state['indexes'] == 1 else 'queued'
            return route.fulfill(json=job('index', status, state['indexes']))
        if path.startswith('/api/jobs/index-'):
            return route.fulfill(json=job('index', 'completed' if state['allow_completion'] else 'running', state['indexes']))
        if path == '/api/categories':
            return route.fulfill(json={'categories': [{'name': 'Medical', 'count': 1, 'visible': True}]})
        if path == '/api/catalog':
            state['catalog_queries'].append(parse_qs(url.query))
            return route.fulfill(json=dict(items=[], registered_items=[], next_offset=None, sources=[], warnings=[]))
        if path.startswith('/api/'):
            return route.fulfill(status=503, json={'detail': 'Outside fixture scope'})
        file = build / (path.lstrip('/') or 'index.html')
        assert file.resolve().is_relative_to(build)
        return route.fulfill(body=file.read_bytes(), content_type=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')

    page.route('**/*', handle)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto('http://download-category.test/')
    nav = page.get_by_role('navigation', name='Main navigation')
    nav.get_by_role('button', name='Download', exact=True).click()
    page.get_by_role('button', name='Preview plan for Medical', exact=True).click()
    page.get_by_role('button', name='Start download', exact=True).click()
    page.get_by_role('dialog', name='Download pack', exact=True).get_by_role('button', name='Download pack', exact=True).click()
    if scenario == 'failed-download':
        expect(page.get_by_text('Synthetic failure', exact=True)).to_be_visible()
        expect(page.get_by_role('button', name='View in Medical', exact=True)).to_have_count(0)
        assert state['indexes'] == 0
    else:
        if scenario == 'retry':
            page.get_by_role('button', name='Retry library refresh', exact=True).click()
        elif scenario == 'remount':
            expect(page.get_by_text('Updating your library…', exact=True)).to_be_visible()
            nav.get_by_role('button', name='Home', exact=True).click()
            nav.get_by_role('button', name='Download', exact=True).click()
            expect(page.get_by_text('Updating your library…', exact=True)).to_be_visible()
            assert state['indexes'] == 1
            state['allow_completion'] = True
        page.get_by_role('button', name='View in Medical', exact=True).click()
        expect(page.get_by_role('heading', name='Your offline library', exact=True)).to_be_visible()
        expect(page.locator('.category-chips button[data-category="Medical"]')).to_have_attribute('aria-pressed', 'true')
        assert any(query.get('category') == ['Medical'] for query in state['catalog_queries'])
        assert state['indexes'] == (2 if scenario == 'retry' else 1)
    assert not errors, errors
    page.close()


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    for scenario in ('completed', 'retry', 'failed-download', 'remount'):
        run(browser, scenario)
    browser.close()
print('PASS: completed download refreshes library and opens its subject; refresh failure retries; failed download never indexes; tab remount does not duplicate indexing.')

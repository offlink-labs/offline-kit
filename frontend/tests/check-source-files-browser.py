"""Synthetic map catalog browser regression. No real files or native apps are opened.

Run with OFFLINE_KIT_UI_BUILD_DIR pointing to a staged production build.
"""
import json
import mimetypes
import os
from pathlib import Path
import re
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect

repo = Path(__file__).resolve().parents[2]
build = Path(os.environ['OFFLINE_KIT_UI_BUILD_DIR'])
regions = json.loads((repo/'config/map-regions.json').read_text())['regions']
items = []
for region in regions:
    for path in [region['raw_path'], region['derived_path']]:
        items.append(dict(id=len(items)+1, name=Path(path).name, path=path, kind='maps',
            entry_type='file', categories=['Maps'], readiness='Limited support',
            ready_action='GIS data; no integrated viewer for this format.',
            source_id='fixture', source_url='https://example.invalid/maps', source_version='Fixture',
            license='Fixture', source_verified_at=None, last_verified=None, size=100,
            parse_status='unsupported', preview_available=False, locate_available=True, handoffs=[]))
for path in ['maps/raw/us-georgia-latest.osm.pbf.corrupt']:
    items.append({**items[0], 'id':len(items)+1, 'name':Path(path).name, 'path':path})
located = []
errors = []
mode = {'paged': False, 'regional_error': False}

def handle(route):
    url = urlparse(route.request.url)
    path = url.path
    if path == '/api/categories':
        rules=json.loads((repo/'packages/contracts/category-formats.json').read_text())['categories']
        return route.fulfill(json={'categories':[dict(name=name,count=1,visible=True) for name in rules]})
    if path == '/api/runtime':
        return route.fulfill(json={'apps':[], 'model_available':False, 'service_available':False, 'models':[]})
    if path == '/api/music/playback':
        return route.fulfill(json={'revision':0,'history_revision':0,'state':None})
    if path == '/api/music/history':
        return route.fulfill(json={'history_revision':0,'items':[]})
    if path == '/api/music/scan':
        return route.fulfill(json={'state':'completed','done':0,'errors':[]})
    if path.startswith('/api/music/'):
        return route.fulfill(json={'items':[],'next_offset':None})
    if path == '/api/catalog':
        query = parse_qs(url.query)
        matches = [item for item in items if query.get('q', [''])[0].lower() in item['name'].lower()]
        offset = int(query.get('offset', ['0'])[0])
        if mode['paged']:
            # First page has originals only, companions arrive on the next page.
            matches = matches[::2] + matches[1::2]
            batch = matches[offset:offset+6]
            next_offset = offset+6 if offset+6 < len(matches) else None
        else:
            batch, next_offset = matches, None
        return route.fulfill(json=dict(items=batch, registered_items=[], next_offset=next_offset, sources=['fixture'], warnings=[]))
    if path == '/api/health':
        return route.fulfill(json={'status':'ready'})
    if path == '/api/session':
        return route.fulfill(json={'csrf_token':'synthetic'})
    if path.startswith('/api/maps/regions/'):
        return route.fulfill(status=404,json={'detail':'Not Found'})
    if path == '/api/maps/status':
        if mode['regional_error']:
            return route.fulfill(json={'ready':True,'max_zoom':5,'bytes':32826195})
        return route.fulfill(json={'ready':False, 'detail':'Synthetic fixture', 'recovery':'No map data needed for catalog checks.'})
    match = re.fullmatch(r'/api/items/(\d+)(/recent|/locate)?', path)
    if match:
        if match[2] == '/locate':
            located.append(int(match[1]))
        return route.fulfill(json=next(item for item in items if item['id']==int(match[1])) if not match[2] else {'status':'ok'})
    if path.startswith('/api/'):
        return route.fulfill(status=503, json={'detail':'Not part of this fixture'})
    asset = build / (path.lstrip('/') or 'index.html')
    assert asset.resolve().is_relative_to(build.resolve())
    return route.fulfill(body=asset.read_bytes(), content_type=mimetypes.guess_type(str(asset))[0] or 'application/octet-stream')

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={'width':1440,'height':1000})
    page.route('**/*', handle)
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('dialog', lambda dialog: dialog.accept())
    page.goto('http://map-catalog.test/')
    nav = page.get_by_role('navigation', name='Main navigation')
    nav.get_by_role('button', name='Library', exact=True).click()
    page.get_by_role('group', name='Library categories').get_by_role('button', name='Maps', exact=True).click()
    expect(page.locator('.library-card')).to_have_count(5)
    buttons=page.locator('.category-buttons')
    assert buttons.evaluate('(e)=>e.scrollHeight>e.clientHeight && e.clientHeight<=parseFloat(getComputedStyle(e).maxHeight)+1')
    assert buttons.evaluate('(e)=>getComputedStyle(e).gridTemplateColumns.split(" ").length===2')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')

    expect(page.get_by_text('5 items shown', exact=True)).to_be_visible()
    card = page.locator('.library-card').filter(has_text='Valencia, Spain')
    expect(card).to_contain_text('2 source files')
    expect(page.get_by_text('Choose format', exact=True)).to_have_count(0)
    card.click()
    expect(page.get_by_role('button', name='View map', exact=True)).to_have_count(1)
    expect(page.get_by_role('button',name='Locate',exact=True)).not_to_be_visible()
    page.locator('.map-source-files summary').click()
    picker = page.get_by_role('group', name='Source file details')
    picker.get_by_role('button', name=re.compile('High resolution')).click()
    expect(page.get_by_text('Selected source: es-valencia-latest.gpkg', exact=True)).to_be_visible()
    page.get_by_role('button', name='Locate', exact=True).click()
    expect(page.get_by_text('Revealed in Finder.', exact=True)).to_be_visible()
    assert located == [8], located
    picker.get_by_role('button', name=re.compile('Low resolution')).click()
    page.get_by_role('button', name='Locate', exact=True).click()
    expect(page.get_by_text('Revealed in Finder.', exact=True)).to_be_visible()
    assert located == [8,7], located
    page.get_by_role('button', name='Close item details').click()
    expect(card).to_be_focused()
    page.get_by_role('button', name='Table view', exact=True).click()
    expect(page.locator('tbody tr')).to_have_count(5)
    page.get_by_role('button', name='Card view', exact=True).click()
    mode['paged'] = True
    nav.get_by_role('button', name='Library', exact=True).click()
    expect(page.locator('.library-card')).to_have_count(5)
    page.locator('.library-results-summary').get_by_role('button', name='See more').click()
    expect(page.locator('.library-results-summary').get_by_role('button', name='See more')).to_have_count(0)
    expect(page.locator('.library-card')).to_have_count(5)
    expect(page.locator('.library-card').filter(has_text='Valencia, Spain')).to_contain_text('2 source files')
    mode['paged'] = False
    nav.get_by_role('button', name='Search', exact=True).click()
    page.get_by_label('Search your local catalog', exact=True).fill('valencia')
    page.locator('.catalog-search').get_by_role('button', name='Search', exact=True).click()
    # Unified Search keeps each source file independently addressable.
    expect(page.locator('.search-result')).to_have_count(2)
    page.get_by_role('button', name='Details', exact=True).first.click()
    page.locator('.map-source-files summary').click()
    expect(page.get_by_role('group', name='Source file details').get_by_role('button')).to_have_count(1)
    page.get_by_role('button', name='Close item details').click()
    page.get_by_label('Search your local catalog', exact=True).fill('.gpkg')
    page.locator('.catalog-search').get_by_role('button', name='Search', exact=True).click()
    expect(page.locator('.search-result')).to_have_count(5)
    page.get_by_role('button', name='Details', exact=True).first.click()
    page.locator('.map-source-files summary').click()
    expect(page.get_by_role('group', name='Source file details').get_by_role('button')).to_have_count(1)
    page.set_viewport_size({'width':390,'height':844})
    expect(page.get_by_role('group', name='Source file details')).to_be_visible()
    mode['regional_error'] = True
    page.get_by_role('button', name='View map', exact=True).click()
    expect(page.get_by_text('The regional map service is not active.', exact=False)).to_be_visible()
    expect(page.locator('.map-canvas')).not_to_be_visible()
    page.set_viewport_size({'width':1440,'height':1000})
    nav.get_by_role('button',name='Library',exact=True).click()
    category_group=page.get_by_role('group',name='Library categories')
    for name in ['Docs','Maps','All']:
        category_group.get_by_role('button',name=name,exact=True).click()
        expect(category_group.get_by_role('button',name=name,exact=True)).to_have_attribute('aria-pressed','true')
        expect(page.locator('.category-chips [aria-pressed="true"]')).to_have_count(1)
    page.locator('.library-card').filter(has_text='Valencia, Spain').click()
    page.get_by_role('button',name='View map',exact=True).click()
    expect(page.locator('#offline-map-viewer')).to_be_visible()
    category_group.get_by_role('button',name='Music',exact=True).click()
    expect(page.locator('#offline-map-viewer')).to_have_count(0)
    expect(page.get_by_role('region', name='Music library')).to_be_visible()
    assert not errors, errors
    browser.close()
print('PASS: source files collapsed initially, high/low labels retain file IDs, no format-switch badges; five cards, both layouts, per-format Locate, focus return, pagination, search, filtered formats, narrow viewport; no browser errors.')

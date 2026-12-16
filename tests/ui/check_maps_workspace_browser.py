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
installed_search = []
import_scans = []
search_packages = json.loads((repo/'config/map-places.json').read_text())['packages']

def handle(route):
    url = urlparse(route.request.url)
    path = url.path
    if path == '/api/workspace/status':
        return route.fulfill(json={'schema_version':1,'scope':'status','request_id':'a'*32,
            'observed_utc':'2026-12-15T00:00:00Z','connection':'connected','catalog':'available',
            'coverage':'complete','read_only':False,'capacity':{'total_bytes':1000000000,'free_bytes':900000000},'issues':[]})
    if path == '/api/categories':
        return route.fulfill(json={'categories':[{'name':'Maps','count':len(items),'visible':True}]})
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
    if path == '/api/maps/search/regions':
        return route.fulfill(json={'indexes': [{**entry, 'state': 'verified' if entry['region'] in installed_search else 'missing', 'base_edition':entry['edition']} for entry in search_packages]})
    if path == '/api/maps/search/regions/pt-lisbon-addresses/install':
        assert route.request.headers.get('x-csrf-token') == 'synthetic'
        body = route.request.post_data_json
        assert body['consent'] is True
        combined = next(entry for entry in search_packages if entry['region']=='pt-lisbon-addresses')
        assert body['sha256'] == combined['sha256']
        installed_search.append('pt-lisbon-addresses')
        return route.fulfill(json={'status':'installed'})
    if path.startswith('/api/maps/regions/'):
        return route.fulfill(status=404,json={'detail':'Not Found'})
    if path == '/api/maps/regions':
        return route.fulfill(json={'packages': []})
    if path == '/api/maps/files/local':
        return route.fulfill(json={'files':[{'path':'maps/imports/Lisbon.pmtiles','name':'Lisbon','bytes':100,'format':'PMTiles'}]})
    if path == '/api/maps/imports/scan':
        assert route.request.headers.get('x-csrf-token') == 'synthetic'
        import_scans.append(route.request.method)
        return route.fulfill(json={'imports': [], 'scanned_count': 0, 'bytes_scanned': 0, 'truncated': False})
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
    page.goto('http://map-catalog.test/')
    nav = page.get_by_role('navigation', name='Main navigation')
    nav.get_by_role('button', name='Library', exact=True).click()
    try:
        page.get_by_role('group', name='Library categories').get_by_role('button', name='Maps', exact=True).click(timeout=5000)
    except Exception:
        print('Fixture page:', page.locator('body').inner_text())
        print('Fixture browser errors:', errors)
        raise
    expect(page.get_by_role('heading', name='Maps', exact=True)).to_be_visible()
    attribution = page.get_by_label('Map attribution')
    expect(attribution).to_be_visible()
    expect(attribution.get_by_role('link', name='OpenStreetMap contributors')).to_be_visible()
    expect(attribution.get_by_role('link', name='ODbL 1.0')).to_have_attribute('href', 'https://opendatacommons.org/licenses/odbl/1-0/')
    credit = attribution.get_by_text('© ESA WorldCover project 2020 / Contains modified Copernicus Sentinel data (2020) processed by ESA WorldCover consortium.')
    expect(credit).to_be_visible()
    expect(attribution.get_by_role('link', name='CC BY 4.0')).to_have_attribute('href', 'https://creativecommons.org/licenses/by/4.0/')
    attribution.locator('summary').click()
    expect(attribution.get_by_role('link', name='WorldCover 2020 v100')).to_have_attribute('href', 'https://doi.org/10.5281/zenodo.5571936')
    expect(attribution.get_by_text('Daylight Map Distribution')).to_be_visible()
    attribution.locator('summary').click()
    assert page.locator('.map-sources').get_attribute('open') is None
    expect(page.locator('.catalog-filters')).to_have_count(0)
    page.locator('.map-city-summary').filter(has_text='Lisbon').click()
    review = page.get_by_role('button', name='Review import', exact=True)
    review.click()
    expect(page.locator('#map-manager-title')).to_have_text('Import from SSD')
    expect(page.locator('#map-manager-title')).to_be_focused()
    assert not import_scans
    page.get_by_role('button', name='Scan map imports', exact=True).click()
    expect(page.get_by_text('No map import packages found.', exact=True)).to_be_visible()
    assert len(import_scans) == 1
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Mobile overflow'
    expect(attribution).to_be_visible()
    expect(credit).to_be_visible()
    page.get_by_role('button', name='Close map data panel').click()
    expect(review).to_be_focused()
    review.click()
    page.keyboard.press('Escape')
    expect(review).to_be_focused()
    page.set_viewport_size({'width':1440,'height':1000})
    page.get_by_role('button', name='Files on SSD', exact=True).click()
    expect(page.locator('.library-card')).to_have_count(5)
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
    page.get_by_role('dialog', name='Reveal in Finder', exact=True).get_by_role('button', name='Reveal in Finder', exact=True).click()
    expect(page.get_by_text('Revealed in Finder.', exact=True)).to_be_visible()
    assert located == [8], located
    picker.get_by_role('button', name=re.compile('Low resolution')).click()
    page.get_by_role('button', name='Locate', exact=True).click()
    page.get_by_role('dialog', name='Reveal in Finder', exact=True).get_by_role('button', name='Reveal in Finder', exact=True).click()
    expect(page.get_by_text('Revealed in Finder.', exact=True)).to_be_visible()
    assert located == [8,7], located
    page.get_by_role('button', name='Close item details').click()
    expect(card).to_be_focused()
    page.get_by_role('button', name='Table view', exact=True).click()
    expect(page.locator('tbody tr')).to_have_count(5)
    page.get_by_role('button', name='Card view', exact=True).click()
    page.get_by_role('button', name='Back to Maps', exact=True).click()
    page.locator('.map-global-search summary').click()
    manage = page.get_by_role('button', name='Manage worldwide search data', exact=True)
    manage.click()
    expect(page.get_by_role('heading', name='Place search', exact=True)).to_be_visible()
    expect(page.get_by_role('heading', name='Lisbon places and addresses', exact=True)).to_be_visible()
    expect(page.get_by_role('heading', name='Lisbon named points', exact=True)).not_to_be_visible()
    expect(page.get_by_role('button', name='Review and install', exact=True)).to_have_count(1)
    page.get_by_role('button', name='Review and install', exact=True).click()
    page.get_by_role('dialog', name='Install', exact=True).get_by_role('button', name='Install', exact=True).click()
    expect(page.get_by_role('button', name='Remove index', exact=True).first).to_be_visible()
    assert installed_search == ['pt-lisbon-addresses']
    page.locator('.map-legacy-search > summary').click()
    expect(page.get_by_role('heading', name='Lisbon named points', exact=True)).to_be_visible()

    page.get_by_role('button', name='Close map data panel').click()
    expect(manage).to_be_focused()
    assert not errors, errors
    browser.close()
print('PASS: Maps destination, contextual import panel, explicit scan, focus/Escape, mobile width, regional files, source identities, both layouts and search management.')

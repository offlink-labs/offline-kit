"""Exercise the production UI against in-memory routes. No outbound requests."""
import base64
import hashlib
import mimetypes
import os
from pathlib import Path
import sys
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'tests'))
from test_map13 import fixture
from map13_tile import archive
from offline_kit.map_source_catalog import artifacts_for_location
from offline_kit.maps.preview import annotate

build = Path(os.environ['OFFLINE_KIT_UI_BUILD_DIR']).resolve()
catalog = fixture()
tile = archive()
catalog['artifacts'][0].update(bytes=len(tile), sha256=hashlib.sha256(tile).hexdigest())
reads = []
catalog['artifacts'][5].update(overlap_ids=['test-place'], format='gpkg', installer_profile=None, enabled=False)
rows = artifacts_for_location('test-place', catalog=catalog)
free_bytes = 10**9
options = annotate(rows, free_bytes)
item = options[0]
local, packages, posts, errors = [], [], [], []


def handle(route):
    url = urlparse(route.request.url)
    if url.hostname != 'map13.test':
        errors.append('Unexpected request outside local fixture')
        return route.abort()
    path = url.path
    if path.endswith('.pmtiles'):
        reads.append(path)
        start, end = route.request.headers['range'].removeprefix('bytes=').split('-')
        start, end = int(start), min(int(end), len(tile)-1)
        return route.fulfill(status=206, body=tile[start:end+1],
                             headers={'Content-Range': f'bytes {start}-{end}/{len(tile)}'})
    if path.startswith('/api/maps/assets/sprites/'):
        if path.endswith('.json'):
            return route.fulfill(json={})
        pixel = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
        return route.fulfill(body=base64.b64decode(pixel), content_type='image/png')
    if not path.startswith('/api/'):
        file = (build/(path.lstrip('/') or 'index.html')).resolve()
        assert file.is_relative_to(build)
        return route.fulfill(body=file.read_bytes(), content_type=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')
    if route.request.method == 'POST':
        posts.append((path, route.request.post_data_json))
        if path == '/api/maps/downloads':
            local.append(dict(item, state='downloaded', installable=True, path='knowledge/maps/test.pmtiles'))
            return route.fulfill(json=dict(job_id='first', artifact_id=item['id'], state='downloaded',
                                           bytes_done=item['bytes'], bytes_total=item['bytes']))
        if path == '/api/maps/downloads/test-map/2026-11-25/install':
            packages.append(dict(item, bounds=[0,0,1,1], min_zoom=0, max_zoom=0, installed=True, installed_edition=item['edition'], verification_state='verified'))
            return route.fulfill(json=dict(job_id='second', package_id=item['id'], state='installed',
                                           bytes_done=item['bytes'], bytes_total=item['bytes']))
        return route.fulfill(status=400, json={})
    routes = {
        '/api/session': {'csrf_token':'fixture'},
        '/api/health': {'status':'ready','free_bytes':free_bytes},
        '/api/packs': {'packs':[]},
        '/api/library/packs': {'packs':[], 'documents':[], 'index_current':True, 'index_state':'completed','total':0},
        '/api/music/playback': {'revision':0, 'history_revision':0, 'state':None},
        '/api/music/favorites': {'items':[]}, '/api/music/history': {'history_revision':0,'items':[]},
        '/api/maps/status': {'ready':True, 'max_zoom':8},
        '/api/maps/search/status': {'ready':False}, '/api/maps/search/regions': {'indexes':[]},
        '/api/maps/geopackages': {'geopackages':[]}, '/api/maps/files/local': {'files':[]},
        '/api/maps/downloads/jobs': {'jobs':[]}, '/api/maps/regions/jobs': {'jobs':[]},
        '/api/maps/sources/locations': {'locations':catalog['locations'][:1]},
        '/api/maps/sources/locations/test-place/artifacts': {'artifacts':annotate(rows, free_bytes)},
        '/api/maps/sources/artifacts/test-map': annotate([item], free_bytes)[0],
        '/api/maps/downloads/local': {'downloads':local}, '/api/maps/regions': {'packages':packages},
    }
    return route.fulfill(json=routes[path]) if path in routes else route.fulfill(status=503,json={'detail':'Outside fixture scope'})


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={'width':1440,'height':1000})
    page.set_default_timeout(4000)
    page.on('pageerror', lambda err:errors.append(str(err)))
    page.route('**/*',handle)

    def button(name):
        return page.get_by_role('button',name=name,exact=True)

    def open_options():
        page.goto('http://map13.test/')
        page.get_by_role('navigation',name='Main navigation').get_by_role('button',name='Download',exact=True).click()
        button('Browse regional maps').click()
        page.locator('#map-source-query').fill('Testville')
        button('Search maps').click()
        button('View map options').click()
        expect(page.get_by_text('Requires the larger regional download',exact=False)).to_have_count(2)

    def card(row):
        return page.locator('article.map-data-card').filter(
            has=page.get_by_role('heading', name=row['name'], level=5)
        ).filter(has_not=page.locator('article.map-data-card'))

    open_options()
    primary = card(item)
    expect(primary.get_by_text('Recommended', exact=True)).to_be_visible()
    for label in ('Installed map', 'Total kept', 'Free space needed', 'Available on SSD'):
        expect(primary.get_by_text(label, exact=True)).to_be_visible()
    for row in options:
        if row['format'] in ('osm.pbf', 'gpkg'):
            assert row['compatibility_reason']
            expect(card(row).get_by_text(row['compatibility_reason'], exact=True)).to_be_visible()
        if not row['enabled']:
            expect(card(row).get_by_role('button')).to_have_count(0)

    # A different pack's receipt should warn, never silently install.
    local.append(dict(item, id='another-pack', state='downloaded', installable=True))
    open_options()
    expect(primary.get_by_text('Same file already saved', exact=False)).to_be_visible()
    expect(primary.get_by_role('button', name='Download map')).to_be_enabled()
    local.clear()
    free_bytes = None
    open_options()
    expect(primary.get_by_text('Storage estimate unavailable', exact=False)).to_be_visible()
    expect(primary.get_by_role('button', name='Download map')).to_be_disabled()
    free_bytes = item['storage']['download_required'] - 1
    open_options()
    expect(primary.get_by_text('Insufficient space', exact=False)).to_be_visible()
    expect(primary.get_by_role('button', name='Download map')).to_be_disabled()
    assert not posts
    free_bytes = 10**9
    button('Refresh map options').click()
    primary.get_by_role('button', name='Download map').click()
    expect(page.get_by_role('dialog')).to_contain_text('Total kept after installation')
    page.get_by_role('dialog').get_by_role('button',name='Download map',exact=True).click()
    expect(button('Install map')).to_be_visible()
    assert len(posts)==1 and posts[0][1]==dict(artifact_id=item['id'],consent=True,edition=item['edition'],sha256=item['sha256'])
    # Space could run out while the original is downloading. Recheck before
    # showing an install confirmation even if the original preview fit.
    free_bytes = item['storage']['install_required'] - 1
    button('Install map').click()
    expect(page.get_by_role('alert').filter(has_text='Insufficient space')).to_be_visible()
    expect(page.get_by_role('dialog')).to_have_count(0)
    assert len(posts) == 1
    open_options()
    expect(primary.get_by_text('Insufficient space', exact=False)).to_be_visible()
    expect(button('Install saved map')).to_be_disabled()
    assert len(posts) == 1
    free_bytes = item['storage']['install_required']
    open_options()
    button('Install saved map').click()
    expect(page.get_by_role('dialog')).to_contain_text('Free space needed including reserve')
    page.get_by_role('dialog').get_by_role('button',name='Install map',exact=True).click()
    expect(button('View map')).to_be_visible()
    open_options()
    expect(button('View map')).to_be_visible()
    # Follow the View handoff into Maps and check its compact search reads
    # the same installed edition after reload, without another transfer.
    button('View map').click()
    viewer = page.get_by_role('region', name='Offline maps')
    expect(viewer).to_be_visible()
    expect(viewer.locator('.map-overview-status')).to_contain_text('Test PMTiles detail ready offline', timeout=10000)
    assert '/api/maps/regions/test-map/region.pmtiles' in reads
    viewer.get_by_label('Search a city, region, or place').fill('Testville')
    viewer.get_by_role('button', name='Search', exact=True).click()
    button('View map options').click()
    expect(primary.get_by_role('button', name='View map', exact=True)).to_be_enabled()
    assert len(posts) == 2
    free_bytes = 10**9
    packages.clear()
    local[0]['state']='missing'
    open_options()
    expect(primary.get_by_role('button', name='Download map')).to_have_count(0)
    local[0]['state']='downloaded'
    local[0]['sha256']='0'*64
    open_options()
    expect(button('Install saved map')).to_have_count(0)
    expect(page.get_by_text('Saved file differs',exact=False)).to_be_visible()
    expect(button('Download map')).to_have_count(2)
    local[0]['edition']='older'
    open_options()
    expect(button('Download map')).to_have_count(3)
    assert len(posts)==2 and posts[-1][1]==dict(consent=True,sha256=item['sha256'])
    assert not errors, errors
    browser.close()
print('PASS: compatibility, storage limits, duplicate warning, consent, restart, Maps handoff, stale hash and no external requests')

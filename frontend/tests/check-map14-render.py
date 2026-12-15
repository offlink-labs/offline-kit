"""Offline MapLibre render evidence. No servers, downloads or catalog mutations."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import io
import math
import stat
import json
import mimetypes
import os
from pathlib import Path
import re
import struct
import sys
from urllib.parse import unquote, urlparse

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from map13_tile import archive
from test_map13 import fixture
from offline_kit.maps.preview import annotate

ORIGIN = 'http://map14.test'
REGION = '/api/maps/regions/test-map/region.pmtiles'
VERSION = 'map14-render-v1'
PIXEL = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')


def build_digest(build):
    digest = hashlib.sha256()
    for file in sorted(build.rglob('*')):
        if file.is_file():
            digest.update(file.relative_to(build).as_posix().encode() + b'\0')
            digest.update(hashlib.sha256(file.read_bytes()).digest())
    return digest.hexdigest()


def serve_range(route, stream, size):
    match = re.fullmatch(r'bytes=(\d+)-(\d+)', route.request.headers.get('range', ''))
    if not match:
        return route.fulfill(status=416)
    start, end = map(int, match.groups())
    end = min(end, size - 1)
    if start > end or end - start >= 16 * 1024**2:
        return route.fulfill(status=416)
    stream.seek(start)
    return route.fulfill(status=206, body=stream.read(end - start + 1),
                         headers={'Content-Range': f'bytes {start}-{end}/{size}'})


def run(browser, build, commands, stream, synthetic, scenario, focus=None):
    stream.seek(0)
    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    size = stream.seek(0, 2)
    stream.seek(0)
    header = stream.read(127)
    if len(header) != 127 or header[:8] != b'PMTiles\x03' or header[99] != 1:
        raise ValueError('Expected vector PMTiles v3')
    bounds = [x / 1e7 for x in struct.unpack_from('<4i', header, 102)]
    # Use a small viewport inside the synthetic world polygon.
    viewport = [0, 0, 1, 1] if synthetic else bounds
    if focus:
        x, y = focus
        if not (bounds[0] <= x <= bounds[2] and bounds[1] <= y <= bounds[3]):
            raise ValueError('Probe outside archive bounds')
        viewport = [max(bounds[0], x-.045), max(bounds[1], y-.035),
                    min(bounds[2], x+.045), min(bounds[3], y+.035)]
    data = fixture()
    item = dict(data['artifacts'][0], bytes=size, max_bytes=size, sha256=digest)
    installed = dict(item, installed=True, installed_edition=item['edition'], bounds=viewport,
                     renderer_profile='protomaps', min_zoom=header[100], max_zoom=header[101],
                     verification_state='verified')
    routes = {
        '/api/session': {'csrf_token':'fixture'},
        '/api/health': {'status':'ready','free_bytes':10**10},
        '/api/packs': {'packs':[]},
        '/api/library/packs': {'packs':[], 'documents':[], 'index_current':True, 'index_state':'completed','total':0},
        '/api/music/playback': {'revision':0, 'history_revision':0, 'state':None},
        '/api/music/favorites': {'items':[]}, '/api/music/history': {'history_revision':0,'items':[]},
        '/api/maps/status': {'ready':True, 'max_zoom':8},
        '/api/maps/search/status': {'ready':False}, '/api/maps/search/regions': {'indexes':[]},
        '/api/maps/geopackages': {'geopackages':[]}, '/api/maps/files/local': {'files':[]},
        '/api/maps/downloads/jobs': {'jobs':[]}, '/api/maps/regions/jobs': {'jobs':[]},
        '/api/maps/sources/locations': {'locations':data['locations'][:1]},
        '/api/maps/sources/locations/test-place/artifacts': {'artifacts':annotate([item], 10**10)},
        '/api/maps/downloads/local': {'downloads':[]}, '/api/maps/regions': {'packages':[installed]},
    }
    external, errors, reads = [], [], []
    overview = archive()
    assets = json.loads((ROOT/'config/map-viewer.json').read_text())['assets']
    injected = False

    def handle(route):
        nonlocal injected
        url = urlparse(route.request.url)
        if (url.scheme, url.netloc) != ('http', 'map14.test'):
            external.append(url.hostname)
            return route.abort()
        path = unquote(url.path)
        if route.request.method != 'GET':
            errors.append('Unexpected mutation')
            return route.abort()
        if path == REGION:
            reads.append(path)
            return serve_range(route, stream, size)
        if path == '/api/maps/assets/world.pmtiles':
            return serve_range(route, io.BytesIO(overview), len(overview))
        if path.startswith('/api/maps/assets/'):
            name = path.removeprefix('/api/maps/assets/')
            if commands.assets and name in assets:
                file = (commands.assets / name).resolve()
                expected = assets[name]
                if (file.is_relative_to(commands.assets) and file.is_file()
                        and file.stat().st_size == expected['bytes']):
                    payload = file.read_bytes()
                    if hashlib.sha256(payload).hexdigest() == expected['sha256']:
                        return route.fulfill(body=payload, content_type=mimetypes.guess_type(name)[0] or 'application/octet-stream')
            elif synthetic and name.startswith('sprites/'):
                return route.fulfill(json={}) if name.endswith('.json') else route.fulfill(body=PIXEL, content_type='image/png')
            errors.append('Missing or changed local map asset')
            return route.abort()
        if path.startswith('/api/'):
            return route.fulfill(json=routes[path]) if path in routes else route.fulfill(status=503, json={})
        file = (build/(path.lstrip('/') or 'index.html')).resolve()
        if not file.is_relative_to(build) or not file.is_file():
            return route.fulfill(status=404)
        body = file.read_bytes()
        if scenario == 'blank' and file.match('Maps-*.js'):
            # Hide only the synthetic earth polygon for regional sources.
            # Match exactly once or reject this fault injection as inconclusive.
            pattern = rb'filter:\[`==`,`\$type`,`Polygon`\],source:(\w+),"source-layer":`earth`'
            body, count = re.subn(pattern, rb'filter:[`==`,`$type`,\1===`protomaps`?`Polygon`:`LineString`],source:\1,"source-layer":`earth`', body)
            injected = count == 1
        return route.fulfill(body=body, content_type=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')

    context = browser.new_context(service_workers='block', viewport={'width':1440, 'height':1000})
    context.route('**/*', handle)
    context.route_web_socket('**/*', lambda ws: (external.append('socket'), ws.close()))
    if scenario == 'external':
        # Simulate a sprite resolver falling back to a CDN. The context aborts
        # the request before it can leave Chromium, including on the first run.
        context.add_init_script("""const load = window.fetch.bind(window);
          window.fetch = (input, init) => {
            const url = typeof input === 'string' ? input : input.url;
            return url?.includes('/api/maps/assets/sprites/')
              ? load('https://sprite.invalid/unavailable.json') : load(input, init);
          };""")
    page = context.new_page()
    page.set_default_timeout(10000)
    page.on('pageerror', lambda error: errors.append('Page error'))
    try:
        page.goto(ORIGIN)
        page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Download', exact=True).click()
        page.get_by_role('button', name='Browse regional maps').click()
        page.locator('#map-source-query').fill('Testville')
        for label in ('Search maps', 'View map options', 'View map'):
            page.get_by_role('button', name=label, exact=True).click()
        viewer = page.get_by_role('region', name='Offline maps')
        status = viewer.locator('.map-overview-status')
        if scenario == 'external':
            expect(status).to_contain_text('Map could not load completely')
        else:
            expect(viewer.locator('.map-canvas')).to_have_attribute('data-map-idle', 'true')
            if scenario == 'pass':
                expect(status).to_contain_text('Test PMTiles detail ready offline')
            if not reads or (scenario == 'blank' and not injected):
                raise RuntimeError('Regional source or blank-layer injection was not exercised')
        rendered = bool(reads and status.get_attribute('data-map-ready') == 'true'
                        and 'Test PMTiles detail ready offline' in status.inner_text())
        if errors or (rendered != (scenario == 'pass')) or bool(external) != (scenario == 'external'):
            raise RuntimeError(f'Unexpected {scenario} outcome: {rendered=}, {len(external)=}, {errors=}')
        zoom = viewer.locator('.map-canvas').get_attribute('data-map-zoom')
        return dict(zoom=float(zoom) if zoom else None, scenario=scenario, synthetic=synthetic, renderer='protomaps',
                    run_date=datetime.now(timezone.utc).date().isoformat(), sha256=digest,
                    test_version=VERSION, browser_version=browser.version, rendered=rendered,
                    regional_reads=len(reads), external_requests=len(external),
                    ui_build_sha256=commands.ui_digest, viewport_bounds=viewport,
                    scope='Regional features with synthetic overview. No geographic or release approval.')
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--archive', type=Path, help='Direct local Protomaps PMTiles v3 for a single viewport smoke check')
    parser.add_argument('--assets', type=Path, help='Directory containing pinned sprites and fonts for a local archive')
    parser.add_argument('--city', type=float, nargs=2, metavar=('LON', 'LAT'))
    args = parser.parse_args()
    if bool(args.archive) != bool(args.assets):
        parser.error('Supply both --archive and --assets, or neither for the synthetic suite')
    if args.archive:
        info = args.archive.lstat()
        if not stat.S_ISREG(info.st_mode) or not 127 <= info.st_size <= 2**31:
            parser.error('Use a regular local PMTiles file within the transfer limit')
        if not args.city or not all(map(math.isfinite, args.city)):
            parser.error('Supply a known populated location with --city LON LAT')
    if args.assets:
        args.assets = args.assets.resolve(strict=True)
    build = Path(os.environ.get('OFFLINE_KIT_UI_BUILD_DIR', ROOT/'frontend/dist')).resolve(strict=True)
    args.ui_digest = build_digest(build)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        with (args.archive.open('rb') if args.archive else io.BytesIO(archive())) as stream:
            for scenario in (['pass'] if args.archive else ['pass', 'blank', 'external']):
                result = run(browser, build, args, stream, args.archive is None, scenario)
                if args.archive:
                    west, south, east, north = result['viewport_bounds']
                    # Narrow only the fixture's advertised bounds for each fresh fitBounds.
                    # Recreate the browser context so a previous frame cannot satisfy a probe.
                    for label, point in [('city', args.city), ('edge', [west, (south+north)/2])]:
                        probe = run(browser, build, args, stream, False, scenario, point)
                        if probe['sha256'] != result['sha256']:
                            raise RuntimeError('Archive changed between viewport checks')
                        result[label] = {key: probe[key] for key in (
                            'viewport_bounds','regional_reads','zoom','rendered','external_requests')}
                target = args.output_dir / (scenario+'.json')
                with target.open('x', encoding='utf-8') as output:
                    json.dump(result, output, sort_keys=True, indent=2)
                    output.write('\n')
                print(scenario, result['rendered'], result['external_requests'])
        browser.close()


if __name__ == '__main__':
    main()

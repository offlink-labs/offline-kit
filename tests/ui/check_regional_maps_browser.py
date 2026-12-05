"""Read-only browser rendering check against local maps and a staged UI.
All HTTP is intercepted into TestClient; non-GET actions and external requests are blocked.
"""
from pathlib import Path
import os
import re
import sys
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect
from fastapi.testclient import TestClient

repo=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(repo/'src'))
from offline_kit.web import create_app
build=Path(os.environ['OFFLINE_KIT_UI_BUILD_DIR'])
client=TestClient(create_app(repo,build,login_password='fixture-only'),base_url='http://127.0.0.1',
                  headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='})
errors=[]
external=[]
feature_reads=[]

def handle(route):
    url=urlparse(route.request.url)
    if url.hostname!='127.0.0.1':
        external.append(route.request.url)
        return route.abort()
    if route.request.method!='GET':
        return route.fulfill(json={'status':'fixture action suppressed'})
    response=client.get(url.path+('?' + url.query if url.query else ''),headers={k:v for k,v in route.request.headers.items() if k.lower() in ['range','if-range','if-none-match']})
    if url.path.endswith('/features'):
        assert response.status_code==200,response.text
        assert response.json()['features']
        feature_reads.append(url.path)
    headers={k:v for k,v in response.headers.items() if k.lower() not in ['content-length','content-encoding','transfer-encoding']}
    route.fulfill(status=response.status_code,body=response.content,headers=headers)

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={'width':1440,'height':1050})
    page.route('**/*',handle)
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto('http://127.0.0.1/')
    page.get_by_role('navigation',name='Main navigation').get_by_role('button',name='Library',exact=True).click()
    page.get_by_role('group',name='Library categories').get_by_role('button',name='Maps',exact=True).click()
    expect(page.locator('[data-map-ready="true"]')).to_be_visible(timeout=30000)
    page.get_by_role('button',name='See more',exact=True).click()
    page.get_by_role('button',name='Card view',exact=True).click()
    for name,region in [('Georgia, USA','us-georgia'),('Valencia, Spain','es-valencia'),('London, UK','uk-london'),('Lisbon, Portugal','pt-lisbon'),('New York City, USA','us-new-york-city')]:
        page.locator('.library-card').filter(has_text=name).click()
        page.get_by_role('button',name='View map',exact=True).click()
        expect(page.locator('.maps-heading h2')).to_have_text(name)
        expect(page.locator('[data-map-ready="true"]')).to_be_visible(timeout=30000)
        expect(page.locator('.maps-panel').get_by_text(re.compile('Showing partial detail|local features shown'))).to_be_visible(timeout=30000)
        assert any('/'+region+'/' in value for value in feature_reads)
        expect(page.locator('.map-canvas')).to_have_attribute('data-regional-ready','true',timeout=30000)
        page.locator('.map-canvas').screenshot(path=f'/tmp/regional-{region}.png')
    page.get_by_role('button',name='Zoom in',exact=True).click()
    expect(page.locator('.maps-panel').get_by_text(re.compile('Showing partial detail|local features shown'))).to_be_visible(timeout=30000)
    page.get_by_role('button',name='Back to world overview',exact=True).click()
    expect(page.locator('.maps-heading h2')).to_have_text('Worldwide overview')
    expect(page.get_by_text('Worldwide overview ready offline.',exact=True)).to_be_visible(timeout=30000)
    assert not errors,errors
    assert not external,external
    browser.close()
client.close()
print('PASS: rendered all five real regional GeoPackages, zoomed, returned to world; no browser errors or external requests.')

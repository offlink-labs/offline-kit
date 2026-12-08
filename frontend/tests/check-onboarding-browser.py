"""Synthetic response/rendering regression for MAC-01.4; no SSD data is opened.

Set OFFLINE_KIT_UI_BUILD_DIR to an isolated production UI build. This fixture is
not evidence that the bundled sample installer or actual search engine works.
"""
import json
import mimetypes
import os
from pathlib import Path
import re
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect

build = Path(os.environ['OFFLINE_KIT_UI_BUILD_DIR']).resolve()
state = {'completed': [], 'skipped': False, 'finished': False, 'preview_fails': True,
         'too_large': False, 'enabled': True, 'auxiliary': [], 'installed': True, 'searches': 0, 'events': [], 'proofs': set()}
errors = []
items = [dict(id=number, name=name, path='knowledge/docs/offline-kit-sample/' + filename,
    kind='knowledge', entry_type='file', categories=['Docs'], readiness='Ready offline',
    ready_action='Preview the indexed text.', source_id='offline-kit-sample',
    source_url='bundled://offline-kit-sample/1/' + filename, source_version='1',
    license='AGPL-3.0-only', source_verified_at=None, last_verified=None, size=120,
    parse_status='indexed', preview_available=True, locate_available=True, handoffs=[])
    for number, name, filename in [(1,'Welcome to Offline Kit','welcome.md'),
                                   (2,'A weekend packing list','packing-list.md')]]


def status():
    return dict(enabled=state['enabled'], kit_id='synthetic-kit', version=1,
        sample=dict(status='ready' if state['installed'] else 'missing',
                    readiness=dict(files_verified=state['installed'], reading_available=state['installed'], search_checked=state['installed']),
                    welcome_item_id=1 if state['installed'] else None,
                    packing_item_id=2 if state['installed'] else None, query='blue travel pouch'),
        completed=state['completed'], skipped=state['skipped'], finished=state['finished'], ai='Not configured — optional')


def handle(route):
    url = urlparse(route.request.url)
    path = url.path
    if path in ('/api/content/search','/api/music/favorites','/api/runtime','/api/music/playback'):
        state['auxiliary'].append(path)
        return route.fulfill(status=503,json={'detail':'This capability is unavailable in the packaged first-use runtime.'})
    if path == '/api/onboarding':
        if state['too_large']:
            return route.fulfill(status=409,json={'detail':{'code':'catalog_too_large','message':'This catalog exceeds the first-use runtime limit.'}})
        return route.fulfill(json=status())
    if path == '/api/onboarding/install':
        assert route.request.headers.get('x-csrf-token')=='synthetic'
        state['installed'] = True
        return route.fulfill(json=status())
    if path == '/api/onboarding/events':
        assert route.request.headers.get('x-csrf-token')=='synthetic'
        body = route.request.post_data_json
        action = body['action']
        if action in ('read', 'search', 'source'):
            assert body['proof'] in state['proofs'], 'Progress acknowledged without a successful response proof'
            if action not in state['completed']:
                assert action == ['read','search','source'][len(state['completed'])]
                state['completed'].append(action)
        elif action == 'skip':
            state['skipped'] = True
        elif action == 'replay':
            state.update(completed=[], skipped=False, finished=False)
        elif action == 'finish':
            assert state['completed'] == ['read','search','source']
            state['finished'] = True
        else:
            raise AssertionError('Unknown walkthrough action')
        state['events'].append(action)
        return route.fulfill(json=status())
    if path == '/api/catalog':
        query = parse_qs(url.query).get('q',[''])[0]
        data = dict(items=items if not query else [items[1]], registered_items=[],
                    next_offset=None, sources=[], warnings=[])
        if query == 'blue travel pouch':
            state['searches'] += 1
            state['proofs'].add('search-proof')
            data['onboarding_evidence'] = {'search':'search-proof'}
        return route.fulfill(json=data)
    match = re.fullmatch(r'/api/items/(\d+)(/preview|/recent)?',path)
    if match:
        item = next(item for item in items if item['id']==int(match[1]))
        if match[2] == '/preview':
            if state['preview_fails']:
                return route.fulfill(status=503,json={'detail':'Synthetic preview failure'})
            step = 'read' if item['id']==1 else 'source'
            proof = step + '-proof';state['proofs'].add(proof)
            return route.fulfill(json={'text':'Welcome to Offline Kit' if step=='read' else 'Pack a blue travel pouch for your weekend.',
                'truncated':False, 'onboarding_evidence':{step:proof}})
        return route.fulfill(json=item if not match[2] else {'ok':True})
    if path == '/api/health':
        return route.fulfill(json={'status':'ready'})
    if path == '/api/session':
        return route.fulfill(json={'csrf_token':'synthetic'})
    if path == '/api/categories':
        return route.fulfill(json={'categories':[{'name':'Docs','count':2,'visible':True}]})
    if path == '/api/home':
        return route.fulfill(json={'recent':[],'ready':[]})
    if path == '/api/library/packs':
        return route.fulfill(json={'packs':[],'documents':[],'index_current':True,'index_state':'completed','total':0,'next_offset':None})
    if path == '/api/music/playback':
        return route.fulfill(json={'revision':0,'history_revision':0,'state':None})
    if path.startswith('/api/'):
        return route.fulfill(status=503,json={'detail':'Not part of this fixture'})
    asset = build / (path.lstrip('/') or 'index.html')
    assert asset.resolve().is_relative_to(build)
    return route.fulfill(body=asset.read_bytes(),content_type=mimetypes.guess_type(str(asset))[0] or 'application/octet-stream')


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={'width':1440,'height':1100})
    page.route('**/*',handle)
    page.on('pageerror', lambda error:errors.append(str(error)))
    page.goto('http://onboarding-fixture.test/')
    expect(page.get_by_role('heading',name='Try your sample library')).to_be_visible()
    page.get_by_role('button',name='Read Welcome',exact=True).click()
    expect(page.get_by_text('The drive or catalog is unavailable. Reconnect the SSD or refresh the catalog, then retry.',exact=True)).to_be_visible()
    assert state['completed']==[], 'Failed preview advanced walkthrough'
    state['preview_fails']=False
    page.get_by_role('button',name='Preview',exact=True).click()
    expect(page.get_by_role('region',name='Text preview')).to_contain_text('Welcome to Offline Kit')
    expect(page.get_by_role('button',name='Search for “blue travel pouch”',exact=True)).to_be_visible()
    assert state['completed']==['read']
    page.get_by_role('button',name='Search for “blue travel pouch”',exact=True).click()
    expect(page.get_by_role('button',name='Check the result’s source',exact=True)).to_be_visible()
    assert state['searches']>0 and state['completed']==['read','search']
    assert not state['auxiliary'], state['auxiliary']
    expect(page.get_by_text('Pack metadata search is unavailable.',exact=True)).to_have_count(0)
    expect(page.get_by_text('This capability is unavailable in the packaged first-use runtime.',exact=True)).to_have_count(0)
    page.get_by_role('button',name='Check the result’s source',exact=True).click()
    expect(page.get_by_role('region',name='Text preview')).to_contain_text('blue travel pouch')
    expect(page.locator('.ui-provenance')).to_contain_text('AGPL-3.0-only')
    expect(page.locator('.ui-provenance')).to_contain_text('bundled://offline-kit-sample/1/packing-list.md')
    expect(page.get_by_role('button',name='Start exploring',exact=True)).to_be_visible()
    assert state['completed']==['read','search','source']
    page.get_by_role('button',name='Back to walkthrough',exact=True).click()
    page.get_by_role('button',name='Start exploring',exact=True).click()
    expect(page.get_by_role('button',name='Replay walkthrough',exact=True)).to_be_visible()
    page.reload()
    expect(page.get_by_role('button',name='Replay walkthrough',exact=True)).to_be_visible()
    page.get_by_role('button',name='Replay walkthrough',exact=True).click()
    expect(page.get_by_role('button',name='Read Welcome',exact=True)).to_be_visible()
    assert state['completed']==[] and not state['finished']
    page.get_by_role('button',name='Skip for now',exact=True).click()
    expect(page.get_by_role('button',name='Start walkthrough',exact=True)).to_be_visible()
    page.reload()
    expect(page.get_by_role('button',name='Start walkthrough',exact=True)).to_be_visible()
    assert state['skipped'] and state['completed']==[]
    state['installed']=False
    page.get_by_role('button',name='Start walkthrough',exact=True).click()
    expect(page.get_by_role('button',name='Add sample library',exact=True)).to_be_visible()
    page.get_by_role('button',name='Add sample library',exact=True).click()
    expect(page.get_by_role('button',name='Read Welcome',exact=True)).to_be_visible()
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Guide overflows narrow viewport'
    # Legacy CLI keeps its existing auxiliary search behavior and errors.
    state['enabled']=False
    page.set_viewport_size({'width':1440,'height':1100})
    page.reload()
    page.get_by_role('navigation',name='Main navigation').get_by_role('button',name='Search',exact=True).click()
    page.get_by_role('textbox',name='Search your local catalog',exact=True).fill('blue travel pouch')
    page.get_by_role('textbox',name='Search your local catalog',exact=True).press('Enter')
    expect(page.get_by_text('Pack metadata search is unavailable.',exact=True)).to_be_visible()
    assert '/api/music/favorites' in state['auxiliary']
    state['too_large']=True
    page.reload()
    expect(page.get_by_text('This catalog exceeds the first-use runtime limit.',exact=True)).to_be_visible()
    assert not errors,errors
    browser.close()
print('PASS: rendered preview/search/source evidence, failed-preview preservation, completion/reload, skip/replay, sample install, narrow layout and packaged/CLI auxiliary capability boundaries.')

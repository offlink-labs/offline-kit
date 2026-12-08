"""Production UI acceptance on all_tabs_fixture.py; no external traffic or real jobs."""
from pathlib import Path
import json
import os
from playwright.sync_api import sync_playwright, expect

BASE='http://127.0.0.1:8020'
out=Path(os.environ.get('OFFLINE_KIT_UI_EVIDENCE_DIR', Path(__file__).resolve().parents[2]/'docs/ui/evidence/m6-design-completion'))
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(http_credentials={'username':'kit','password':'fixture-only'}, viewport={'width':1536,'height':1024})
    urls=[]; errors=[]; checks=[]
    page.on('request',lambda r:urls.append(r.url))
    page.on('pageerror',lambda e:errors.append(str(e)))
    def api(path):
        return page.request.get(BASE+path).json()
    def navigate(name):
        menu=page.get_by_role('button',name='Menu',exact=True)
        if menu.is_visible() and menu.get_attribute('aria-expanded')=='false':menu.click()
        page.get_by_role('navigation',name='Main navigation').get_by_role('button',name=name,exact=True).click()
        page.wait_for_load_state('networkidle')
    def capture(name):
        page.wait_for_load_state('networkidle');page.evaluate('document.fonts.ready')
        page.evaluate('window.scrollTo(0,0)')
        page.screenshot(path=str(out/(name+'.png')),full_page=True)
    page.goto(BASE,wait_until='networkidle')
    storage=api('/api/health')
    expected_storage=f"{round(storage['used_bytes']/1e9)} GB used · {round(storage['free_bytes']/1e9)} GB available"
    expect(page.locator('.sidebar-status')).to_contain_text(expected_storage)
    expect(page.locator('.sidebar-connectivity span')).to_have_text(['Drive connected','Catalog available'])
    meter=page.get_by_role('meter',name='Drive storage used')
    expect(meter).to_have_attribute('aria-valuenow',str(round(100*storage['used_bytes']/storage['total_bytes'])))
    checks.append('Sidebar used and available capacity and usage meter match /api/health')
    for name in ['Home','Chat','Search','Library','Download','Settings']:
        navigate(name)
        expect(page.locator('#view-title')).to_be_visible()
        if name=='Search':
            page.get_by_label('Search your local catalog').fill('field')
            page.locator('.catalog-search').get_by_role('button',name='Search',exact=True).click()
            expect(page.locator('.search-result')).to_have_count(3)
        if name=='Library':
            page.locator('.library-card').filter(has_text='Field guide — reference notes').click()
        capture(name.lower()+'-desktop')
        for width in [1536,1280,1024,780,640,390,320]:
            page.set_viewport_size({'width':width,'height':1024})
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),(name,width)
        page.set_viewport_size({'width':390,'height':844});capture(name.lower()+'-narrow')
        page.emulate_media(reduced_motion='reduce',forced_colors='active')
        assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),name
        capture(name.lower()+'-high-contrast')
        page.emulate_media(reduced_motion='no-preference',forced_colors='none')
        page.set_viewport_size({'width':1280,'height':1024})
        page.evaluate("document.documentElement.style.zoom='2'")
        assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),(name,'2x zoom')
        page.evaluate("document.documentElement.style.zoom='1'")
        page.set_viewport_size({'width':1536,'height':1024})
    checks.append('All six production views: desktop, 320–1536px reflow, forced colors, reduced motion, 2x CSS zoom proxy')
    navigate('Settings')
    page.get_by_label('Display name (optional)').fill('Fixture reader')
    page.get_by_role('button',name='Save name',exact=True).click()
    expect(page.get_by_text('Display name saved.',exact=True)).to_be_visible()
    navigate('Home');expect(page.locator('.page-header')).to_contain_text('Welcome, Fixture reader.')
    navigate('Settings')
    page.get_by_label('Memory retention (days)').fill('120')
    page.get_by_role('button',name='Change memory',exact=True).click()
    page.get_by_role('dialog', name='Change retention', exact=True).get_by_role('button', name='Cancel', exact=True).click()
    assert api('/api/settings')['retention_days']==90
    page.get_by_role('button',name='Change memory',exact=True).click()
    page.get_by_role('dialog', name='Change retention', exact=True).get_by_role('button', name='Change retention', exact=True).click()
    expect(page.get_by_text('Memory retention updated.',exact=True)).to_be_visible()
    assert api('/api/settings')['retention_days']==120
    page.get_by_label('Selected model',exact=True).select_option('fixture:2b')
    page.get_by_role('dialog', name='Change model', exact=True).get_by_role('button', name='Change model', exact=True).click()
    expect(page.get_by_text('Default local model saved.',exact=True)).to_be_visible()
    assert api('/api/runtime')['model']=='fixture:2b'
    page.get_by_role('button',name='Configure Visual Studio Code',exact=True).click()
    page.get_by_role('button',name='Save app path',exact=True).click()
    page.get_by_role('dialog', name='Save app path', exact=True).get_by_role('button', name='Save app path', exact=True).click()
    expect(page.get_by_text('Visual Studio Code path saved.',exact=True)).to_be_visible()
    checks.append('Display name persists to Home; retention increase confirms/cancels; installed model and app path persist')
    navigate('Chat')
    expect(page.get_by_label('Local model',exact=True)).to_have_value('fixture:2b')
    page.get_by_role('button',name='Plan a weekend with local references',exact=True).click()
    expect(page.get_by_role('log',name='Messages')).to_contain_text('Start with the field guide')
    page.get_by_text('1 local source',exact=True).click()
    expect(page.locator('.chat-citations')).to_contain_text('knowledge/field-guide.txt')
    page.get_by_role('button',name='Delete Plan a weekend with local references',exact=True).click()
    expect(page.get_by_role('dialog', name='Delete conversation', exact=True)).to_contain_text('Plan a weekend')
    expect(page.get_by_role('dialog', name='Delete conversation', exact=True)).to_contain_text('source materials remain')
    page.get_by_role('dialog', name='Delete conversation', exact=True).get_by_role('button', name='Cancel', exact=True).click()
    assert len(api('/api/conversations')['items'])==1
    page.get_by_role('button',name='New chat',exact=True).click()
    page.get_by_label('Ask a local question').fill('Synthetic saved question')
    page.get_by_role('button',name='Send',exact=True).click()
    expect(page.get_by_role('log',name='Messages')).to_contain_text('Synthetic fixture answer')
    assert len(api('/api/conversations')['items'])==2
    capture('chat-conversation')
    page.get_by_role('button',name='Delete Synthetic saved question',exact=True).click()
    page.get_by_role('dialog', name='Delete conversation', exact=True).get_by_role('button', name='Delete conversation', exact=True).click()
    expect(page.get_by_text('Conversation deleted. Referenced SSD source materials remain.',exact=True)).to_be_visible()
    assert len(api('/api/conversations')['items'])==1
    page.get_by_role('button',name='Memory settings',exact=True).click()
    page.get_by_role('switch',name='Auto-save conversations',exact=True).click()
    expect(page.get_by_role('switch',name='Auto-save conversations',exact=True)).not_to_be_checked()
    navigate('Chat')
    expect(page.locator('.chat-memory')).to_contain_text('Session only')
    page.get_by_label('Ask a local question').fill('Session only fixture question')
    page.get_by_role('button',name='Send',exact=True).click()
    expect(page.get_by_role('log',name='Messages')).to_contain_text('Synthetic fixture answer')
    assert len(api('/api/conversations')['items'])==1
    navigate('Home');navigate('Chat')
    expect(page.get_by_role('heading',name='What would you like to explore?')).to_be_visible()
    page.route('**/api/chat',lambda route:route.fulfill(status=503,json={'detail':'Fixture model unavailable'}))
    page.get_by_label('Ask a local question').fill('Retry question')
    page.get_by_role('button',name='Send',exact=True).click()
    expect(page.locator('.chat-notice')).to_contain_text('Fixture model unavailable')
    expect(page.get_by_label('Ask a local question')).to_have_value('Retry question')
    page.unroute('**/api/chat')
    checks.append('Saved chat, readable citations, named delete cancellation/deletion, session-only clears on leave, failed answer retains prompt')
    navigate('Settings')
    before=api('/api/conversations')['items']
    page.get_by_role('button',name='Reset local settings',exact=True).click()
    page.get_by_role('dialog', name='Reset local settings', exact=True).get_by_role('button', name='Reset local settings', exact=True).click()
    expect(page.get_by_text('Local settings reset. Saved conversations remain.',exact=True)).to_be_visible()
    assert api('/api/settings')['retention_days']==90
    assert api('/api/runtime')['model']=='fixture:1b'
    assert api('/api/conversations')['items']==before
    page.get_by_role('button',name='Delete memory',exact=True).click()
    page.get_by_role('dialog',name='Delete memory').get_by_role('button',name='Cancel',exact=True).click()
    assert api('/api/conversations')['items']==before
    page.get_by_role('button',name='Delete memory',exact=True).click()
    page.get_by_role('dialog',name='Delete memory').get_by_role('button',name='Delete memory',exact=True).click()
    expect(page.get_by_text('Saved memory deleted. Preferences and SSD source files remain.',exact=True)).to_be_visible()
    assert not api('/api/conversations')['items']
    assert api('/api/items/1')['preview_available']
    checks.append('Reset preserves saved history; Delete memory cancellation/deletion preserves catalog source')
    navigate('Download')
    assert not [u for u in urls if '/api/jobs/download' in u]
    page.get_by_role('button',name='Preview plan for Manual',exact=True).click()
    expect(page.get_by_role('button',name='Start download',exact=True)).to_be_disabled()
    page.get_by_role('button',name='Preview plan for Reference',exact=True).click()
    page.get_by_role('button',name='Start download',exact=True).click()
    page.get_by_role('dialog', name='Download pack', exact=True).get_by_role('button', name='Cancel', exact=True).click()
    assert not [u for u in urls if '/api/jobs/download' in u]
    page.get_by_role('button',name='Start download',exact=True).click()
    page.get_by_role('dialog', name='Download pack', exact=True).get_by_role('button', name='Download pack', exact=True).click()
    expect(page.get_by_role('button',name='Cancel download',exact=True)).to_be_visible()
    page.get_by_role('button',name='Cancel download',exact=True).click()
    expect(page.locator('.download-job')).to_contain_text('Cancelled',timeout=10000)
    page.get_by_role('button',name='Review and retry download',exact=True).click()
    page.get_by_role('dialog', name='Download pack', exact=True).get_by_role('button', name='Download pack', exact=True).click()
    navigate('Home');navigate('Download')
    expect(page.locator('.download-job')).to_contain_text('Completed',timeout=12000)
    expect(page.locator('.download-completed')).to_contain_text('field-reference.txt')
    page.get_by_role('button',name='Preview plan for Maps',exact=True).click()
    page.get_by_role('button',name='Start download',exact=True).click()
    page.get_by_role('dialog', name='Download pack', exact=True).get_by_role('button', name='Download pack', exact=True).click()
    expect(page.locator('.download-job')).to_contain_text('Failed',timeout=12000)
    expect(page.get_by_role('button',name='Review and retry download',exact=True)).to_be_visible()
    capture('download-failed-job')
    page.evaluate("window.dispatchEvent(new Event('offline'))")
    # navigator.onLine is emulated without dropping the loopback fixture connection.
    page.evaluate("Object.defineProperty(navigator,'onLine',{configurable:true,get:()=>false});window.dispatchEvent(new Event('offline'))")
    expect(page.get_by_role('button',name='Start download',exact=True)).to_be_disabled()
    page.evaluate("Object.defineProperty(navigator,'onLine',{configurable:true,get:()=>true});window.dispatchEvent(new Event('online'))")
    checks.append('Download plan causes no transfer; setup/offline blockers; cancelled confirmation, cancel job, retry, cross-tab progress, completion and failure')
    runtime=api('/api/runtime');runtime.update({'models':[],'model_available':False,'service_available':False})
    page.route('**/api/runtime',lambda route:route.fulfill(json=runtime))
    navigate('Chat');expect(page.get_by_text('Local service unavailable',exact=True)).to_be_visible()
    expect(page.get_by_role('button',name='Send',exact=True)).to_be_disabled()
    capture('chat-unavailable');page.unroute('**/api/runtime')
    page.get_by_role('button',name='Refresh local status',exact=True).click()
    expect(page.get_by_text('Ready offline',exact=True)).to_be_visible()
    page.route('**/api/settings',lambda route:route.fulfill(status=503,json={'detail':'Fixture drive unavailable'}))
    navigate('Settings');expect(page.get_by_role('button',name='Retry settings',exact=True)).to_be_visible()
    page.unroute('**/api/settings');page.get_by_role('button',name='Retry settings',exact=True).click()
    expect(page.get_by_label('Display name (optional)')).to_be_visible()
    page.route('**/api/packs',lambda route:route.fulfill(status=503,json={'detail':'Fixture drive unavailable'}))
    navigate('Download');expect(page.get_by_role('button',name='Retry download information',exact=True)).to_be_visible()
    page.unroute('**/api/packs');page.get_by_role('button',name='Retry download information',exact=True).click()
    expect(page.get_by_role('button',name='Preview plan for Reference',exact=True)).to_be_visible()
    checks.append('Missing local model disables send and recovers; Settings/Download local read errors recover through retry')
    assert not errors,errors
    assert not [u for u in urls if not u.startswith(BASE+'/')],urls
    storage=page.evaluate('async()=>({local:Object.keys(localStorage),session:Object.keys(sessionStorage),indexedDB:await indexedDB.databases(),caches:await caches.keys()})')
    assert not any(storage.values()),storage
    for path in ['/api/runtime','/api/settings','/api/conversations']:
        assert page.request.get(BASE+path).headers.get('cache-control')=='no-store'
    checks.extend(['Loopback-only browser requests','No JS errors','Empty browser storage','Runtime/settings/history responses use no-store'])
    report={'browser':browser.version,'viewport':{'width':1536,'height':1024},'checks':checks,'storage':storage,
        'limitations':['Synthetic data and injected local model/jobs; no live transfer or app launch.','Native VoiceOver, actual browser zoom and disconnected target-M1 checks remain manual.','Visual review remains subject to user acceptance.']}
    (out/'browser-checks.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2));browser.close()

"""Receipt Library and restart recovery through synthetic APIs only."""
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect

build = Path(os.environ['OFFLINE_KIT_UI_BUILD_DIR']).resolve()
state = {'indexes':0, 'lifecycle':'pending'}
errors = []

def handle(route):
    url = urlparse(route.request.url); path = url.path
    if path == '/api/library/packs':
        query = parse_qs(url.query); selected = query.get('pack',[''])[0]
        docs = []
        for name in ['Guide','Checklist']:
            if selected == 'quick' and name != 'Guide': continue
            if query.get('q') and query['q'][0].casefold() not in name.casefold(): continue
            docs.append(dict(id=name, status='searchable' if state['lifecycle']=='completed' else 'index_pending', packs=['reference'],
                document=dict(title=name,edition='2026-01',source_page='https://example.invalid/source',
                    credits=[dict(name='Fixture Publisher',role='publisher')],notice='Original receipt notice',
                    rights=dict(license='Fixture license',attribution='Frozen credit',copyright=None,modifications=None)),
                representations=[dict(file_id=None,member='guide.txt',format='txt',status='indexed',preview='Receipt-backed text',receipt_id='a'*64)] if state['lifecycle']=='completed' else []))
        return route.fulfill(json=dict(packs=[dict(id='reference',title='Reference',edition='2026-01',document_count=2,complete=True),dict(id='quick',title='Quick',edition='2026-01',document_count=1,complete=True)],documents=docs,index_current=state['lifecycle']=='completed',index_state=state['lifecycle'],total=len(docs),next_offset=None))
    if path == '/api/jobs/index':
        state['indexes'] += 1
        state['lifecycle'] = 'failed' if state['indexes']==1 else 'completed'
        return route.fulfill(json=dict(id=f"index-{state['indexes']}",kind='index',state=state['lifecycle'],progress=100,done=1,total=1))
    if path == '/api/session': return route.fulfill(json={'csrf_token':'fixture'})
    if path == '/api/catalog': return route.fulfill(json=dict(items=[],registered_items=[],next_offset=None,sources=[],warnings=[]))
    if path == '/api/categories': return route.fulfill(json={'categories':[]})
    if path == '/api/health': return route.fulfill(json={'status':'ready','free_bytes':10000})
    if path == '/api/packs': return route.fulfill(json={'packs':[]})
    if path == '/api/music/playback': return route.fulfill(json={'revision':0,'history_revision':0,'state':None})
    if path == '/api/music/favorites': return route.fulfill(json={'items':[]})
    if path == '/api/music/history': return route.fulfill(json={'history_revision':0,'items':[]})
    if path.startswith('/api/'):
        assert not path.startswith('/api/jobs/download'), 'Index recovery must not transfer'
        return route.fulfill(status=404,json={'detail':'Outside fixture'})
    file = build/(path.lstrip('/') or 'index.html')
    assert file.resolve().is_relative_to(build)
    return route.fulfill(body=file.read_bytes(),content_type=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={'width':1440,'height':1000})
    page.route('**/*',handle);page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto('http://installed-fixture.test/')
    nav=page.get_by_role('navigation',name='Main navigation')
    nav.get_by_role('button',name='Download',exact=True).click()
    page.get_by_role('button',name='Retry Library indexing',exact=True).click()
    expect(page.get_by_text('Library indexing needs a retry. Downloaded files are retained.',exact=True)).to_be_visible()
    page.reload()
    nav.get_by_role('button',name='Library',exact=True).click()
    page.get_by_role('button',name='Retry Library indexing',exact=True).click()
    expect(page.get_by_role('button',name='Retry Library indexing',exact=True)).to_have_count(0)
    panel=page.get_by_role('region',name='Installed packs')
    panel.locator('summary').first.click()
    expect(panel.get_by_role('heading',name='Guide',exact=True)).to_have_count(1)
    expect(panel.get_by_role('heading',name='Checklist',exact=True)).to_have_count(1)
    panel.get_by_label('Pack',exact=True).select_option('quick')
    expect(panel.get_by_role('heading',name='Checklist',exact=True)).to_have_count(0)
    expect(panel.get_by_text('Frozen credit',exact=True)).to_be_visible()
    expect(panel.get_by_text('Original receipt notice',exact=True)).to_be_visible()
    panel.get_by_text('Read extracted text',exact=True).click()
    expect(panel.get_by_text('Receipt-backed text',exact=True)).to_be_visible()
    panel.get_by_label('Search installed documents').fill('absent')
    expect(panel.get_by_role('heading',name='Guide',exact=True)).to_have_count(0)
    assert state['indexes']==2 and not errors,(state,errors)
    browser.close()
print('PASS: reload recovery, failed index retry without transfer, pack filtering, deduplicated documents, credits, extracted member preview and search.')

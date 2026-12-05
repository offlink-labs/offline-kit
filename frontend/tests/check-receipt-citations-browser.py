"""Phase 4 discovery and structured citations; synthetic APIs, no model or downloads."""
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright,expect
build=Path(os.environ['OFFLINE_KIT_UI_BUILD_DIR']).resolve()
errors=[]
ref=dict(kind='installed_passage',label='Guide; version 2026-01; archive:checklist.txt; receipt fixture',document_id='guide',document_edition='2026-01',title='Guide',receipt_id='a'*64,catalog_release='fixture',packs=[dict(id='reference',edition='2026-01')],asset_id='archive',asset_version='1',sha256='b'*64,path='knowledge/packs/fixture/content.zip',member='checklist.txt',locator='archive:checklist.txt',source_url='https://example.invalid/guide',published_at=None,source_verified_at=None,publisher_sha256_verified=False,excerpt_sha256='c'*64,credits=[dict(name='Fixture Publisher',role='publisher')],rights=dict(license='Fixture license',attribution='Frozen attribution'),notice='Retain this notice')
def handle(route):
 path=urlparse(route.request.url).path
 if path=='/api/content/search':return route.fulfill(json={'items':[dict(kind='catalog_metadata',installed=False,indexed_text=False,document=dict(id='available',edition='1',title='Available guide',summary='Curated summary only',credits=[dict(name='Fixture Publisher',role='publisher')],rights=dict(license='Fixture license')),packs=[dict(id='reference',title='Reference',edition='1')])]})
 if path=='/api/catalog':return route.fulfill(json=dict(items=[],registered_items=[],next_offset=None,sources=[],warnings=[]))
 if path=='/api/categories':return route.fulfill(json={'categories':[]})
 if path=='/api/session':return route.fulfill(json={'csrf_token':'fixture'})
 if path=='/api/settings':return route.fulfill(json={'auto_save':False,'retention_days':90})
 if path=='/api/conversations':return route.fulfill(json={'items':[]})
 if path=='/api/runtime':return route.fulfill(json={'model':'fixture','model_available':True,'models':['fixture'],'service_available':True,'apps':[]})
 if path=='/api/chat':return route.fulfill(json={'answer':'Synthetic supported answer.','citations':[ref,'Legacy citation remains readable'],'saved':False,'conversation_id':None})
 if path=='/api/health':return route.fulfill(json={'status':'ready'})
 if path=='/api/music/playback':return route.fulfill(json={'revision':0,'history_revision':0,'state':None})
 if path=='/api/music/favorites':return route.fulfill(json={'items':[]})
 if path=='/api/music/history':return route.fulfill(json={'history_revision':0,'items':[]})
 if path.startswith('/api/'):
  assert not path.startswith('/api/jobs/download')
  return route.fulfill(status=404,json={'detail':'Outside fixture'})
 file=build/(path.lstrip('/') or 'index.html');assert file.resolve().is_relative_to(build)
 return route.fulfill(body=file.read_bytes(),content_type=mimetypes.guess_type(str(file))[0] or 'application/octet-stream')
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True);page=browser.new_page(viewport={'width':1440,'height':1000})
 page.set_default_timeout(7000)
 page.route('**/*',handle);page.on('pageerror',lambda error:(errors.append(str(error)),print('Browser error:',str(error))))
 page.goto('http://receipt-citations.test/')
 nav=page.get_by_role('navigation',name='Main navigation')
 nav.get_by_role('button',name='Search',exact=True).click()
 page.locator('#catalog-query').fill('guide');page.locator('.catalog-search').get_by_role('button',name='Search',exact=True).click()
 page.get_by_text('Pack metadata matches · 1',exact=True).click()
 expect(page.get_by_text('Edition 1 · Not installed',exact=True)).to_be_visible()
 expect(page.get_by_text('Metadata helps you find content. Summaries are not evidence for AI answers.',exact=True)).to_be_visible()
 nav.get_by_role('button',name='Chat',exact=True).click()
 page.get_by_label('Ask a local question').fill('guide')
 page.get_by_role('button',name='Send',exact=False).click()
 expect(page.get_by_text('Synthetic supported answer.',exact=True)).to_be_visible()
 page.locator('.chat-citations summary').first.click()
 expect(page.get_by_text('Frozen attribution',exact=True)).to_be_visible()
 expect(page.get_by_text('Legacy citation remains readable',exact=True)).to_be_visible()
 page.get_by_text('Receipt provenance',exact=True).click()
 expect(page.get_by_text('Location: archive:checklist.txt',exact=True)).to_be_visible()
 expect(page.get_by_role('link',name='Installation receipt')).to_have_attribute('href','/api/content/receipts/'+'a'*64)
 assert not errors,errors
 browser.close()
print('PASS: metadata labelled as non-evidence; structured receipt credits, locator and receipt link; legacy string citations preserved.')

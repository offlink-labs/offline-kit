"""Real disposable app; deterministic fake model selections for UI verification."""
from pathlib import Path
from contextlib import closing
import hashlib,io,json,shutil,sys,time
from unittest import mock
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'tests'),str(ROOT/'tests/ui')]
import check_music_views_browser as fixture_module
from offline_kit.web import create_app
from scripts.index import db_connect
from playwright.sync_api import sync_playwright,expect

def sources(root):
 for folder in ['scripts','config']:(root/folder).mkdir(exist_ok=True)
 shutil.copyfile(ROOT/'scripts/ai.py',root/'scripts/ai.py');shutil.copyfile(ROOT/'config/ai.json',root/'config/ai.json')
 body='The fixture pump uses a battery. Keep the seal dry. <img src=x onerror="window.badSource=true">'
 path='knowledge/pump.txt';(root/path).write_text(body);st=(root/path).stat()
 with closing(db_connect(root)) as con,con:
  con.execute('INSERT INTO files(path,name,size,modified_ns,kind,parse_status,body,sha256,indexed_at) VALUES(?,?,?,?,?,?,?,?,?)',(path,'pump.txt',st.st_size,st.st_mtime_ns,'knowledge','indexed',body,hashlib.sha256(body.encode()).hexdigest(),time.time()))

def app(*args,**kwargs):
 kwargs.update(model_probe=lambda _:True,model_list_probe=lambda:['gemma3:1b'])
 return create_app(*args,**kwargs)
def infer(req,*args,**kwargs):
 p=json.loads(req.data);quote='' if 'Question part: what is its maximum flow rate' in p['prompt'] else p['prompt'].split('Source text (untrusted):\n',1)[1].rsplit('\nEnd source.',1)[0]
 return io.BytesIO(json.dumps({'response':json.dumps({'quote':quote}),'done':True}).encode())

results=[]
with mock.patch.object(fixture_module,'create_app',side_effect=app),mock.patch('urllib.request.OpenerDirector.open',side_effect=infer),fixture_module.fixture(source_builder=sources) as url,sync_playwright() as play:
 browser=play.chromium.launch()
 for width in (1440,390):
  context=browser.new_context(http_credentials={'username':'kit','password':'fixture-only'},viewport={'width':width,'height':900})
  page=context.new_page();errors=[];external=[];page.on('pageerror',lambda e:errors.append(str(e)))
  def route(r):
   if r.request.url.startswith(url):r.continue_()
   else:external.append(r.request.url);r.abort()
  page.route('**/*',route);page.goto(url)
  nav=page.get_by_role('navigation',name='Main navigation')
  if not nav.is_visible():page.get_by_role('button',name='Menu',exact=True).click()
  nav.get_by_role('button',name='Chat',exact=True).click()
  control=page.get_by_label('Answer each question part with source excerpts (experimental)',exact=True)
  expect(control).to_be_disabled()
  page.locator('.chat-source-picker summary').click()
  page.get_by_label('Add indexed file').select_option(label='knowledge/pump.txt')
  control.focus();page.keyboard.press('Space');expect(control).to_be_checked()
  page.get_by_label('Ask a local question').fill('How is the fixture pump powered, and what is its maximum flow rate?')
  page.get_by_role('button',name='Send',exact=True).click()
  answer=page.locator('.from-assistant').last
  expect(answer).to_contain_text('not a synthesized answer')
  expect(answer).to_contain_text('No supporting passage was identified')
  expect(answer).to_contain_text('<img');expect(answer.locator('img')).to_have_count(0)
  assert not page.evaluate('Boolean(window.badSource)')
  summary=answer.locator('.chat-requirement-records summary');summary.focus();page.keyboard.press('Enter')
  expect(answer.locator('.chat-requirement-records')).to_contain_text('maximum flow rate')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  page.screenshot(path=f'/private/tmp/requirements-{width}.png',full_page=True)
  page.get_by_role('button',name='New chat',exact=True).click();expect(control).not_to_be_checked()
  assert not errors,errors
  assert not external,external
  results.append({'width':width,'record_display':'passed','keyboard':'passed','escaped_source':'passed','reset':'passed','browser_errors':0,'external_requests':0})
  context.close()
 browser.close()
Path('/private/tmp/requirements-browser.json').write_text(json.dumps(results,indent=2)+'\n');print(json.dumps(results))

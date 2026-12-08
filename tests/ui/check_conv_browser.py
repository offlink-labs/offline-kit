"""CONV browser fixture; serves an isolated screen-review build on loopback only."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright, expect

parser=argparse.ArgumentParser()
parser.add_argument('--dist',type=Path,required=True)
parser.add_argument('--screenshots',type=Path,required=True)
args=parser.parse_args();args.screenshots.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(args.dist)))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        for width in (1440,390):
            page=browser.new_page(viewport={'width':width,'height':900})
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/screen-review.html')
            page.evaluate('''() => {
              const original=window.fetch;
              window.convRequests=[]; window.changedSource=false;
              const json=(value,status=200)=>Promise.resolve(new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}}));
              window.fetch=(input,init)=>{
                const path=new URL(input,location.href).pathname;
                if(path==='/api/chat/sources')return json({items:[{id:1,name:'Alpha guide',path:'knowledge/alpha.txt'}],repositories:[]});
                if(path.startsWith('/api/chat/evidence/'))return window.changedSource?json({detail:'Source changed; ask again.'},409):json({status:'current'});
                if(path==='/api/chat'){
                  const body=JSON.parse(init.body);window.convRequests.push(body);
                  return json({answer:'Alpha stores data locally.',citations:[{kind:'local_file',path:'knowledge/alpha.txt',label:'Alpha guide',support:{file_id:1,sha256:'a'.repeat(64),excerpt:'Alpha stores data locally. <script>untrusted()</script>',excerpt_sha256:'b'.repeat(64),basis:'retrieved_context'}}],saved:false,conversation_id:null,context:{version:1,scope:body.scope,source_versions:{},anchor:'What is alpha?',recent_questions:[body.prompt]},outcome:'answered'});
                }
                return original(input,init);
              };
            }''')
            nav=page.get_by_role('navigation',name='Main navigation')
            if not nav.is_visible():page.get_by_role('button',name='Menu',exact=True).click()
            nav.get_by_role('button',name='Chat',exact=True).click()
            picker=page.locator('.chat-source-picker summary');picker.focus();page.keyboard.press('Enter')
            expect(page.locator('#chat-source-file option[value="1"]')).to_have_count(1)
            page.get_by_label('Add indexed file').select_option('1')
            expect(picker).to_contain_text('1 selected')
            page.get_by_label('Ask a local question').fill('What is alpha?')
            page.get_by_role('button',name='Send',exact=True).click()
            expect(page.locator('.from-assistant')).to_have_count(1)
            page.locator('.chat-citations summary').click()
            inspect=page.get_by_role('button',name='Inspect supporting excerpt');inspect.focus();page.keyboard.press('Enter')
            expect(page.locator('.chat-support blockquote')).to_contain_text('<script>untrusted()</script>')
            page.get_by_label('Ask a local question').fill('Why?')
            page.get_by_role('button',name='Send',exact=True).click()
            expect(page.locator('.from-assistant')).to_have_count(2)
            sent=page.evaluate('window.convRequests')
            assert sent[0]['scope']['file_ids']==[1]
            assert sent[1]['session_context']['anchor']=='What is alpha?'
            page.locator('.chat-citations summary').last.click()
            page.evaluate('window.changedSource=true')
            page.get_by_role('button',name='Inspect supporting excerpt').last.click()
            expect(page.locator('.chat-support').last).to_contain_text('Source changed; ask again.')
            expect(page.locator('.chat-support').last.locator('blockquote')).to_have_count(0)
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth')
            page.screenshot(path=str(args.screenshots/f'conv-{width}.png'),full_page=True)
            page.get_by_role('button',name='New chat',exact=True).click()
            expect(picker).to_contain_text('all eligible')
            expect(page.locator('.chat-message')).to_have_count(0)
            assert not errors,errors
            page.close();print(f'PASS CONV browser: {width}px, keyboard picker/excerpts, session follow-up, changed source, reset, no overflow')
        browser.close()
finally:
    server.shutdown();server.server_close();thread.join()

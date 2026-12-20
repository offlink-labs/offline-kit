"""Use a private, browser-sandboxed context with only the two listener origins allowed."""
import os,signal,subprocess,sys
from pathlib import Path
os.umask(0o077)
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parents[1]/'src')]
from offline_kit.offline_policy import OfflinePolicy, require_native_browser_enforcement, NativeEnforcementUnavailable
try:
    require_native_browser_enforcement()
except NativeEnforcementUnavailable as exc:
    raise SystemExit(str(exc)) from None
from playwright.sync_api import sync_playwright
policy=OfflinePolicy()
from lifecycle import spawn_guarded, ready, stop_group
smoke_check='--smoke-check' in sys.argv
check='--check' in sys.argv or smoke_check
def interrupt(*args):raise KeyboardInterrupt
for sig in (signal.SIGHUP,signal.SIGTERM):signal.signal(sig,interrupt)
proc=spawn_guarded(['/usr/bin/sandbox-exec','-p',policy.sandbox_profile(),sys.executable,'-IBu',here/'session.py',*sys.argv[1:]],cleanup_timeout=20,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
try:
    ports=ready(proc, timeout=150 if check else 45, on_line=lambda line: print(line,flush=True))
    url='http://127.0.0.1:'+str(ports[0])
    with sync_playwright() as p:
        browser=p.chromium.launch(headless='--headless' in sys.argv,chromium_sandbox=True,timeout=120000,
            args=['--proxy-server=http://127.0.0.1:9','--disable-quic','--force-webrtc-ip-handling-policy=disable_non_proxied_udp','--disable-background-networking','--disable-sync',
                  '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1','--disable-extensions'])
        ctx=browser.new_context(service_workers='block')
        def route(r):
            if policy.browser_request_allowed(r.request.method,r.request.url,ports):r.continue_()
            else:r.abort()
        ctx.route('**/*',route)
        ctx.route_web_socket('**/*',lambda ws:ws.close())
        ctx.add_init_script("""Object.defineProperty(navigator,'onLine',{get:()=>false});
          window.open=()=>null;
          addEventListener('click',e=>{const a=e.target.closest?.('a[href]');if(a&&a.protocol!=='blob:'&&a.origin!==location.origin){e.preventDefault();e.stopImmediatePropagation()}},true);
          addEventListener('DOMContentLoaded',()=>{document.title='Offline Only · '+document.title})""")
        page=ctx.new_page()
        page.set_default_timeout(30000)
        if page.goto(url+'/').status!=200:raise RuntimeError('Home page failed')
        page.locator('#main-navigation').wait_for(state='attached')
        print('Local UI ready',ports,'browser PIDs',[r['id'] for r in browser.new_browser_cdp_session().send('SystemInfo.getProcessInfo')['processInfo']],flush=True)
        if check:
            assert page.evaluate("async()=> (await (await fetch('/api/runtime')).json()).models.includes('gemma3:1b')")
            print('PASS installed model discovery',flush=True)
            for path in ['google/connect','repositories/clone','jobs/download','maps/downloads/demo','items/1/google/upload','items/1/open','discover/refresh']:
                assert page.evaluate("async p=>(await fetch('/api/'+p,{method:'POST'})).status",path)==403
            assert not page.evaluate('navigator.onLine')
            assert page.evaluate("async()=>{try{await fetch('https://example.invalid/check');return false}catch{return true}}")
            print('PASS blocked actions and external browser request',flush=True)
            if not smoke_check:
                page.locator('#main-navigation').get_by_text('Library',exact=True).first.click()
                page.locator('.category-buttons').get_by_text('Translate',exact=True).first.click()
                for pair,text,word in [('en-es','The house is blue.','azul'),('es-en','La casa es azul.','blue')]:
                    page.locator('.translate-columns select').select_option(pair)
                    page.locator('.translate-columns textarea').first.fill(text)
                    page.locator('.translate-columns button[type=submit]').click()
                    page.wait_for_function("w=>document.querySelector('.translate-columns textarea[readonly]')?.value.toLowerCase().includes(w)",arg=word,timeout=60000)
                    print('PASS translation',pair,flush=True)
            browser.close()
        else:
            print('Close this browser to end the local session.',flush=True)
            while browser.is_connected() and ctx.pages and proc.poll() is None:
                try:ctx.pages[0].wait_for_timeout(500)
                except Exception:
                    if ctx.pages:raise
            failed=proc.poll()
            browser.close()
            if failed is not None:raise RuntimeError('Offline backend exited during session')
finally:
    try:
        proc.stdin.close()
    finally:
        # Allow the backend its server and model shutdown budgets before KILL.
        stop_group(proc, timeout=25)

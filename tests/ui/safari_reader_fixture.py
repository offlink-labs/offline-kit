"""Safari validation using a test-only UI harness and disposable original books.

Serve this fixture and open http://127.0.0.1:8027/safari-start in Safari.
It needs no WebDriver, browser setting changes, downloads or real library access.
"""
from pathlib import Path
import json,os,sys,tempfile,shutil,hashlib
import uvicorn
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import RedirectResponse
repo=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(repo/'src'),str(repo/'tests')]
from reader_fixture import populate
from offline_kit.web import create_app
from offline_kit.browser_session import BrowserSessions,COOKIE_NAME
output=Path(os.environ.get('SAFARI_READER_EVIDENCE','/private/tmp/offlink-safari-reader-results.json'))
with tempfile.TemporaryDirectory(prefix='offlink-safari-reader-') as temporary:
    root=Path(temporary);populate(root)
    original_hashes={name:hashlib.sha256((root/('knowledge/read/'+name)).read_bytes()).hexdigest() for name in ['field.epub','notes.mobi']}
    static=root/'dist';shutil.copytree(repo/'frontend/dist',static)
    html=(static/'index.html').read_text().replace('</body>','<script src="/assets/safari-reader-check.js" defer></script></body>')
    (static/'index.html').write_text(html)
    shutil.copy2(Path(__file__).with_name('safari_reader_check.js'),static/'assets/safari-reader-check.js')
    calibre=root/'apps/calibre.app';calibre.mkdir(parents=True)
    preview=root/'apps/Preview.app';preview.mkdir()
    calls=[]
    def launch(app,file):calls.append('preview' if app.samefile(preview) else 'calibre')
    real=create_app(root,static,app_paths={'calibre':calibre,'preview':preview},launcher=launch,revealer=lambda *_:None,login_password='fixture-only',model_probe=lambda _:False)
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    @app.get('/safari-start')
    def start():
        # Fixture-only auto-login; this server has no real library or account data.
        sessions=BrowserSessions(root);response=RedirectResponse('/')
        response.set_cookie(COOKIE_NAME,sessions.issue(sessions.key()),httponly=True,samesite='strict')
        return response
    @app.post('/safari-result')
    async def result(request:Request):
        if request.headers.get('origin')!='http://127.0.0.1:8027':raise HTTPException(403)
        raw=await request.body()
        if len(raw)>20000:raise HTTPException(413)
        value=json.loads(raw);value['handoffs']=calls
        value['source_unchanged']=all(hashlib.sha256((root/('knowledge/read/'+name)).read_bytes()).hexdigest()==digest for name,digest in original_hashes.items())
        value['fixture']='Original synthetic books; external launches mocked'
        output.write_text(json.dumps(value,indent=2)+'\n')
        print('Safari result:', 'passed' if value.get('passed') else 'failed',flush=True)
        return {'saved':True}
    app.mount('/',real)
    print('Safari fixture ready: http://127.0.0.1:8027/safari-start',flush=True)
    uvicorn.run(app,host='127.0.0.1',port=8027,log_level='warning')

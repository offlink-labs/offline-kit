"""Disposable all-tab fixture. No real model, app launch, or transfer."""
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import time
import uvicorn

repo = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo/'src'))
from offline_kit.web import create_app
from offline_kit.ui_memory import UIMemory

with tempfile.TemporaryDirectory(prefix='m6-all-tabs-') as temporary:
    root = Path(temporary)
    (root/'index').mkdir()
    (root/'config').mkdir()
    (root/'installers').mkdir()
    (root/'installers/viewer.pkg').write_bytes(b'Synthetic installer; never execute')
    (root/'config/provisioning.json').write_text(json.dumps({'schema_version':1,'artifacts':[
        {'id':'viewer-installer','kind':'host_tool','version':'1.0 fixture','license':'CC0 fixture',
         'path':'installers/viewer.pkg','source_url':'https://example.invalid/viewer'}]}))
    (root/'config/ai.json').write_text(json.dumps({'rag':{'ollama_host':'127.0.0.1:11435','default_model':'fixture:1b'}}))
    editor=root/'fixture-apps/Visual Studio Code.app'; editor.mkdir(parents=True)
    records=[
        (1,'knowledge/field-guide.txt','Field guide — reference notes','knowledge','indexed','references','Field reference notes for planning trips and reading local maps.'),
        (2,'projects/personal/main.py','Personal project','projects','indexed','local','print("Synthetic local project")'),
        (3,'maps/field-atlas.gpkg','Regional field atlas','maps','unsupported','maps',''),
        (4,'knowledge/field-handbook.zim','Field handbook archive','knowledge','unsupported','references',''),
        (5,'knowledge/music/recording.flac','Local recordings','knowledge','unsupported','local',''),
        (6,'knowledge/movies/film.mp4','Travel film','knowledge','unsupported','local',''),
        (7,'knowledge/games/chess/readme.txt','Chess notes','knowledge','indexed','local','Synthetic game reference notes; no game launcher.'),
        (8,'repositories/reference/guide.py','Reference repository','repositories','indexed','local','Synthetic reference code'),
    ]
    with sqlite3.connect(root/'index/catalog.sqlite') as con:
        con.executescript('''CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,kind TEXT,
        source_url TEXT,source_version TEXT,license TEXT,parse_status TEXT,indexed_at REAL,
        source_id TEXT,duplicate_of INTEGER,source_verified_at REAL,last_verified REAL);
        CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);''')
        for i,path,name,kind,status,source,body in records:
            f=root/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(body or 'Synthetic metadata-only file')
            con.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (i,path,name,kind,'https://example.invalid/'+source if source!='local' else None,'Fixture edition','CC0 fixture',status,1794441600,source,None,None,1794441600))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(i,name,path,body))
    (root/'config/library-packs.json').write_text(json.dumps({
        'schema_version':2,
        'packs':[{'id':'reference','description':'Field reference notes for offline reading'},
                 {'id':'maps','description':'Regional map extract; requires a separate viewer'},
                 {'id':'manual','description':'No registered transfer; add a licensed source first'}],
        'sources':[{'id':name,'pack':pack,'connector':'direct_https',
            'source_url':'https://example.invalid/'+name+'.txt','destination':'knowledge/'+name+'.txt',
            'format':'txt','estimated_bytes':500,'max_bytes':1000,'refresh_days':30,
            'version':'2026 fixture','license':'CC0 fixture'}
            for name,pack in [('field-reference','reference'),('regional-map','maps')]]}))
    memory=UIMemory(root)
    memory.save_exchange('Plan a weekend with local references', 'Start with the field guide and check the regional atlas.',
        [{'path':'knowledge/field-guide.txt','title':'Field guide','source_url':'https://example.invalid/references'}], 'fixture:1b')
    for i,path,*_ in records[:3]: memory.record_recent(i,path)
    attempts={}
    def runner(kind,args,cancel,progress):
        pack=args.get('pack','index')
        attempts[pack]=attempts.get(pack,0)+1
        for i in range(15):
            if cancel.wait(.2): return False
            progress(i)
        if pack=='maps': return False
        if kind=='download':
            asset='field-reference'
            (root/'knowledge/field-reference.txt').write_text('Synthetic verified download')
            (root/'index/library-state.json').write_text(json.dumps({'assets':{asset:{
                'download_status':'VERIFIED','bytes':27,'retrieved_at':time.time(),'local_sha256':'a'*64}}}))
        return True
    launches=[];reveals=[]
    app=create_app(root,repo/'frontend/dist',login_password='fixture-only', app_paths={'vscode':editor,'kiwix':root/'fixture-apps/Kiwix.app'},
        launcher=lambda app,path:launches.append(str(path)),revealer=lambda path:reveals.append(str(path)),
        model_probe=lambda _:True,model_list_probe=lambda:['fixture:1b','fixture:2b'],job_runner=runner,answer_responder=lambda *_:('Synthetic fixture answer: check the field guide.',[{'path':'knowledge/field-guide.txt','title':'Field guide','source_url':'https://example.invalid/references'}]))
    print('Serving disposable all-tab fixture on http://127.0.0.1:8020',flush=True)
    uvicorn.run(app,host='127.0.0.1',port=8020,log_level='warning')

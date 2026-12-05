"""Disposable Search/Library fixture. Never opens Finder or launches real apps."""
from pathlib import Path
import json
import subprocess
import sqlite3
import sys
import tempfile
import uvicorn

repo = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo/'src'))
from offline_kit.web import create_app

with tempfile.TemporaryDirectory(prefix='m6-catalog-') as temporary:
    root = Path(temporary)
    (root/'index').mkdir()
    (root/'config').mkdir()
    (root/'installers').mkdir()
    (root/'installers/viewer.pkg').write_bytes(b'Synthetic installer; never execute')
    (root/'config/provisioning.json').write_text(json.dumps({'schema_version':1,'artifacts':[
        {'id':'viewer-installer','kind':'host_tool','version':'1.0 fixture','license':'CC0 fixture',
         'path':'installers/viewer.pkg','source_url':'https://example.invalid/viewer'}]}))
    (root/'config/ai.json').write_text(json.dumps({'rag':{'ollama_host':'127.0.0.1:11434','default_model':'fixture:1b'}}))
    editor=root/'fixture-apps/Visual Studio Code.app'; editor.mkdir(parents=True)
    vlc=root/'fixture-apps/VLC.app'; vlc.mkdir(parents=True)
    records=[
        (1,'knowledge/field-guide.txt','Field guide — reference notes','knowledge','indexed','references','Field reference notes for planning trips and reading local maps.'),
        (2,'projects/personal/main.py','Personal project','projects','indexed','local','print("Synthetic local project")'),
        (3,'maps/field-atlas.gpkg','Regional field atlas','maps','unsupported','maps',''),
        (4,'knowledge/field-handbook.zim','Field handbook archive','knowledge','unsupported','references',''),
        (5,'knowledge/music/recording.flac','Local recordings','knowledge','unsupported','local',''),
        (6,'knowledge/movies/film.mp4','Travel film','knowledge','unsupported','local',''),
        (7,'knowledge/games/chess/readme.txt','Chess notes','knowledge','indexed','local','Synthetic game reference notes; no game launcher.'),
        (8,'repositories/reference/guide.py','Reference repository','repositories','indexed','local','Synthetic reference code'),
        (9,'knowledge/movies/handoff-error.mp4','Unopenable video','knowledge','unsupported','local',''),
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
    launches=[];reveals=[]
    def launcher(app_path,path):
        if path.samefile(root/'knowledge/movies/handoff-error.mp4'):
            raise subprocess.CalledProcessError(1,['/usr/bin/open',str(path)])
        launches.append((app_path.name,str(path)))
    app=create_app(root,repo/'frontend/dist',login_password='fixture-only', app_paths={'vscode':editor,'kiwix':root/'fixture-apps/Kiwix.app','vlc':vlc},
        launcher=launcher,revealer=lambda path:reveals.append(str(path)),
        model_probe=lambda _:True,answer_responder=lambda *_:('Synthetic fixture answer',[]))
    print('Serving disposable catalog fixture on http://127.0.0.1:8019',flush=True)
    uvicorn.run(app,host='127.0.0.1',port=8019,log_level='warning')

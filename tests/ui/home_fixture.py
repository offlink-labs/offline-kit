"""Run a disposable Home fixture on loopback port 8018; Ctrl-C removes its state."""
from pathlib import Path
import sqlite3, sys, tempfile, json
import uvicorn
repo=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(repo/'src'))
from offline_kit.web import create_app
from offline_kit.ui_memory import UIMemory
with tempfile.TemporaryDirectory(prefix='m6-home-') as tmp:
    root=Path(tmp)
    (root/'index').mkdir()
    (root/'config').mkdir()
    (root/'config/ai.json').write_text(json.dumps({'rag':{'ollama_host':'127.0.0.1:11434','default_model':'fixture:1b'}}))
    records=[(1,'knowledge/field-reference.txt','Field reference','knowledge','indexed'),(2,'maps/regional-atlas.gpkg','Regional atlas','maps','unsupported'),(3,'projects/field-notes/main.py','Personal project','projects','indexed'),(4,'knowledge/travel-notes.md','Travel notes','knowledge','indexed'),(5,'knowledge/reading-list.md','Reading list','knowledge','indexed')]
    with sqlite3.connect(root/'index/catalog.sqlite') as con:
        con.executescript('CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,kind TEXT,source_url TEXT,source_version TEXT,license TEXT,parse_status TEXT,indexed_at REAL,source_id TEXT,duplicate_of INTEGER); CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);')
        for i,path,name,kind,status in records:
            f=root/path; f.parent.mkdir(parents=True,exist_ok=True); f.write_text('Synthetic local fixture for offline field reference.\n')
            con.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?,?,?)',(i,path,name,kind,'https://example.invalid/source','fixture','CC0',status,123,'fixture',None))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(i,name,path,'offline field reference'))
    memory=UIMemory(root)
    for i,path,*_ in records[:3]: memory.record_recent(i,path)
    app=create_app(root,repo/'frontend/dist',login_password='fixture-only', app_paths={},model_probe=lambda _:True,answer_responder=lambda *_:('Synthetic fixture answer',[]))
    print(f'Disposable fixture {root}',flush=True)
    uvicorn.run(app,host='127.0.0.1',port=8018,log_level='warning')

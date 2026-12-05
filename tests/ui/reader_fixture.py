"""Disposable reader app, with mocked external launches."""
from pathlib import Path
import os,sys,tempfile
import uvicorn
repo=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(repo/'src'),str(repo/'tests')]
from reader_fixture import populate
from offline_kit.web import create_app
with tempfile.TemporaryDirectory(prefix='offlink-reader-') as tmp:
    root=Path(tmp);populate(root)
    calibre=root/'apps/calibre.app';calibre.mkdir(parents=True)
    preview=root/'apps/Preview.app';preview.mkdir()
    app=create_app(root,Path(os.environ.get('READER_DIST','/private/tmp/offlink-reader-dist')),app_paths={'calibre':calibre,'preview':preview},launcher=lambda *_:None,revealer=lambda *_:None,login_password='fixture-only',model_probe=lambda _:False)
    uvicorn.run(app,host='127.0.0.1',port=8027,log_level='warning')

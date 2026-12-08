"""Disposable reader app, with mocked external launches."""
from pathlib import Path
import os,sys,tempfile
repo=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(repo/'src'),str(repo/'tests')]
from reader_fixture import populate
from offline_kit.web import create_app
from offline_kit.cli_server import run
with tempfile.TemporaryDirectory(prefix='offlink-reader-') as tmp:
    root=Path(tmp);populate(root)
    calibre=root/'apps/calibre.app';calibre.mkdir(parents=True)
    preview=root/'apps/Preview.app';preview.mkdir()
    def application(ports):
        return create_app(root,Path(os.environ.get('READER_DIST','/private/tmp/offlink-reader-dist')),app_paths={'calibre':calibre,'preview':preview},launcher=lambda *_:None,revealer=lambda *_:None,login_password='fixture-only',model_probe=lambda _:False,cli_reader_ports=ports)
    run(int(os.environ.get('READER_PORT', '8027')),app_factory=application,log_level='warning')

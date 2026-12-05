"""Disposable Repos browser fixture; no real content or applications used."""
import sys, tempfile
from pathlib import Path
import uvicorn
source=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(source/'src'))
from offline_kit.web import create_app
with tempfile.TemporaryDirectory(prefix='repos-ui-') as temp:
    base=Path(temp).resolve()
    root=base/'ssd';root.mkdir()
    for location in (root/'knowledge/repos/sample-code',base/'host/local-project'):
        (location/'.git').mkdir(parents=True)
        (location/'hello.java').write_text('class Hello { /* offline preview */ }')
        (location/'src').mkdir()
    Path('/tmp/repos-browser-host.txt').write_text(str(base/'host'))
    app=create_app(root,source/'frontend/dist',login_password='fixture-only',model_probe=lambda _:False)
    uvicorn.run(app,host='127.0.0.1',port=8037,log_level='error')

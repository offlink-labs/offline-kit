"""Local-only sessions for the two SSD workspaces. Start via the .command files."""
import argparse, errno, json, os, signal, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path

if not __debug__ or os.getuid()==0: raise SystemExit('Use a standard, unoptimized session.')
os.umask(0o077)
parser=argparse.ArgumentParser()
parser.add_argument('edition',choices=('offline-kit','Offline-Kit-Library'))
parser.add_argument('--check',action='store_true')
parser.add_argument('--headless',action='store_true')
parser.add_argument('--smoke-check',action='store_true')
parser.add_argument('--fixture-root',type=Path)
args=parser.parse_args()
drive=Path('/Volumes/OFFLINE-KIT')
edition=args.edition
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lifecycle import spawn_guarded, stop_group, monitor, stop_server, wait_server, ShutdownSignals
from model_endpoint import OwnedModelEndpoint, ModelNotReady
root=args.fixture_root if args.fixture_root else drive/edition
if not root.is_absolute() or root.resolve()!=root or not root.is_dir():
    raise SystemExit('Unexpected workspace path')
if args.fixture_root:
    allowed=(Path('/private/tmp'),Path(tempfile.gettempdir()).resolve())
    if not any(root.is_relative_to(base) and root!=base for base in allowed):
        raise SystemExit('Disposable fixtures must be inside a temporary directory')
elif not drive.is_mount():
    raise SystemExit('Mount the OFFLINE-KIT drive first.')
os.chdir(root)
sys.path[:0]=[str(root),str(root/'src')]
check=args.check or args.smoke_check
for name in list(os.environ):
    if name.lower().endswith('_proxy'): os.environ.pop(name)
os.environ.update(NO_PROXY='*',OLLAMA_NO_CLOUD='1',OLLAMA_NOPRUNE='1',PYTHONDONTWRITEBYTECODE='1')
def guard():
    for family,addr in [(socket.AF_INET,'192.0.2.1'),(socket.AF_INET6,'2001:db8::1')]:
        for typ in [socket.SOCK_DGRAM,socket.SOCK_STREAM]:
            with socket.socket(family,typ) as probe:
                probe.settimeout(.5)
                if probe.connect_ex((addr,443)) not in (errno.EPERM,errno.EACCES):
                    raise SystemExit('Offline policy missing. Session cancelled.')
guard()
def audit(event,args):
    if event not in ('socket.getaddrinfo','socket.connect','socket.sendto','socket.gethostbyname','socket.gethostbyaddr'):return
    addr=args[1] if event in ('socket.connect','socket.sendto') else args[0]
    if isinstance(addr,tuple):addr=addr[0]
    if isinstance(addr,bytes):addr=addr.decode('ascii','strict')
    if event=='socket.connect' and isinstance(args[1],tuple) and args[1][1] in (11434,11435,11436):raise PermissionError('Only private Ollama allowed')
    if addr not in ('127.0.0.1','::1','localhost',None) and not str(addr).startswith('/'):
        raise PermissionError('Network access disabled')
sys.addaudithook(audit)
import uvicorn
from offline_kit.cli_server import listen
from offline_kit.web import create_app
from fastapi.responses import JSONResponse


stop=ShutdownSignals()
for sig in (signal.SIGHUP,signal.SIGTERM):signal.signal(sig,stop)
def blocked(path):
    return (path.startswith(('/api/google/','/api/discover/refresh','/api/jobs/download','/api/jobs/signed-download',
                             '/api/repositories/clone','/api/maps/download','/api/runtime/start-chat','/api/onboarding/install'))
            or '/google/' in path or path.endswith(('/open','/open-vlc','/locate','/browse','/install','/upload','/refresh','/clone')))
def launch(tmp):
    if check:
        try:socket.getaddrinfo('example.invalid',443)
        except PermissionError:print('PASS denied external DNS lookup',flush=True)
        else:raise RuntimeError('DNS policy missing')
    config=json.loads((root/'config/ai.json').read_text())
    host=config['rag']['ollama_host']
    if host not in ('127.0.0.1:11434','127.0.0.1:11435','127.0.0.1:11436'): raise SystemExit('Incorrect local model address.')
    host='127.0.0.1:0'
    model=Path('/Applications/Ollama.app/Contents/Resources/ollama')
    if not model.is_file():raise SystemExit('Install local Ollama before starting.')
    proc=spawn_guarded([model,'serve'],env=dict(os.environ,HOME=tmp,OLLAMA_HOST=host,
        OLLAMA_MODELS=str(root/'models/ollama'),OLLAMA_NUM_PARALLEL='1'),
        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    endpoint=OwnedModelEndpoint(proc)
    print('Offline Only',edition,'controller',os.getpid(),'model supervisor',proc.pid,flush=True)
    try:
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            if proc.poll() is not None:raise SystemExit('Local Ollama failed to start.')
            try:
                models=endpoint.models()
                break
            except ModelNotReady:time.sleep(.15)
        else:raise SystemExit('Local Ollama did not become ready.')
        if check:
            response=json.loads(endpoint.request('POST','/api/generate',body=json.dumps(dict(model=config['rag']['default_model'],prompt='Say hello.',stream=False,options={'num_predict':10})),timeout=90))
            assert response['response'].strip()
            print('PASS private model inference',flush=True)
        if config['rag']['default_model'] not in models:
            raise SystemExit('Configured model missing. No download was attempted.')
        with listen(0) as ui,listen(0) as reader:
            ports=ui.getsockname()[1],reader.getsockname()[1]
            url='http://127.0.0.1:'+str(ports[0])
            app=create_app(root,root/'frontend/dist',cli_reader_ports=ports,app_paths={},
                           model_list_probe=endpoint.models,model_opener=endpoint.open)
            @app.middleware('http')
            async def enforce(request,call_next):
                if blocked(request.url.path) and request.url.path!='/api/google/status':
                    return JSONResponse({'detail':'Unavailable in Offline Only mode'},status_code=403)
                resp=await call_next(request)
                if request.url.path=='/':
                    resp.headers['X-DNS-Prefetch-Control']='off'
                    resp.headers['Content-Security-Policy']+="; form-action 'self'"
                return resp
            srv=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=ports[0],proxy_headers=False,log_level='error',access_log=False))
            thread=threading.Thread(target=lambda:srv.run(sockets=[ui,reader]),daemon=True)
            thread.start()
            try:
                wait_server(srv,thread,proc)
                print('READY',*ports,flush=True)
                monitor(proc,thread,sys.stdin)
            finally:
                stop.begin()
                stop_server(srv,thread)
    finally:
        stop.begin()
        stop_group(proc)
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir='/private/tmp') as tmp:
        try:launch(tmp)
        except KeyboardInterrupt:pass

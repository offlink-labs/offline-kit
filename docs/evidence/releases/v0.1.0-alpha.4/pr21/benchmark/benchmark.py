"""Local macOS Ollama comparison. No downloads, application settings or live catalog."""
import argparse, datetime, errno, hashlib, http.client, json, os, re, socket
import subprocess as sp
import sys, threading, time, unicodedata
from pathlib import Path
from stage import MODELS, digest

ROOT = Path(__file__).resolve().parent
PORT = 11527
CASES = json.loads((ROOT/'cases.json').read_text())
PROBE = 'Write the integers from 1 to 150 in ascending order, separated by spaces. No introduction.'
OPTIONS = dict(temperature=0,seed=17,num_ctx=2048,num_predict=64)

def prompt(case, reverse):
    _,_,question,_,_,sources=case
    if not sources:
        return 'Solve this code question. Return just the numeric result. No explanation.\n'+question
    items=list(sources.items())
    if reverse:
        items.reverse()
    return ('Use only the notes below. Return just the short answer followed by the IDs of all '
            'necessary notes, each in brackets, for example: Paris [A] [C]. '
            'If the answer cannot be determined, return only UNKNOWN without citations. '
            'No explanation.\n'+'\n'.join(f'[{key}] {text}' for key,text in items)+'\nQuestion: '+question)

def normalize(text):
    text=unicodedata.normalize('NFKC',text).casefold().strip().strip(' .。،!؟*\u200f\u200e')
    return re.sub(r'\s*,\s*',',',''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text))

def score(case, answer):
    _,kind,_,gold,refs,_=case
    marker=r'\[([A-Za-z](?:\s*,\s*[A-Za-z])*)\]'
    ids=set(re.findall('[A-Z]',','.join(re.findall(marker,answer)).upper()))
    value=normalize(re.sub(marker,'',answer))
    match=value==normalize(gold)
    return dict(exact=match, citation=(ids==set(refs)) if refs else None,
                passed=match and ids==set(refs), cited=sorted(ids),
                false_refusal=kind!='refusal' and value=='unknown')

def request(path, body=None, stream=False):
    client=http.client.HTTPConnection('127.0.0.1',PORT,timeout=100)
    try:
        start=time.perf_counter()
        client.request('POST' if body else 'GET','/api/'+path,
                       json.dumps(body) if body else None,{'Content-Type':'application/json'})
        res=client.getresponse()
        if res.status!=200:
            raise RuntimeError(f'HTTP {res.status}: '+res.read(240).decode(errors='replace'))
        if not stream:
            return json.load(res)
        parts=[]
        first=None
        for line in res:
            item=json.loads(line)
            if 'error' in item:
                raise RuntimeError(item['error'])
            if item.get('response'):
                if first is None:
                    first=time.perf_counter()-start
                parts.append(item['response'])
            if item.get('done'):
                if first is None or not ''.join(parts).strip():
                    raise ValueError('Empty completion')
                count=item['eval_count']
                return dict(answer=''.join(parts).strip(),ttft_ms=round(first*1000,2),
                            elapsed_ms=round((time.perf_counter()-start)*1000,2),
                            load_ms=round(item['load_duration']/1e6,2),
                            tokens=count,tps=round(count*1e9/item['eval_duration'],2),
                            stop=item.get('done_reason'))
        raise ValueError('Incomplete stream')
    finally:
        client.close()

def cmd(*args):
    return sp.check_output(args, text=True,timeout=10).strip()

def sample():
    pressure,swap=cmd('sysctl','-n','kern.memorystatus_vm_pressure_level','vm.swapusage').splitlines()
    return dict(time=round(time.time(),3),pressure=int(pressure),
                swap_mib=float(re.search(r'used\s*=\s*([0-9.]+)M',swap)[1]))

def server(store):
    profile=str(ROOT/'loopback.sb')
    # Check the same network profile used for the independent local service.
    sp.run(['sandbox-exec','-f',profile,sys.executable,'-c',
            """import socket,errno
for host,af in [('192.0.2.1',socket.AF_INET),('2001:db8::1',socket.AF_INET6)]:
 s=socket.socket(af);s.settimeout(1)
 if s.connect_ex((host,443)) not in (errno.EPERM,errno.EACCES):raise SystemExit('external network not denied')
"""],check=True)
    with socket.socket() as s:
        s.bind(('127.0.0.1',PORT))
    env={k:v for k,v in os.environ.items() if not k.startswith('OLLAMA_') and 'proxy' not in k.lower()}
    env.update(OLLAMA_MODELS=str(store),OLLAMA_HOST=f'127.0.0.1:{PORT}',OLLAMA_NO_CLOUD='1',
               OLLAMA_NUM_PARALLEL='1',OLLAMA_MAX_LOADED_MODELS='1')
    return sp.Popen(['sandbox-exec','-f',profile,'/Applications/Ollama.app/Contents/Resources/ollama','serve'],
                    env=env,stdout=sp.DEVNULL,stderr=sp.DEVNULL)

def measure(model, output):
    samples=[sample()]
    stop=threading.Event()
    def monitor():
        while not stop.wait(.5):
            try:
                samples.append(sample())
            except (OSError,ValueError,sp.SubprocessError):
                break
    thread=threading.Thread(target=monitor,daemon=True)
    thread.start()
    def run(label,question,case=None,rep=0):
        try:
            row=request('generate',dict(model=model,prompt=question,options=OPTIONS,
                                         stream=True,keep_alive='3m'),True)
            if case:
                row.update(score(case,row['answer']))
        except (ValueError,OSError,RuntimeError,http.client.HTTPException) as exc:
            row={'error':type(exc).__name__}
            print(label,str(exc)[:150],flush=True)
        row.update(model=model,case=label,repeat=rep)
        with (output/'responses.jsonl').open('a') as f:
            f.write(json.dumps(row,ensure_ascii=False)+'\n')
        if not case and 'error' in row:
            raise RuntimeError('Performance probe failed')
    try:
        if request('ps')['models']:
            raise RuntimeError('Expected an empty dedicated service')
        run('cold',PROBE)
        resident=request('ps')['models']
        if len(resident)!=1 or resident[0]['name']!=model:
            raise ValueError('Unexpected resident model')
        for rep in (1,2):
            for c in CASES:
                run(c[0],prompt(c,rep==2),c,rep)
            print(model,'round',rep,'done',flush=True)
        run('warm',PROBE)
    finally:
        stop.set()
        thread.join()
        samples.append(sample())
        with (output/'resources.jsonl').open('a') as f:
            f.write(json.dumps(dict(model=model,samples=samples))+'\n')
        request('generate',dict(model=model,keep_alive=0,stream=False))
        for _ in range(100):
            if not request('ps')['models']:
                break
            time.sleep(.15)
        else:
            raise RuntimeError('Unload failed')

def main(store,output):
    inventory=json.loads((store/'inventory.json').read_text())
    expected={}
    for name in MODELS:
        path=store/'manifests/registry.ollama.ai/library'/Path(*name.split(':'))
        if digest(path)!=inventory[name]['sha256']:
            raise ValueError('Manifest changed')
        expected[name]=inventory[name]['sha256']
    output.mkdir()
    proc=server(store)
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError('Dedicated Ollama startup failed')
            try:
                tags=request('tags')['models']
                break
            except OSError:
                time.sleep(.15)
        else:
            raise RuntimeError('Service not ready')
        if {m['name']:m['digest'].removeprefix('sha256:') for m in tags}!=expected:
            raise ValueError('Service inventory differs from staged models')
        meta=dict(started=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  chip=cmd('sysctl','-n','machdep.cpu.brand_string'),
                  ram_gib=int(cmd('sysctl','-n','hw.memsize'))//2**30,
                  macos=cmd('sw_vers','-productVersion'),ollama=request('version')['version'],
                  options=OPTIONS,models=expected,inventory=inventory,network='loopback only; IPv4 and IPv6 controls denied',
                  hashes={n:digest(ROOT/n) for n in ['cases.json','benchmark.py','loopback.sb','stage.py']})
        (output/'run.json').write_text(json.dumps(meta,indent=2)+'\n')
        for model in MODELS:
            print('Starting',model,flush=True)
            measure(model,output)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(20)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('store',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    main(a.store.resolve(strict=True),a.output)

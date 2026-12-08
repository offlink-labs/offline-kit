#!/usr/bin/env python3
"""Read-only search acceptance on the available Mac; no inference or indexing.

Run on the target Mac from its checkout, while its local app is running:
python3 scripts/validate_search_library.py --output /private/tmp/search-device.json
Missing source files are skipped explicitly, never counted as passes.
"""
import argparse,base64,getpass,hashlib,json,platform,sqlite3,statistics,subprocess,time
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import HTTPRedirectHandler,ProxyHandler,Request,build_opener
ROOT=Path(__file__).resolve().parents[1]


# Public-content targets already present in the development library. Avoid
# scanning arbitrary private contents to invent queries or publishing raw results.
BOOK='knowledge/books/pride-and-prejudice.txt'
PDF='knowledge/survival/fema-emergency-supply-list.pdf'
REPO='knowledge/repos/micrograd/'
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):
  return None

CASES=[
 ('title','pride-and-prejudice.txt',BOOK,''),('title','fema-emergency-supply-list.pdf',PDF,''),
 ('title','engine.py',REPO+'micrograd/engine.py',''),('title','test_engine.py',REPO+'test/test_engine.py',''),
 ('topic','backpropagation',REPO+'README.md',''),('topic','emergency supplies',PDF,''),
 ('topic','Bennet Darcy',BOOK,''),('topic','neural networks',REPO+'README.md',''),
 ('phrase','"portable waterproof container"',PDF,''),('phrase','"scalar values"',REPO+'README.md',''),('phrase','"good fortune"',BOOK,''),
 ('identifier','zero_grad',REPO+'micrograd/nn.py',''),('identifier','test_sanity_check',REPO+'test/test_engine.py',''),('identifier','requires_grad',REPO+'test/test_engine.py',''),
 ('scope','water',PDF,'survival'),('scope','Elizabeth',BOOK,'books-classics'),('scope','backpropagation',REPO+'README.md','local'),
 ('new_title','nn.py',REPO+'micrograd/nn.py',''),('new_topic','Bingley',BOOK,''),('new_topic','batteries',PDF,''),
 ('new_phrase','"Prescription medications"',PDF,''),('new_phrase','"binary classification"',REPO+'README.md',''),
 ('new_identifier','__add__',REPO+'micrograd/engine.py',''),('new_identifier','test_more_ops',REPO+'test/test_engine.py',''),
 ('new_topic','gradient',REPO+'micrograd/engine.py',''),('new_topic','backward',REPO+'micrograd/engine.py',''),
 ('new_case','BACKPROPAGATION',REPO+'README.md',''),('new_phrase','"Important family documents"',PDF,''),
 ('new_scope','Darcy',BOOK,'books-classics'),
 ('absence','zxqvnonexistent20261201',None,''),('scope_absence','backpropagation',None,'books-classics'),
 ('new_absence','zzqvpassagenavigation',None,''),('new_scope_absence','backpropagation',None,'survival')]

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',default='http://127.0.0.1:8011');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 url=urlsplit(a.url)
 if url.scheme!='http' or url.hostname not in ('127.0.0.1','localhost') or url.username or url.password:p.error('Use the existing local loopback server')
 if a.output.exists():p.error('Preserve existing evidence; choose a new output path')
 password=getpass.getpass('Password printed by the local Offline Kit UI server: ')
 authorization='Basic '+base64.b64encode(('kit:'+password).encode()).decode()
 opener=build_opener(ProxyHandler({}),NoRedirect())
 def get(path,params):
  req=Request(a.url.rstrip('/')+path+'?'+urlencode(params),headers={'Authorization':authorization})
  with opener.open(req,timeout=30) as r:return json.load(r)
 records=[];times=[]
 with sqlite3.connect('file:'+str(ROOT/'index/catalog.sqlite')+'?mode=ro',uri=True) as con:
  counts=con.execute('select count(*),sum(length(body)>0) from files').fetchone()
  for i,(group,q,path,source) in enumerate(CASES):
   target=con.execute('select id from files where path=?',(path,)).fetchone() if path else None
   record={'case':i+1,'group':group,'query':q}
   if path and not target:records.append({**record,'status':'skipped_missing_source'});continue
   samples=[]
   for _ in range(3):
    start=time.perf_counter();data=get('/api/catalog',{'q':q,'source':source,'unified':'true','limit':48});samples.append((time.perf_counter()-start)*1000)
   items=data['items'];ids=[str(x['id']) for x in items];rank=ids.index(str(target[0]))+1 if target and str(target[0]) in ids else None
   scope_ok=not source or all((x.get('source_id') or 'local')==source for x in items)
   passed=(rank is not None and rank<=5) if target else not items
   records.append({**record,'status':'passed' if passed and scope_ok else 'failed','rank':rank,'scope_passed':scope_ok});times+=samples
  navigation=[]
  for q,path in [('backpropagation',REPO+'README.md'),('zero_grad',REPO+'micrograd/nn.py'),('__add__',REPO+'micrograd/engine.py'),('test_sanity_check',REPO+'test/test_engine.py')]:
   row=con.execute('select id from files where path=?',(path,)).fetchone()
   if not row:navigation.append({'query':q,'status':'skipped_missing_source'});continue
   data=get(f'/api/items/{row[0]}/preview',{'q':q});body=(ROOT/path).read_text()
   marked=''.join(x['text'] for x in data.get('parts',[]) if x['match'])
   passed=data.get('match_status')=='phrase' and marked.casefold()==q.casefold() and data['text'] in body
   navigation.append({'query':q,'status':'passed' if passed else 'failed','line':data.get('line')})
 try:host=subprocess.check_output(['sysctl','-n','hw.model'],text=True).strip()
 except (OSError,subprocess.CalledProcessError):host=platform.machine()
 times.sort()
 result={'classification':'same_agent_existing_library_check','host':host,'catalog_entries':counts[0],'indexed_text_entries':counts[1],'cases':records,'navigation':navigation,'passed':sum(x['status']=='passed' for x in records),'failed':sum(x['status']=='failed' for x in records),'skipped':sum(x['status'].startswith('skipped') for x in records),'http_samples':len(times),'http_p50_ms':round(statistics.median(times),3) if times else None,'http_p95_ms':round(times[int(.95*(len(times)-1))],3) if times else None,'model_config_sha256':hashlib.sha256((ROOT/'config/ai.json').read_bytes()).hexdigest(),'limitations':['Warm HTTP timings; no physical disconnection test.','Missing sources are skipped; review coverage before accepting a device run.','This suite includes earlier exposed cases and 14 new cases; not independent blind evaluation.']}
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items() if k not in ('cases','model_config_sha256','limitations')}))
 raise SystemExit(1 if result['failed'] or any(x['status']=='failed' for x in navigation) else 0)
if __name__=='__main__':main()

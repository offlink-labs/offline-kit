"""Read-only before/after query comparison. Baseline module path is explicit."""
import argparse, hashlib, importlib.util, json, statistics, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from fastapi import FastAPI, HTTPException
from offline_kit.web import _root_identity, _item_file
from offline_kit import regional_maps
parser=argparse.ArgumentParser();parser.add_argument('--baseline',type=Path,required=True);args=parser.parse_args()
spec=importlib.util.spec_from_file_location('offline_kit.map_query_baseline',args.baseline)
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
old.__file__=regional_maps.__file__
def endpoint(module):
 app=FastAPI();root=Path.cwd();module.register_regional_maps(app,root,_root_identity(root),_item_file)
 return next(r.endpoint for r in app.routes if r.path.endswith('/{region_id}/features'))
functions=[endpoint(old),endpoint(regional_maps)];rows=[]
for region,(cx,cy) in regional_maps.CENTERS.items():
 for z in (14,15,16,17):
  for shift in (0,.002):
   dx=.02/2**(z-14);dy=dx*.6;results=[]
   # Alternate execution order to reduce systematic cache advantage.
   order=(0,1) if shift==0 else (1,0)
   out={}
   for i in order:
    start=time.perf_counter()
    try:r=functions[i](region,cx+shift-dx,cy-dy,cx+shift+dx,cy+dy,z,False,None)
    except HTTPException as exc:
     out[i]={'error':exc.status_code,'ms':round((time.perf_counter()-start)*1000,3)};continue
    elapsed=(time.perf_counter()-start)*1000
    data=json.loads(r.body);data.pop('serverMs',None)
    digest=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    out[i]={'ms':round(elapsed,3),'sha256':digest,'features':len(data['features']),'timing':r.headers.get('server-timing')}
   rows.append({'region':region,'zoom':z,'shift':shift,'before':out[0],'after':out[1],'identical':out[0].get('sha256') is not None and out[0].get('sha256')==out[1].get('sha256')})
print(json.dumps({'samples':rows,'all_identical':all(r['identical'] for r in rows)},indent=2))

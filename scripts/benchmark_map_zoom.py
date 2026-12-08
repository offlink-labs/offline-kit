"""Serial local feature-endpoint timing; includes JSON response encoding; excludes HTTP, browser and gesture wait. Run from repository root."""
import sys,json,time,statistics,resource
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'src'))
from fastapi import FastAPI
from offline_kit.web import _root_identity,_item_file
from offline_kit.regional_maps import register_regional_maps,CENTERS
app=FastAPI();root=Path.cwd()
register_regional_maps(app,root,_root_identity(root),_item_file)
f=next(r.endpoint for r in app.routes if r.path.endswith('/{region_id}/features'))
report={}
for region,center in CENTERS.items():
 samples=[]
 for i in range(12):
  z=(14,15,16,17)[i%4];dx=.045/(2**(z-14));dy=dx*.6
  cx,cy=center;cx+=(i//4)*.002
  t=time.perf_counter()
  try:
   d=f(region,cx-dx,cy-dy,cx+dx,cy+dy,z,prepared='--live' not in sys.argv)
   elapsed=(time.perf_counter()-t)*1000
   if hasattr(d,'body'):d=json.loads(d.body)
   samples.append(dict(zoom=z,ms=round(elapsed,3),features=len(d['features']),limited=d['limited'],overview=d.get('overview',False)))
  except Exception as e:samples.append(dict(zoom=z,error=str(e),ms=round((time.perf_counter()-t)*1000,3)))
 report[region]=samples
print(json.dumps({'samples':report,'scope':'12 sequential requests per metro at zooms 14–17; no cache flush or discarded warmup; same viewport sequence before and after', 'peak_rss':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},indent=2))

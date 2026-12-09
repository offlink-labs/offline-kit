"""Synthetic bounded GeoJSON serialization comparison; isolated subprocesses."""
import hashlib,json,resource,statistics,subprocess,sys,time
from fastapi.encoders import jsonable_encoder
from starlette.responses import JSONResponse

def run(mode):
    # 4000 features, 60000 vertices: existing response ceilings, no real content.
    payload={'type':'FeatureCollection','limited':True,'features':[
        {'type':'Feature','id':str(i),'properties':{'name':'Synthetic road','layer':'lines'},
         'geometry':{'type':'LineString','coordinates':[[j*.001,i*.001] for j in range(15)]}}
        for i in range(4000)]}
    times=[]
    for _ in range(20):
        start=time.perf_counter()
        response=JSONResponse(jsonable_encoder(payload) if mode=='before' else payload)
        times.append((time.perf_counter()-start)*1000)
    return {'mode':mode,'median_ms':statistics.median(times),'max_ms':max(times),
            'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'response_bytes':len(response.body),'sha256':hashlib.sha256(response.body).hexdigest()}
if __name__=='__main__':
    if len(sys.argv)>1:print(json.dumps(run(sys.argv[1])))
    else:
        results=[json.loads(subprocess.check_output([sys.executable,__file__,mode],text=True)) for mode in ('before','after')]
        assert results[0]['sha256']==results[1]['sha256']
        print(json.dumps(results,indent=2))

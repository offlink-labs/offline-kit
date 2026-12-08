#!/usr/bin/env python3
"""Read-only metro tile benchmark; excludes HTTP, browser rendering and source builds."""
import json
import math
from pathlib import Path
import resource
import sqlite3
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.atlanta_tiles import PROFILES, read_tiles

def run():
    report={'scope':'Warm local tile-reader benchmark; not end-to-end pan latency or M1 acceptance', 'samples_per_region':30, 'regions':{}}
    for region,(path,coverage) in PROFILES.items():
        w,s,e,n=coverage
        samples=[]
        with sqlite3.connect(f'file:{path}?mode=ro&immutable=1',uri=True) as c:
            c.execute('PRAGMA cache_size=-2048');c.execute('PRAGMA mmap_size=0')
            for i in range(31):
                z=(8,10,12,13)[i%4]
                scale={8:1,10:.6,12:.25,13:.12}[z]
                cx=w+(e-w)*(.25+.5*(i%5)/4);cy=s+(n-s)*(.25+.5*(i%3)/2)
                dx=(e-w)*scale/2;dy=(n-s)*scale/2
                start=time.perf_counter()
                data=read_tiles(c,(cx-dx,cy-dy,cx+dx,cy+dy),z,coverage)
                elapsed=(time.perf_counter()-start)*1000
                if i:samples.append({'zoom':z,'ms':round(elapsed,3),'features':len(data['features']),'limited':data['limited'],'highways':sum(f['properties'].get('highway') in ('motorway','motorway_link','trunk','trunk_link') for f in data['features'])})
        ordered=sorted(v['ms'] for v in samples)
        report['regions'][region]={'median_ms':ordered[len(ordered)//2],'p95_ms':ordered[math.ceil(len(ordered)*.95)-1],'max_ms':max(ordered),'cache_bytes':Path(path).stat().st_size,'samples':samples}
    report['reader_process_peak_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report['rss_units']='bytes on macOS; standalone reader process, excludes service/browser'
    return report

if __name__=='__main__':
    print(json.dumps(run(),indent=2))

#!/usr/bin/env python3
"""No-network search benchmark; builds an authored in-memory FTS catalog."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import statistics
import time
ROOT=Path(__file__).resolve().parents[1]
FIXTURE=ROOT/'tests/fixtures/search-first-delivery.json'


def catalog():
    con=sqlite3.connect(':memory:')
    con.executescript('''CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,body TEXT,kind TEXT,source_id TEXT,parse_status TEXT,duplicate_of INTEGER);
    CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);''')
    con.create_function('internal_map_glyph',2,lambda *a:0)
    con.create_function('in_category',3,lambda *a:1)
    fixture=json.loads(FIXTURE.read_text())
    for d in fixture['documents']:
        path=f"knowledge/{d['id']}.txt"
        con.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,NULL)',(d['id'],path,d['name'],d['body'],'knowledge',d['source'],d['status']))
        con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(d['id'],d['name'],path,d['body']))
    return con,fixture['cases']


def load(path):
    spec=importlib.util.spec_from_file_location('search_benchmark_candidate',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def run(module,split):
    con,cases=catalog();records=[]
    try:
        for c in cases:
            if c['split']!=split:continue
            timings=[]
            for _ in range(5):
                start=time.perf_counter()
                result=module.search_results(con,q=c['q'],category='',source=c.get('source',''),kind='',readiness='',sort='relevance',offset=0,limit=100,enrich=lambda x:{**x,'readiness':'Ready offline'},registered=[],music=None,fields=[],select='*')
                timings.append((time.perf_counter()-start)*1000)
            ids=[x['id'] for x in result['items']];rank=ids.index(c['target'])+1 if c['target'] in ids else None
            records.append({'id':c['id'],'group':c['group'],'target':c['target'],'rank':rank,'top5':rank is not None and rank<=5,'empty':not ids,'p50_ms':round(statistics.median(timings),3),'samples_ms':timings})
    finally:con.close()
    positive=[x for x in records if x['target'] is not None];times=sorted(t for x in records for t in x.pop('samples_ms'))
    return {'cases':records,'answerable':len(positive),'top5':sum(x['top5'] for x in positive),'mrr':round(sum(1/x['rank'] if x['rank'] else 0 for x in positive)/len(positive),4),'absence_passed':sum(x['empty'] for x in records if x['target'] is None),'p50_ms':round(statistics.median(times),3),'p95_ms':round(times[int(.95*(len(times)-1))],3)}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--implementation',type=Path,required=True);p.add_argument('--split',choices=['development','transfer'],required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():p.error('Preserve existing result files')
    plan=json.loads((ROOT/'docs/evidence/search/plan.json').read_text())
    if hashlib.sha256(FIXTURE.read_bytes()).hexdigest()!=plan['fixture_sha256']:p.error('Fixture differs from frozen plan')
    result=run(load(a.implementation),a.split);result.update(classification='synthetic_search_benchmark',split=a.split,implementation_sha256=hashlib.sha256(a.implementation.read_bytes()).hexdigest(),fixture_sha256=plan['fixture_sha256'])
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='cases'}))
if __name__=='__main__':main()

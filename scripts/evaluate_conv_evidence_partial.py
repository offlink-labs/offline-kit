#!/usr/bin/env python3
"""Bounded opt-in real-model evaluation; never downloads or modifies the live index."""
import argparse,json,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts import ai
from scripts.evaluate_conv_real import run_case

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--split',choices=['development','transfer'],required=True);p.add_argument('--repeat',type=int,choices=[1,2],default=1);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 partial=a.output.with_suffix('.partial.json')
 if a.output.exists() or partial.exists():p.error('Preserve prior evidence')
 fixture=ROOT/'tests/fixtures/conv-evidence-partial.json';plan=json.loads((ROOT/'docs/evidence/conv/evidence-partial/plan.json').read_text());sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
 assert sha(fixture)==plan['fixture_sha256'] and sha(ROOT/'config/ai.json')==plan['config_sha256']
 report={'classification':'real_model_development_not_acceptance','ai_sha256':sha(ROOT/'scripts/ai.py'),'fixture_sha256':sha(fixture),'records':[]}
 for repeat in range(a.repeat):
  for case in json.loads(fixture.read_text())['cases']:
   if case['split']!=a.split:continue
   for lane in ['synthesis','end_to_end']:
    config=ai.load_config();config['rag']['experimental_partial_answers']=True
    result=run_case(case,lane,config);result['repeat']=repeat+1;report['records'].append(result)
    partial.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'id':case['id'],'lane':lane,'repeat':repeat+1,'calls':len(result['model_calls']),'error':result.get('error'),'http_status':result.get('http_status')}),flush=True)
 partial.rename(a.output)
if __name__=='__main__':main()

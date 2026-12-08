#!/usr/bin/env python3
"""Explicit real-model evaluation of requirement records; authored sources only."""
import argparse,hashlib,io,json,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts import ai
from scripts.evaluate_conv_real import run_case


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--case');p.add_argument('--model',choices=['gemma3:1b','qwen3:4b-instruct-2507-q4_K_M'],default='gemma3:1b');p.add_argument('--mode',choices=['baseline','records','end_to_end'],required=True);p.add_argument('--split',choices=['development','transfer'],default='development');p.add_argument('--repeat',type=int,choices=[1,2],default=1);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 partial=a.output.with_suffix('.partial.json')
 if a.output.exists() or partial.exists():p.error('Preserve prior evidence')
 fixture=ROOT/'tests/fixtures/conv-requirements.json';plan=json.loads((ROOT/'docs/evidence/conv/requirements/plan.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 assert sha(fixture)==plan['fixture_sha256'] and sha(ROOT/'config/ai.json')==plan['config_sha256']
 report={'model':a.model,'mode':a.mode,'split':a.split,'classification':'authored_real_model_selection_not_synthesis_acceptance','records':[],'ai_sha256':sha(ROOT/'scripts/ai.py'),'requirements_sha256':sha(ROOT/'src/offline_kit/answer_requirements.py')}
 for repeat in range(a.repeat):
  for case in json.loads(fixture.read_text())['cases']:
   if case['split']!=a.split or (a.case and case['id']!=a.case):continue
   config=ai.load_config();config['rag']['default_model']=a.model;config['rag']['requirement_records']=a.mode!='baseline'
   if a.mode=='end_to_end':
    result=run_case(case,'end_to_end',config);records=result.get('response',{}).get('requirement_records',[])
   else:
    calls=[]
    def infer(req,timeout=90):
     payload=json.loads(req.data);assert payload['options']=={'num_predict':256,'num_ctx':2048}
     with ai._local_urlopen(req,timeout=timeout) as response:raw=response.read()
     value=json.loads(raw);calls.append({k:value.get(k) for k in ('response','done','done_reason','prompt_eval_count','eval_count','total_duration')})
     return io.BytesIO(raw)
    passages=[{'path':f'knowledge/source{i}.txt','citation':f'fixture {i}','excerpt':text,'source_sha256':hashlib.sha256(text.encode()).hexdigest()} for i,text in enumerate(case['sources'],1)]
    try:
     answer=ai.generate_answer(case['question'],passages,None,config,infer)
     records=getattr(answer,'requirement_records',[])
     result={'answer':str(answer),'outcome':getattr(answer,'outcome','answered'),'model_calls':calls,'requirement_records':records}
    except Exception as exc:result={'error':str(exc),'model_calls':calls};records=[]
   checks=[]
   for record,expected in zip(records,case['expected_evidence']):
    actual=[int(re.search(r'source(\d+)\.txt',e['path'])[1]) for e in record['evidence']]
    identity=all(e['text']==case['sources'][int(re.search(r'source(\d+)\.txt',e['path'])[1])-1] and e['excerpt_sha256']==hashlib.sha256(e['text'].encode()).hexdigest() for e in record['evidence'])
    checks.append({'id':record['id'],'expected_sources':expected,'selected_sources':actual,'exact_text':identity,'passed':sorted(actual)==expected and identity and record['status']==('evidence_found' if expected else 'not_established')})
   result.update(id=case['id'],repeat=repeat+1,checks=checks,selection_passed=len(checks)==len(case['expected_evidence']) and all(x['passed'] for x in checks) if a.mode!='baseline' else None)
   report['records'].append(result);partial.write_text(json.dumps(report,indent=2)+'\n')
   print(json.dumps({'id':case['id'],'repeat':repeat+1,'calls':len(result['model_calls']),'passed':result['selection_passed'],'error':result.get('error')}),flush=True)
 partial.rename(a.output)
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Run Gemma against the exact historical gold passages and selector.

Reads a pinned local Git blob verified against the previous evaluation plan.
No model download, app deployment, configuration write, or live catalog write.
"""
import argparse, hashlib, json, subprocess, types, time
from pathlib import Path
from evaluate_library_qa import ROOT, ai, load_sources, gold_passages
from score_library_qa import score_selection


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if args.output.exists() or args.output.with_suffix('.partial.json').exists():parser.error('Preserve existing evidence')
    plan=json.loads((ROOT/'docs/evidence/conv/library-evaluation/plan.json').read_text())
    filename='src/offline_kit/answer_requirements.py'
    source=subprocess.check_output(['git','show','a520a57:'+filename],cwd=ROOT)
    assert hashlib.sha256(source).hexdigest()==plan['frozen_hashes'][filename]
    baseline=types.ModuleType('historical_requirements');exec(compile(source,'historical_requirements','exec'),baseline.__dict__)
    fixture=json.loads((ROOT/plan['fixture']).read_text());sources=load_sources(fixture)
    config=ai.load_config();model='gemma3:1b';calls=[]
    with ai._local_urlopen('http://127.0.0.1:11435/api/tags',timeout=5) as r:installed=json.load(r)['models']
    assert any(m['name']==model and m['digest']==plan['model_digests'][model] for m in installed)
    def infer(payload,timeout):
        assert payload['model']==model and payload['options']=={'num_predict':256,'num_ctx':2048}
        if len(calls)>=80:raise RuntimeError('Call cap reached')
        start=time.monotonic()
        with ai._local_urlopen(ai.request.Request('http://127.0.0.1:11435/api/generate',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'}),timeout=timeout) as response:value=json.load(response)
        calls.append({'seconds':round(time.monotonic()-start,3),'done_reason':value.get('done_reason'),'prompt_eval_count':value.get('prompt_eval_count'),'eval_count':value.get('eval_count')})
        return value
    report={'model':model,'selector_sha256':hashlib.sha256(source).hexdigest(),'fixture_sha256':hashlib.sha256((ROOT/plan['fixture']).read_bytes()).hexdigest(),'records':[]}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    for repeat in (1,2):
        for case in fixture['cases']:
            if not case['requirements']:continue
            question=case.get('oracle_question',case['question']);parts=baseline.plan_question(question);before=len(calls)
            records=baseline.collect_records(parts,gold_passages(case,fixture,sources),model,config['rag'],infer)
            score=score_selection(case,records,sources)
            report['records'].append({'id':case['id'],'repeat':repeat,'records':records,'score':score,'calls':len(calls)-before})
            args.output.with_suffix('.partial.json').write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps({'id':case['id'],'repeat':repeat,'passed':score['passed']}),flush=True)
    report['model_calls']=calls;report['total_calls']=len(calls)
    report['passed']=sum(r['score']['passed'] for r in report['records']);report['denominator']=len(report['records'])
    args.output.write_text(json.dumps(report,indent=2)+'\n');args.output.with_suffix('.partial.json').unlink()

if __name__=='__main__':main()

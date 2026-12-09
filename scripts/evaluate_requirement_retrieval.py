#!/usr/bin/env python3
"""Frozen, fresh end-to-end requirement retrieval evaluation; no live catalog writes."""
import argparse, hashlib, json
from pathlib import Path
from evaluate_conv_real import ai, run_case, ROOT


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    partial=args.output.with_suffix('.partial.json')
    if args.output.exists() or partial.exists(): parser.error('Preserve existing evidence')
    fixture=ROOT/'tests/fixtures/conv-retrieval-fresh.json'
    plan=json.loads((ROOT/'docs/evidence/conv/requirement-retrieval/plan.json').read_text())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    for name,digest in plan['frozen_hashes'].items():
        if sha(ROOT/name)!=digest: parser.error('Frozen input changed: '+name)
    config=ai.load_config();config['rag']['requirement_records']=True
    report={'classification':'authored fresh API cases, not independent acceptance','model':config['rag']['default_model'],'records':[]}
    for repeat in range(2):
        for case in json.loads(fixture.read_text())['cases']:
            result=run_case(case,'end_to_end',config)
            records=result.get('response',{}).get('requirement_records',[])
            checks=[]
            for record,expected in zip(records,case['expected_evidence']):
                selected=sorted({int(Path(e['path']).stem.removeprefix('source')) for e in record['evidence']})
                excerpts=record['evidence']+record.get('review_excerpts',[])
                exact=all(e['text'] in case['sources'][int(Path(e['path']).stem.removeprefix('source'))-1] and hashlib.sha256(e['text'].encode()).hexdigest()==e['excerpt_sha256'] for e in excerpts)
                visible={int(Path(e['path']).stem.removeprefix('source')) for e in excerpts}
                retrieval_ok=not record.get('retrieval_missing_sources')
                checks.append({'selected':selected,'expected':expected,'exact':exact,'retrieval_complete':retrieval_ok,'conflict_visible':set(expected)<=visible,'passed':selected==expected and exact and retrieval_ok and record['status'] not in ('error','budget_limited')})
            result.update(repeat=repeat+1,checks=checks,passed=len(checks)==len(case['expected_evidence']) and all(c['passed'] for c in checks))
            report['records'].append(result)
            partial.write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps({'id':case['id'],'repeat':repeat+1,'passed':result['passed'],'calls':len(result['model_calls'])}),flush=True)
    report['gate_passed']=all(r['passed'] for r in report['records'])
    report['total_calls']=sum(len(r['model_calls']) for r in report['records'])
    args.output.write_text(json.dumps(report,indent=2)+'\n');partial.unlink()

if __name__=='__main__':main()

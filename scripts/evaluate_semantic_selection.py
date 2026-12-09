#!/usr/bin/env python3
"""Frozen semantic evidence extraction evaluation; no live catalog writes."""
import argparse, hashlib, json
from pathlib import Path
from evaluate_conv_real import ai, run_case, ROOT


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--split',choices=['diagnostic','held_out'],required=True)
    parser.add_argument('--repeat',type=int,choices=[1,2],default=2)
    args=parser.parse_args()
    partial=args.output.with_suffix('.partial.json')
    if args.output.exists() or partial.exists(): parser.error('Preserve existing evidence')
    plan=json.loads(args.plan.read_text())
    fixture=ROOT/plan['fixture']
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    for name,digest in plan['frozen_hashes'].items():
        if sha(ROOT/name)!=digest: parser.error('Frozen input changed: '+name)
    config=ai.load_config();config['rag']['requirement_records']=True
    if plan.get('model'): config['rag']['default_model']=plan['model']
    if plan.get('evidence_selection'): config['rag']['evidence_selection']=plan['evidence_selection']
    report={'classification':'authored fresh API cases, not independent acceptance','model':config['rag']['default_model'],'records':[]}
    for repeat in range(args.repeat):
        for case in json.loads(fixture.read_text())['cases']:
            if case['split'] != args.split: continue
            result=run_case(case,'end_to_end',config)
            records=result.get('response',{}).get('requirement_records',[])
            checks=[]
            for record,expected in zip(records,case['expected_evidence']):
                selected=sorted({int(Path(e['path']).stem.removeprefix('source')) for e in record['evidence']})
                excerpts=record['evidence']+record.get('review_excerpts',[])
                exact=all(e['text'] in case['sources'][int(Path(e['path']).stem.removeprefix('source'))-1] and hashlib.sha256(e['text'].encode()).hexdigest()==e['excerpt_sha256'] for e in excerpts)
                visible={int(Path(e['path']).stem.removeprefix('source')) for e in excerpts}
                spans_ok=all(c.get('support_span') and c['support_span']['text'] in case['sources'][int(Path(c['path']).stem.removeprefix('source'))-1] and hashlib.sha256(c['support_span']['text'].encode()).hexdigest()==c['support_span']['sha256'] for c in record['source_checks'] if c['status']=='selected')
                exact=exact and spans_ok
                retrieval_ok=not record.get('retrieval_missing_sources')
                checks.append({'selected':selected,'expected':expected,'exact':exact,'retrieval_complete':retrieval_ok,'conflict_visible':set(expected)<=visible,'passed':selected==expected and exact and retrieval_ok and record['status'] not in ('error','budget_limited')})
            result.update(repeat=repeat+1,checks=checks,passed=len(checks)==len(case['expected_evidence']) and all(c['passed'] for c in checks))
            report['records'].append(result)
            partial.write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps({'id':case['id'],'repeat':repeat+1,'passed':result['passed'],'calls':len(result['model_calls'])}),flush=True)
    report['split']=args.split
    report['gate_passed']=bool(report['records']) and all(r['passed'] for r in report['records'])
    report['total_calls']=sum(len(r['model_calls']) for r in report['records'])
    args.output.write_text(json.dumps(report,indent=2)+'\n');partial.unlink()

if __name__=='__main__':main()

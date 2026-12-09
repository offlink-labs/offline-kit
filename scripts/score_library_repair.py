#!/usr/bin/env python3
"""Score repaired-library runs independently of production answering code."""
import argparse, hashlib, json, statistics
from pathlib import Path
from evaluate_library_qa import ROOT, load_sources
from score_library_qa import score_answer, score_selection


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw-dir',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True)
    p.add_argument('--review',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():p.error('Preserve existing scores')
    f=json.loads(a.fixture.read_text());sources=load_sources(f);cases={c['id']:c for c in f['cases']};reviews=json.loads(a.review.read_text());out={}
    def metric(values):
        values=[v for v in values if v is not None]
        return {'passed':sum(values),'denominator':len(values)}
    for arm in ('candidate','default'):
        raw=json.loads((a.raw_dir/f'{arm}.json').read_text());rows=[]
        for r in raw['records']:
            c=cases[r['id']];answer=score_answer(c,r['response'],r['http_status']);review=reviews[arm][r['id']][str(r['repeat'])]
            answer['passed']=answer['automatic_passed'] and review['correct_and_faithful'] and review['attribution_correct'];answer['review']=review
            records=r['response'].get('requirement_records',[])
            rows.append({'id':r['id'],'repeat':r['repeat'],'category':r['category'],'split':r.get('split','unspecified'),'retrieval':r['retrieval'],
                'selection':score_selection(c,records,sources) if (arm=='candidate' or raw.get('pipeline')=='requirement_records') and c['requirements'] else None,
                'gold_selection':score_selection(c,r['oracle']['records'],sources) if r.get('oracle') else None,
                'answer':answer,'outcome':r['response'].get('outcome'),'seconds':r['seconds'],
                'budget_limited':sum(x['status']=='budget_limited' for part in records for x in part['source_checks']),
                'packed_checks':sum(bool(x.get('evidence_packed')) for part in records for x in part['source_checks'])})
        categories={category:{'retrieval':metric(r['retrieval']['passed'] for r in rows if r['category']==category),'answer':metric(r['answer']['passed'] for r in rows if r['category']==category)} for category in sorted({r['category'] for r in rows})}
        out[arm]={'summary':{'retrieval':metric(r['retrieval']['passed'] for r in rows),'selection':metric(r['selection']['passed'] if r['selection'] else None for r in rows),'gold_selection':metric(r['gold_selection']['passed'] if r['gold_selection'] else None for r in rows),'answer':metric(r['answer']['passed'] for r in rows),'budget_limited_checks':sum(r['budget_limited'] for r in rows),'packed_checks':sum(r['packed_checks'] for r in rows),'calls':raw['total_calls'],'median_pipeline_seconds':statistics.median(r['seconds'] for r in rows),'categories':categories},'records':rows,'raw_sha256':hashlib.sha256((a.raw_dir/f'{arm}.json').read_bytes()).hexdigest()}
    a.output.write_text(json.dumps({'classification':'Same-agent manual review, frozen expected facts, separate offline scorer.','arms':out},indent=2)+'\n')
    print(json.dumps({arm:value['summary'] for arm,value in out.items()},indent=2))

if __name__=='__main__':main()

#!/usr/bin/env python3
"""Score saved library regressions with explicit null-gold handling; no inference."""
import argparse
import hashlib
import json
from pathlib import Path


def metric(values):
    values=[v for v in values if v is not None]
    return {'passed':sum(values),'denominator':len(values)}


def lanes(row):
    """Absent oracle remains absent; a clarification is not a gold answer."""
    oracle=row.get('oracle')
    return row['response'].get('requirement_records',[]),None if oracle is None else oracle.get('records',[])


def displayed(records,answer):
    return all('> '+e['text'].replace('\n','\n> ') in answer for r in records for e in r.get('evidence',[]))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('raw','fixture','snapshot','review','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--reuse-report',type=Path);args=p.parse_args()
    if args.output.exists():p.error('Preserve existing scores')
    import sys
    sys.path[:0]=[str(args.snapshot.resolve()/'scripts'),str(args.snapshot.resolve()/'src'),str(args.snapshot.resolve())]
    from evaluate_library_qa import load_sources,retrieval_score
    from score_library_qa import score_selection,score_answer
    # Use the current read-only association evaluator, not application logic.
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from score_library_associations import score_associations,score_citations
    fixture=json.loads(args.fixture.read_text());sources=load_sources(fixture);cases={c['id']:c for c in fixture['cases']}
    raw=json.loads(args.raw.read_text());reviews=json.loads(args.review.read_text())['candidate']
    reuse=json.loads(args.reuse_report.read_text()) if args.reuse_report else None
    identities={(r['id'],r['repeat']):r['identical'] for r in reuse['records']} if reuse else {}
    rows=[]
    for row in raw['records']:
        case=cases[row['id']];manual=reviews[row['id']][str(row['repeat'])];records,gold=lanes(row)
        selection=score_selection(case,records,sources) if case['requirements'] else None
        if selection:selection['passed'] &= manual['selection_precision']
        gs=score_selection(case,gold,sources) if gold is not None and case['requirements'] else None
        if gs:gs['passed'] &= manual['gold_selection_precision']
        answer=score_answer(case,row['response'],row['http_status'])
        answer['passed']=answer['automatic_passed'] and all(manual[k] for k in ('correct_and_faithful','attribution_correct','selection_precision')) and displayed(records,row['response'].get('answer',''))
        ga=None
        if gold is not None:
            ga=score_answer(case,row['oracle'],200)
            ga['passed']=ga['automatic_passed'] and all(manual[k] for k in ('gold_correct_and_faithful','gold_attribution_correct','gold_selection_precision')) and displayed(gold,row['oracle'].get('answer',''))
        rows.append({'id':row['id'],'repeat':row['repeat'],'retrieval':retrieval_score(case,row['retrieved'],sources),
                     'selection':selection,'gold_selection':gs,'answer':answer,'gold_answer':ga,
                     'structural_associations':score_associations(case,records,sources),
                     'gold_associations':score_associations(case,gold,sources) if gold is not None else None,
                     'citation_identity':score_citations(row['response'],row['retrieved'],sources),
                     'semantic_output_identical':identities.get((row['id'],row['repeat'])),
                     'manual_review':manual,'gold_present':gold is not None})
    fields=('retrieval','selection','gold_selection','answer','gold_answer','structural_associations','gold_associations','citation_identity')
    summary={k:metric(r[k]['passed'] if r[k] is not None else None for r in rows) for k in fields}
    summary.update(calls=raw['total_calls'],semantic_output_identical=sum(r['semantic_output_identical'] is True for r in rows),changed_rows_manually_reviewed=sum(r['semantic_output_identical'] is False for r in rows))
    result={'classification':'Exposed library regression scored with existing selection, answer and source-association gates plus manual precision/faithfulness. Null oracle omitted from gold denominators; clarification remains a separate pipeline behavior. Not fresh held-out or human acceptance.',
            'raw_sha256':hashlib.sha256(args.raw.read_bytes()).hexdigest(),'fixture_sha256':hashlib.sha256(args.fixture.read_bytes()).hexdigest(),'review_sha256':hashlib.sha256(args.review.read_bytes()).hexdigest(),'summary':summary,'records':rows}
    if args.reuse_report:result['reuse_report_sha256']=hashlib.sha256(args.reuse_report.read_bytes()).hexdigest()
    with args.output.open('x') as out:out.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(summary))


if __name__=='__main__':main()

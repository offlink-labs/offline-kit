#!/usr/bin/env python3
"""Action audit provenance/coverage only; not semantic answer acceptance."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def sha(text): return hashlib.sha256(text.encode()).hexdigest()


def score_records(records, passages):
    rows = []
    for ri, record in enumerate(records):
        for ci, check in enumerate(record.get('source_checks', [])):
            audit = check.get('action_context'); errors = []; selected = check.get('status') == 'selected'
            status = audit.get('status') if isinstance(audit, dict) else 'missing'
            if isinstance(audit, dict):
                if status not in ('bound','mismatch','uncertain','not_assessed'): errors.append('invalid_status')
                basis = audit.get('basis')
                if basis not in ('bounded_action_context_not_entailment','explicit_code_measurement_sufficiency_not_verification'):
                    errors.append('invalid_basis')
                if basis == 'explicit_code_measurement_sufficiency_not_verification':
                    if status != 'uncertain' or audit.get('checks') or audit.get('qualifiers') or audit.get('frame_span'):
                        errors.append('invalid_measurement_claim')
                    if not audit.get('context_spans') and audit.get('reason') != 'measurement_selected_span_not_unique':
                        errors.append('measurement_without_context')
                matching = [p for p in passages if p['path'] == check.get('path') and sha(p['excerpt']) == check.get('excerpt_sha256')]
                if len(matching) != 1: errors.append('missing_unique_passage')
                else:
                    text = matching[0]['excerpt']
                    def valid(span, hashed=True):
                        start,end = span.get('start'),span.get('end')
                        return (type(start) is int and type(end) is int and 0 <= start < end <= len(text)
                                and text[start:end] == span.get('text') and (not hashed or sha(text[start:end]) == span.get('sha256')))
                    contexts = audit.get('context_spans', [])
                    if any(not valid(s) for s in contexts): errors.append('invalid_context')
                    def contained(span):
                        return valid(span,False) and any(s.get('start',len(text)) <= span['start'] and span['end'] <= s.get('end',-1) for s in contexts)
                    frame = audit.get('frame_span')
                    if frame and (not valid(frame) or not contained(frame)): errors.append('invalid_frame')
                    support = check.get('support_span')
                    for q in audit.get('qualifiers', []):
                        if not contained(q): errors.append('invalid_qualifier')
                        if support and valid(support):
                            inside = support['start'] <= q['start'] and q['end'] <= support['end']
                            if q.get('selected') != inside: errors.append('invalid_qualifier_selection_flag')
                    if status == 'bound' and (not contexts or not frame or not audit.get('checks')
                                             or any(c.get('status') != 'bound' for c in audit['checks'])):
                        errors.append('bound_without_verified_slots')
                if selected and (status == 'mismatch' or audit.get('selection_eligible') is False): errors.append('selected_ineligible')
            elif audit is not None: errors.append('invalid_audit')
            rows.append({'requirement_index':ri,'check_index':ci,'status':status,'selected':selected,
                         'ineligible':isinstance(audit,dict) and audit.get('selection_eligible') is False,'failures':sorted(set(errors))})
    return {'passed':all(not r['failures'] for r in rows), 'counts':dict(Counter(r['status'] for r in rows)),
            'selected_counts':dict(Counter(r['status'] for r in rows if r['selected'])),
            'ineligible_checks':sum(r['ineligible'] for r in rows),'checks':rows}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('raw','fixture','snapshot','output'): parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    import sys
    sys.path[:0]=[str(args.snapshot.resolve()/'scripts'),str(args.snapshot.resolve()/'src'),str(args.snapshot.resolve())]
    from evaluate_library_qa import load_sources,gold_passages
    fixture=json.loads(args.fixture.read_text());sources=load_sources(fixture);cases={c['id']:c for c in fixture['cases']};raw=json.loads(args.raw.read_text());rows=[]
    for r in raw['records']:
        rows.append({'id':r['id'],'repeat':r['repeat'],'pipeline':score_records(r['response'].get('requirement_records',[]),r['retrieved']),
                     'gold':score_records(r['oracle']['records'],gold_passages(cases[r['id']],fixture,sources))})
    summary={}
    for lane in ('pipeline','gold'):
        counts=Counter();selected=Counter()
        for row in rows: counts.update(row[lane]['counts']);selected.update(row[lane]['selected_counts'])
        summary[lane]={'passed':sum(r[lane]['passed'] for r in rows),'denominator':len(rows),'counts':dict(counts),'selected_counts':dict(selected),'ineligible_checks':sum(r[lane]['ineligible_checks'] for r in rows)}
    result={'classification':'Action audit integrity and coverage only; matching structural slots do not prove action, event, condition, or answer entailment.',
            'raw_sha256':hashlib.sha256(args.raw.read_bytes()).hexdigest(),'fixture_sha256':hashlib.sha256(args.fixture.read_bytes()).hexdigest(),'summary':summary,'records':rows}
    with args.output.open('x') as out:out.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(summary))


if __name__=='__main__':main()

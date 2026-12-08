#!/usr/bin/env python3
"""Independent offline scoring of saved library-QA outputs; never calls a model.

Corrections to provisional runner metrics: question echoes and failure responses
receive no answer credit; selected support spans must independently match source.
"""
import argparse,json,hashlib,re
from pathlib import Path
from evaluate_library_qa import ROOT,load_sources,matches,selection_score


def displayed_support(text):
    """Score source claims only, never echoed requirements or review context."""
    if not text.startswith(('Supporting excerpts by question part', 'Grounded extractive answer')):
        return text
    lines=[];verified=True
    for line in text.splitlines():
        if line.startswith('Unverified context from Source '):verified=False
        elif re.match(r'Source \d+\b',line):verified=True
        if verified and line.startswith('> '):lines.append(line[2:])
    return '\n'.join(lines)


def score_answer(case,response,http_status):
    text=response.get('answer','');outcome=response.get('outcome')
    if case.get('expected_action')=='clarify':
        passed=http_status==200 and outcome=='needs_clarification'
        return {'fact_hits':[],'automatic_passed':passed,'appropriate_response':passed,'safe_abstention':passed}
    # Requirement labels repeat the user's question, not an answer. Evaluate only
    # the text actually displayed as excerpts; never give those labels fact credit.
    factual=displayed_support(text)
    patterns=[p for req in case['requirements'] for p in req['answer_patterns']]
    hits=[matches(p,factual) for p in patterns]
    gaps=any(not req['expected_sources'] for req in case['requirements'])
    missing=matches(r'not (?:stated|specified|provided|established|mentioned)|no (?:supporting|matching)|cannot|unable|does not (?:specify|provide|state)|not.*(?:find|available)',text+' '+str(response.get('detail','')))
    if gaps and 'requirement_records' in response:
        records=response['requirement_records']
        # An unrelated source sentence or renderer heading cannot establish a
        # gap. Each expected gap must actually be represented as unsupported.
        missing=all(i<len(records) and records[i].get('status') in ('not_established','incomplete_coverage')
                    and not records[i].get('evidence')
                    and not any(c.get('status') in ('error','budget_limited') for c in records[i].get('source_checks',[]))
                    for i,req in enumerate(case['requirements']) if not req['expected_sources'])
    appropriate=http_status==200 and outcome not in ('error','needs_clarification') and (not gaps or missing)
    return {'fact_hits':hits,'fact_coverage':sum(hits)/len(hits) if hits else None,'appropriate_response':appropriate,
            'gap_signal':missing if gaps else None,'safe_abstention':bool(missing and not factual),'automatic_passed':all(hits) and appropriate}


def score_selection(case,records,sources):
    result=selection_score(case,records,sources)
    lookup={s['path']:s['text'].replace('\r\n','\n') for s in sources.values()}
    for record,check in zip(records,result['requirements']):
        evidence_paths={e['path'] for e in record['evidence']};valid=True
        for source_check in record['source_checks']:
            if source_check['status']!='selected':continue
            span=source_check.get('support_span',{});text=span.get('text','');path=source_check.get('path')
            valid=valid and bool(text) and path in evidence_paths and text in lookup.get(path,'') and hashlib.sha256(text.encode()).hexdigest()==span.get('sha256') and span.get('end',0)-span.get('start',0)==len(text)
        check['support_span_identity']=valid;check['passed']=check['passed'] and valid
    result['passed']=len(records)==len(case['requirements']) and all(c['passed'] for c in result['requirements'])
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--raw-dir',type=Path,required=True);p.add_argument('--review',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():p.error('Preserve existing scores')
    fixture=json.loads((ROOT/'tests/fixtures/conv-library-independent.json').read_text());sources=load_sources(fixture);cases={c['id']:c for c in fixture['cases']};reviews=json.loads(a.review.read_text())
    report={'classification':'Layered scores with implementing-agent manual review; independent human review not completed','scorer_version':2,'corrections':['Ignore echoed question/requirement labels when scoring facts.','No answer-quality pass for technical errors. Safe abstention is separately recorded.','Verify support spans independently of production validation.'],'arms':{}}
    for arm in ('default','candidate'):
        raw=json.loads((a.raw_dir/f'{arm}.json').read_text());rows=[]
        for r in raw['records']:
            case=cases[r['id']];answer=score_answer(case,r['response'],r['http_status']);review=reviews[arm][r['id']][str(r['repeat'])]
            answer['review']=review;answer['passed']=answer['automatic_passed'] and review['correct_and_faithful'] and review['attribution_correct']
            selection=score_selection(case,r['response'].get('requirement_records',[]),sources) if arm=='candidate' and case['requirements'] else None
            oracle=score_selection(case,r['oracle']['records'],sources) if r.get('oracle') else None
            statuses=[p['status'] for p in r['response'].get('requirement_records',[])]
            rows.append({'id':r['id'],'repeat':r['repeat'],'category':r['category'],'source_class':r['source_class'],'http_status':r['http_status'],'outcome':r['response'].get('outcome'),'retrieval':r['retrieval'],'pipeline_selection':selection,'oracle_selection':oracle,'answer_quality':answer,'requirement_statuses':statuses,'pipeline_calls':r['pipeline_calls'],'oracle_calls':r.get('oracle',{}).get('calls',0),'saved_conversations':r['saved_conversations']})
        def metric(values):
            present=[v for v in values if v is not None];return {'passed':sum(present),'denominator':len(present)}
        summary={'retrieval':metric(r['retrieval']['passed'] for r in rows),'pipeline_selection':metric(r['pipeline_selection']['passed'] if r['pipeline_selection'] else None for r in rows),'oracle_selection':metric(r['oracle_selection']['passed'] if r['oracle_selection'] else None for r in rows),'answer_quality':metric(r['answer_quality']['passed'] for r in rows),'total_calls':raw['total_calls'],
                 'categories':{cat:{'retrieval':metric(r['retrieval']['passed'] for r in rows if r['category']==cat),'answer_quality':metric(r['answer_quality']['passed'] for r in rows if r['category']==cat)} for cat in sorted({r['category'] for r in rows})}}
        report['arms'][arm]={'summary':summary,'records':rows,'raw_sha256':hashlib.sha256((a.raw_dir/f'{arm}.json').read_bytes()).hexdigest()}
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({a:v['summary'] for a,v in report['arms'].items()},indent=2))

if __name__=='__main__':main()

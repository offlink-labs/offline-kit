#!/usr/bin/env python3
"""Offline held-out scoring with manual precision/faithfulness gates. No inference; supplied frozen snapshot must be retained."""
import sys,json,re,hashlib,statistics,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('raw',nargs='+',type=Path)
parser.add_argument('--snapshot',type=Path,default=ROOT/'runtime/conv-independent-synthesis-snapshot')
parser.add_argument('--fixture',type=Path,default=ROOT/'tests/fixtures/conv-independent-library-v1.json')
parser.add_argument('--review-dir',type=Path,default=ROOT/'docs/evidence/conv/independent-evaluation')
parser.add_argument('--output',type=Path)
args=parser.parse_args();SNAP=args.snapshot.resolve();sys.path[:0]=[str(SNAP/'scripts'),str(SNAP/'src'),str(SNAP)]
from evaluate_library_qa import load_sources,retrieval_score,matches
from score_library_qa import score_selection
f=json.loads((args.fixture).read_text());sources=load_sources(f);cases={c['id']:c for c in f['cases']}
def assembly(case,records,answer,status):
 checks=[]
 for i,req in enumerate(case['requirements']):
  if i>=len(records):checks.append(False);continue
  r=records[i];e=r.get('evidence',[]);paths={x['path'] for x in e};expected={sources[k]['path'] for k in req['expected_sources']};text=' '.join(x['text'] for x in e)
  # Only selected full context displayed under this requirement receives content credit.
  present=all('> '+x['text'].replace('\n','\n> ') in answer for x in e)
  checks.append(paths==expected and present and all(matches(p,text) for p in req['answer_patterns']) and (bool(expected) or r['status']=='not_established'))
 return {'per_requirement':checks,'passed':status==200 and len(records)==len(case['requirements']) and all(checks)}
def precision(case,records):
 checks=[]
 for i,r in enumerate(records):
  if i>=len(case['requirements']):checks.append(False);continue
  req=case['requirements'][i];expected={sources[k]['path'] for k in req['expected_sources']}
  for c in r['source_checks']:
   if c['status']=='selected':checks.append(c['path'] in expected and any(matches(p,c['support_span']['text']) for p in req['answer_patterns']))
 return all(checks)
def metric(vals):
 vals=[v for v in vals if v is not None];return {'passed':sum(vals),'denominator':len(vals)}
res={'classification':'Separate evaluation subagent scoring frozen held-out fixture; same system family, not independent human acceptance. Precision relevance checks require manual confirmation; no abstractive synthesis claimed.','fixture_sha256':hashlib.sha256((args.fixture).read_bytes()).hexdigest(),'arms':{}}
for name in args.raw:
 p=ROOT/name;raw=json.loads(p.read_text());rows=[]
 for r in raw['records']:
  case=cases[r['id']];records=r['response'].get('requirement_records',[]);gold=r['oracle']['records'];sel=score_selection(case,records,sources);gs=score_selection(case,gold,sources);pr=precision(case,records);gp=precision(case,gold)
  rows.append({'id':r['id'],'repeat':r['repeat'],'category':case['category'],'retrieval':retrieval_score(case,r['retrieved'],sources),'selection':sel,'selection_precision':pr,'selection_passed':sel['passed'] and pr,'gold_selection':gs,'gold_selection_precision':gp,'gold_selection_passed':gs['passed'] and gp,'displayed_answer':assembly(case,records,r['response'].get('answer',''),r['http_status']),'gold_displayed_answer':assembly(case,gold,r['oracle']['answer'],200),'outcome':r['response'].get('outcome'),'abstractive_synthesis':False,'answer_characters':len(r['response'].get('answer','')),'seconds':r['seconds']})
 key=p.parent.name+'/'+p.stem
 review_path=args.review_dir/f'review-{p.parent.name}.json'
 reviews=json.loads(review_path.read_text())[p.stem]
 for row in rows:
  manual=reviews[row['id']][str(row['repeat'])];row['manual_review']=manual
  row['selection_passed']=row['selection_passed'] and manual['selection_precision']
  row['gold_selection_passed']=row['gold_selection_passed'] and manual['gold_selection_precision']
  row['displayed_answer']['passed']=row['displayed_answer']['passed'] and manual['correct_and_faithful'] and manual['attribution_correct'] and manual['selection_precision']
  row['gold_displayed_answer']['passed']=row['gold_displayed_answer']['passed'] and manual['gold_correct_and_faithful'] and manual['gold_attribution_correct'] and manual['gold_selection_precision']
 summary={'retrieval':metric(x['retrieval']['passed'] for x in rows),'pipeline_selection':metric(x['selection_passed'] for x in rows),'gold_selection':metric(x['gold_selection_passed'] for x in rows),'displayed_answer':metric(x['displayed_answer']['passed'] for x in rows),'gold_displayed_answer':metric(x['gold_displayed_answer']['passed'] for x in rows),'calls':raw['total_calls'],'answer_characters_median':statistics.median(x['answer_characters'] for x in rows)}
 res['arms'][key]={'summary':summary,'records':rows,'raw_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'review_sha256':hashlib.sha256(review_path.read_bytes()).hexdigest()}
if args.output:
 with args.output.open('x') as out:out.write(json.dumps(res,indent=2)+'\n')
else:print(json.dumps(res,indent=2))

#!/usr/bin/env python3
"""Disposable heading/page-aware passage retrieval prototype for M8."""
import argparse, hashlib, importlib.util, json, math, re, shutil, sqlite3, tempfile, time, urllib.request
from collections import Counter, defaultdict
from pathlib import Path

MODEL='all-minilm:l6-v2'
ENDPOINT='http://127.0.0.1:11435/api/embed'
MAX_BLOCK=900
SOURCE_LIMIT=8
PASSAGE_LIMIT=50
CONTEXT_LIMIT=4
CONTEXT_CHARS=6000
RRF_K=60
TOKEN=re.compile(r'[^\W_]+',re.UNICODE)
CHAPTER=re.compile(r'^(?:CHAPTER|Chapter)\s+[IVXLCDM0-9]+(?:\.\]|\.|\])?$',re.I)
NUMBERED=re.compile(r'^(\d+(?:\.\d+)*)\.\s+.+(?:¶)?$')
PAGE=re.compile(r'^\[page\s+\d+\]$',re.I)
API_HEADING=re.compile(r'^[A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)+\([^\n]*\)¶?$')


def norm(s): return ' '.join(s.casefold().split())

def is_structural_heading(text):
    line=' '.join(text.split()).strip()
    return bool(PAGE.fullmatch(line) or CHAPTER.fullmatch(line) or
        NUMBERED.fullmatch(line) or API_HEADING.fullmatch(line) or
        (line.endswith('¶') and len(line)<180))

def heading_level(text):
    line=' '.join(text.split()).strip()
    match=NUMBERED.fullmatch(line)
    if match:return len(match.group(1).split('.'))
    return 1

def split_long(text, limit=MAX_BLOCK):
    if len(text)<=limit:return [text]
    out=[]; cur=''
    for sentence in re.split(r'(?<=[.!?])\s+',text):
        if len(sentence)>limit:
            if cur:out.append(cur);cur=''
            out.extend(sentence[i:i+limit].strip() for i in range(0,len(sentence),limit))
        elif not cur:cur=sentence
        elif len(cur)+1+len(sentence)<=limit:cur+=' '+sentence
        else:out.append(cur);cur=sentence
    if cur:out.append(cur)
    return out

def section_passages(path, body):
    """Attach verbatim structural labels to each original passage for ranking/context."""
    text=body.replace('\r\n','\n').replace('\r','\n').strip()
    blocks=[b.strip() for b in re.split(r'\n\s*\n',text) if b.strip()]
    hierarchy=[]; passages=[]; page_label=None
    for block in blocks:
        clean=' '.join(block.split())
        if PAGE.fullmatch(clean):
            page_label=clean; hierarchy=[page_label]; continue
        if is_structural_heading(clean):
            numbered=NUMBERED.fullmatch(clean)
            if PAGE.fullmatch(clean):
                page_label=clean;hierarchy=[clean]
            elif CHAPTER.fullmatch(clean):
                hierarchy=[clean]
            elif numbered:
                parts=numbered.group(1).split('.')
                kept=[]
                for prior in hierarchy:
                    match=NUMBERED.fullmatch(prior)
                    if match and len(match.group(1).split('.')) < len(parts) and parts[:len(match.group(1).split('.'))] == match.group(1).split('.'):
                        kept.append(prior)
                hierarchy=([page_label] if page_label else [])+kept+[clean]
            else:
                hierarchy.append(clean)
            continue
        labels=tuple(hierarchy[-3:])
        for chunk in split_long(clean):
            section='\n'.join(labels)
            evidence='\n'.join((*labels,chunk)) if labels else chunk
            passages.append({'id':f'{path}\0{norm(section)}\0{norm(chunk)}','path':path,
                'text':chunk,'section':section,'rank_text':evidence,'evidence':evidence})
    return passages

def cosine(a,b):
    if len(a)!=len(b):raise ValueError('query/passage vector dimension mismatch')
    d=sum(x*y for x,y in zip(a,b)); an=math.sqrt(sum(x*x for x in a)); bn=math.sqrt(sum(x*x for x in b))
    return d/(an*bn) if an and bn else 0.0

def lexical_rank(passages, terms, forms=None):
    forms=forms or {t:{t} for t in terms}; df=Counter(); token_sets=[]
    for p in passages:
        ts={m.group().casefold() for m in TOKEN.finditer(p['rank_text'])};token_sets.append(ts)
        for t in terms:
            if ts & forms.get(t,{t}):df[t]+=1
    weights={t:math.log(1+(len(passages)+1)/(df[t]+1)) for t in terms}; out=[]
    for p,ts in zip(passages,token_sets):
        found=[t for t in terms if ts & forms.get(t,{t})]
        score=sum(weights[t] for t in found)
        if score>0:out.append((score,p))
    return [p for _,p in sorted(out,key=lambda z:(-z[0],z[1]['id']))]

def rrf(*rankings):
    scores=defaultdict(float); entries={}
    for ranklist in rankings:
        seen=set()
        for i,p in enumerate(ranklist,1):
            if p['id'] in seen:continue
            seen.add(p['id']);entries.setdefault(p['id'],p);scores[p['id']]+=1/(RRF_K+i)
    return [entries[k] for k in sorted(scores,key=lambda k:(-scores[k],k))]

def select_context(passages, qvec, terms, vectors, forms=None):
    if len(passages)!=len(vectors):raise ValueError('passage/vector count mismatch')
    if vectors and any(len(v)!=len(qvec) for v in vectors):raise ValueError('query/passage vector dimension mismatch')
    ps=[dict(p,vector=v) for p,v in zip(passages,vectors)]
    semantic=sorted(ps,key=lambda p:(-cosine(qvec,p['vector']),p['id']))
    lexical=lexical_rank(ps,terms,forms)
    sem_source={}; lex_source={}
    for i,p in enumerate(semantic,1):sem_source.setdefault(p['path'],i)
    for i,p in enumerate(lexical,1):lex_source.setdefault(p['path'],i)
    source_scores=defaultdict(float)
    for ranking in (sem_source,lex_source):
        for path,rank in ranking.items():source_scores[path]+=1/(RRF_K+rank)
    sources={p for p,_ in sorted(source_scores.items(),key=lambda x:(-x[1],x[0]))[:SOURCE_LIMIT]}
    shortlisted=[p for p in ps if p['path'] in sources]
    semantic_short=sorted(shortlisted,key=lambda p:(-cosine(qvec,p['vector']),p['id']))[:PASSAGE_LIMIT]
    lexical_short=lexical_rank(shortlisted,terms,forms)[:PASSAGE_LIMIT]
    fused=rrf(lexical_short,semantic_short)
    result=[]; used=0
    for p in fused:
        n=len(p['evidence'])+(2 if result else 0)
        if used+n>CONTEXT_CHARS:continue
        result.append(p);used+=n
        if len(result)>=CONTEXT_LIMIT:break
    return result

def embed(texts):
    req=urllib.request.Request(ENDPOINT,data=json.dumps({'model':MODEL,'input':texts}).encode(),headers={'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=300) as response:
        if response.geturl()!=ENDPOINT:raise RuntimeError('embedding endpoint redirected')
        payload=json.loads(response.read())
    vectors=payload.get('embeddings')
    if not isinstance(vectors,list) or len(vectors)!=len(texts):raise RuntimeError('invalid embedding response')
    return [[float(v) for v in row] for row in vectors]

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--repository',type=Path,required=True);ap.add_argument('--catalog',type=Path,required=True);ap.add_argument('--holdout',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    hold=json.loads(args.holdout.read_text())
    if hold.get('status')!='frozen_after_user_review' or hold.get('scoring_performed') is not False or hold.get('user_review_decision')!='accept_all_12':raise SystemExit('holdout must be user-accepted, frozen, and unscored')
    candidate_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if hold.get('candidate_sha256')!=candidate_hash:raise SystemExit('candidate hash mismatch')
    with tempfile.TemporaryDirectory(prefix='m8-structural-context-') as tmp:
        db=Path(tmp)/'catalog.sqlite';shutil.copy2(args.catalog,db);catalog_hash=hashlib.sha256(args.catalog.read_bytes()).hexdigest()
        if hashlib.sha256(db.read_bytes()).hexdigest()!=catalog_hash:raise RuntimeError('catalog copy mismatch')
        spec=importlib.util.spec_from_file_location('eval_ai',args.repository/'scripts/ai.py');ai=importlib.util.module_from_spec(spec);spec.loader.exec_module(ai)
        con=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
        try:rows=con.execute("SELECT path,body FROM files WHERE parse_status='indexed' AND COALESCE(duplicate_of,0)=0 ORDER BY path").fetchall()
        finally:con.close()
        passages=[]
        for path,body in rows:passages.extend(section_passages(path,body))
        begin=time.perf_counter();vectors=[]
        for i in range(0,len(passages),48):vectors.extend(embed([p['rank_text'] for p in passages[i:i+48]]))
        embed_seconds=round(time.perf_counter()-begin,3); outcomes=[]
        cases=hold['answerable_cases']+hold['unsupported_controls']
        for start in range(0,len(cases),24):
            batch=cases[start:start+24];qvecs=embed([x['question'] for x in batch])
            for case,qvec in zip(batch,qvecs):
                terms=ai.query_terms(case['question']);forms={t:set(ai.retrieval_forms(t)) for t in terms}
                chosen=select_context(passages,qvec,terms,vectors,forms);text='\n\n'.join(x['evidence'] for x in chosen)
                source=case.get('source',case.get('related_source'));anchor=case.get('anchor','')
                outcomes.append({'id':case['id'],'source_in_context':any(x['path']==source for x in chosen),'exact_anchor_in_context':bool(anchor and norm(anchor) in norm(text))})
        args.output.write_text(json.dumps({'holdout_sha256':hashlib.sha256(args.holdout.read_bytes()).hexdigest(),'candidate_sha256':candidate_hash,'catalog_sha256':catalog_hash,'embedder':MODEL,'passages':len(passages),'embedding_seconds_m5':embed_seconds,'algorithm':{'structure':'verbatim page/chapter/numbered/API headings attached to the following paragraph; ranking includes labels; context emits original labels and passage','source_union':'independent semantic and IDF lexical source ranks','passage_fusion':'RRF k=60','source_limit':SOURCE_LIMIT,'passage_candidate_limit':PASSAGE_LIMIT,'context_passages':CONTEXT_LIMIT,'max_context_chars':CONTEXT_CHARS},'outcomes':outcomes,'answers_generated':0},indent=2)+'\n')
if __name__=='__main__':main()

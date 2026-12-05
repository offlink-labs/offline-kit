#!/usr/bin/env python3
"""Disposable hybrid retrieval candidate for a reviewed M8 holdout.

Candidate design: independently shortlist sources by semantic and lexical
signals, take their union, then fuse semantic and lexical passage rankings
inside that union. No per-question aliases or source-specific rules.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import math
import re
import shutil
import sqlite3
import tempfile
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

MODEL = 'all-minilm:l6-v2'
ENDPOINT = 'http://127.0.0.1:11435/api/embed'
MAX_BLOCK = 900
SOURCE_LIMIT = 8
PASSAGE_LIMIT = 50
CONTEXT_LIMIT = 4
CONTEXT_CHARS = 6000
RRF_K = 60
TOKEN = re.compile(r'[^\W_]+', re.UNICODE)


def normalize(text: str) -> str:
    return ' '.join(text.casefold().split())


def cosine(a, b):
    dot = sum(x*y for x, y in zip(a, b))
    an = math.sqrt(sum(x*x for x in a))
    bn = math.sqrt(sum(x*x for x in b))
    return dot / (an*bn) if an and bn else 0.0


def source_blocks(body, max_chars=MAX_BLOCK):
    text = body.replace('\r\n','\n').replace('\r','\n').strip()
    if not text:
        return []
    blocks=[]
    page_parts=re.split(r'(?=^\[page \d+\]\s*$)', text, flags=re.M)
    for page in page_parts:
        for part in (p.strip() for p in re.split(r'\n\s*\n',page) if p.strip()):
            if len(part) <= max_chars:
                blocks.append(part); continue
            sentences=re.split(r'(?<=[.!?])\s+',part)
            cur=''
            for sentence in sentences:
                if len(sentence)>max_chars:
                    if cur: blocks.append(cur); cur=''
                    blocks.extend(sentence[i:i+max_chars].strip() for i in range(0,len(sentence),max_chars))
                elif not cur: cur=sentence
                elif len(cur)+1+len(sentence)<=max_chars: cur+=' '+sentence
                else: blocks.append(cur); cur=sentence
            if cur: blocks.append(cur)
    return blocks


def lexical_passage_scores(passages, query_terms, forms_by_term=None):
    """IDF-weighted unique-term coverage plus a small proximity tie-break."""
    forms_by_term = forms_by_term or {t:{t} for t in query_terms}
    doc_freq=Counter()
    tokenized=[]
    for item in passages:
        terms={m.group().casefold() for m in TOKEN.finditer(item['text'])}
        tokenized.append(terms)
        for qterm in query_terms:
            if terms & forms_by_term.get(qterm,{qterm}): doc_freq[qterm]+=1
    n=max(1,len(passages))
    weights={t:math.log(1+(n+1)/(doc_freq[t]+1)) for t in query_terms}
    scored=[]
    for item, terms in zip(passages,tokenized):
        matched=[t for t in query_terms if terms & forms_by_term.get(t,{t})]
        score=sum(weights[t] for t in matched)
        # When coverage ties, favor passages where matching tokens cluster.
        if matched:
            starts=[]
            wordlist=[m.group().casefold() for m in TOKEN.finditer(item['text'])]
            for i,word in enumerate(wordlist):
                if any(word in forms_by_term.get(t,{t}) for t in matched): starts.append(i)
            proximity=(len(matched)/max(1,max(starts)-min(starts)+1)) if starts else 0
            score += 0.05*proximity
        if score > 0:
            scored.append((score,item))
    return [item for _,item in sorted(scored,key=lambda pair:(-pair[0],pair[1]['id']))]


def rrf(*rankings, k=RRF_K):
    scores=defaultdict(float); entries={}
    for ranking in rankings:
        seen=set()
        for rank,item in enumerate(ranking,1):
            key=item['id']
            if key in seen: continue
            seen.add(key); entries.setdefault(key,item)
            scores[key]+=1/(k+rank)
    return [entries[key] for key in sorted(scores,key=lambda key:(-scores[key],key))]


def hybrid_retrieve(passages, qvec, query_terms, vectors, forms_by_term=None,
                    source_limit=SOURCE_LIMIT, passage_limit=PASSAGE_LIMIT,
                    context_limit=CONTEXT_LIMIT, max_chars=CONTEXT_CHARS):
    """Return a bounded context from independently recalled source candidates."""
    if len(passages)!=len(vectors): raise ValueError('passage/vector count mismatch')
    if vectors and any(len(vec)!=len(qvec) for vec in vectors): raise ValueError('query/passage vector dimension mismatch')
    with_vectors=[dict(item,vector=vec) for item,vec in zip(passages,vectors)]
    semantic_passages=sorted(with_vectors,key=lambda x:(-cosine(qvec,x['vector']),x['id']))[:passage_limit]
    lexical_all=lexical_passage_scores(with_vectors,query_terms,forms_by_term)
    lexical_passages=lexical_all[:passage_limit]

    sem_source={}
    for rank,item in enumerate(sorted(with_vectors,key=lambda x:(-cosine(qvec,x['vector']),x['id'])),1):
        sem_source.setdefault(item['path'],rank)
    lex_source={}
    for rank,item in enumerate(lexical_all,1): lex_source.setdefault(item['path'],rank)
    source_scores=defaultdict(float)
    for ranking in (sem_source,lex_source):
        for path,rank in ranking.items():
            source_scores[path]+=1/(RRF_K+rank)
    selected_sources={p for p,_ in sorted(source_scores.items(),key=lambda x:(-x[1],x[0]))[:source_limit]}
    sem=[item for item in semantic_passages if item['path'] in selected_sources]
    lex=[item for item in lexical_passages if item['path'] in selected_sources]
    fused=rrf(lex,sem)[:passage_limit]
    context=[]; used=0
    for item in fused:
        add=len(item['text'])+(2 if context else 0)
        if used+add>max_chars: continue
        context.append(item); used+=add
        if len(context)>=context_limit: break
    return {'sources':selected_sources,'context':context,'semantic':sem,'lexical':lex}


def tokenize_query(ai, question):
    terms=ai.query_terms(question)
    forms={}
    for term in terms:
        try: forms[term]=set(ai.retrieval_forms(term))
        except Exception: forms[term]={term}
    return terms,forms


def embed(texts):
    request=urllib.request.Request(ENDPOINT,data=json.dumps({'model':MODEL,'input':texts}).encode(),
        headers={'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(request,timeout=300) as response:
        if response.geturl()!=ENDPOINT: raise RuntimeError('embedding endpoint redirected')
        payload=json.loads(response.read())
    vectors=payload.get('embeddings')
    if not isinstance(vectors,list) or len(vectors)!=len(texts): raise RuntimeError('invalid embedding response')
    return [[float(v) for v in row] for row in vectors]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--repository',type=Path,required=True)
    ap.add_argument('--catalog',type=Path,required=True)
    ap.add_argument('--holdout',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    hold=json.loads(args.holdout.read_text())
    if hold.get('status')!='frozen_after_user_review' or hold.get('scoring_performed') is not False:
        raise SystemExit('holdout must be frozen after user review and unscored')
    candidate_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if hold.get('candidate_sha256')!=candidate_hash:
        raise SystemExit('holdout candidate hash mismatch')
    if hold.get('user_review_decision')!='accept_all_12':
        raise SystemExit('all references must be user accepted before scoring')
    with tempfile.TemporaryDirectory(prefix='m8-hybrid-src-') as tmp:
        db=Path(tmp)/'catalog.sqlite'; shutil.copy2(args.catalog,db)
        catalog_hash=hashlib.sha256(args.catalog.read_bytes()).hexdigest()
        if hashlib.sha256(db.read_bytes()).hexdigest()!=catalog_hash: raise RuntimeError('catalog copy mismatch')
        spec=importlib.util.spec_from_file_location('eval_ai',args.repository/'scripts/ai.py')
        ai=importlib.util.module_from_spec(spec); spec.loader.exec_module(ai)
        con=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
        try: rows=con.execute("SELECT path,body FROM files WHERE parse_status='indexed' AND COALESCE(duplicate_of,0)=0 ORDER BY path").fetchall()
        finally: con.close()
        passages=[]
        for path,body in rows:
            for ordinal,text in enumerate(source_blocks(body)):
                passages.append({'id':f'{path}\0{normalize(text)}','path':path,'text':text})
        t=time.perf_counter(); vectors=[]
        for i in range(0,len(passages),48): vectors.extend(embed([x['text'] for x in passages[i:i+48]]))
        embed_seconds=round(time.perf_counter()-t,3)
        outcomes=[]
        for case in hold['answerable_cases']+hold['unsupported_controls']:
            qvec=embed([case['question']])[0]
            terms,forms=tokenize_query(ai,case['question'])
            result=hybrid_retrieve(passages,qvec,terms,vectors,forms)
            context='\n\n'.join(x['text'] for x in result['context'])
            anchor=case.get('anchor','')
            source=case.get('source',case.get('related_source'))
            outcomes.append({'id':case['id'],'source_in_context':any(x['path']==source for x in result['context']),
                'exact_anchor_in_context':bool(anchor and normalize(anchor) in normalize(context)),
                'route':'independent_lexical_semantic_source_union'})
        args.output.write_text(json.dumps({'holdout_sha256':hashlib.sha256(args.holdout.read_bytes()).hexdigest(),
            'catalog_sha256':catalog_hash,'candidate_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'embedder':MODEL,'passages':len(passages),'embedding_seconds_m5':embed_seconds,
            'algorithm':{'source_limit':SOURCE_LIMIT,'passage_limit':PASSAGE_LIMIT,'context_passages':CONTEXT_LIMIT,'max_context_chars':CONTEXT_CHARS,'source_union':['IDF lexical','semantic'],'passage_fusion':'RRF'},
            'outcomes':outcomes,'answers_generated':0},indent=2)+'\n')

if __name__=='__main__': main()

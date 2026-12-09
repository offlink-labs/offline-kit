#!/usr/bin/env python3
"""Frozen layered QA evaluation on allowlisted library sources and labeled controls.

Production retrieval/answering is exercised without modification. Gold scoring is
separate; source IDs alone never establish answer quality. Raw outputs stay local.
"""
import argparse,copy,hashlib,io,json,re,shutil,sqlite3,sys,tempfile,time
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts import ai
from offline_kit import web
from offline_kit.ui_memory import UIMemory
from fastapi.testclient import TestClient

MODELS={'candidate':'qwen3:4b-instruct-2507-q4_K_M','default':'gemma3:1b'}
def sha(data):return hashlib.sha256(data).hexdigest()
def norm(text):return re.sub(r'\s+',' ',text).strip()
def matches(pattern,text):return bool(re.search(pattern,norm(text),re.I))

def load_sources(fixture):
    sources={}
    with sqlite3.connect('file:'+str(ROOT/'index/catalog.sqlite')+'?mode=ro',uri=True) as con:
        con.row_factory=sqlite3.Row
        for key,source in fixture['sources'].items():
            path=Path(source['path'])
            if path.is_absolute() or '..' in path.parts:raise ValueError('Unsafe source path')
            if source['origin']=='existing_library':
                actual=ROOT/path
                if any(p.is_symlink() for p in [actual,*actual.parents] if p!=ROOT.parent):raise ValueError('Symlinked source refused')
                data=actual.read_bytes()
                row=con.execute('SELECT * FROM files WHERE path=?',(str(path),)).fetchone()
                if not row:raise ValueError('Required source is not indexed: '+key)
                body=row['body']
                if row['sha256']!=source['file_sha256']:raise ValueError('Index source identity changed: '+key)
            else:data=source['body'].encode();body=source['body']
            if sha(data)!=source['file_sha256'] or sha(body.encode())!=source['body_sha256']:raise ValueError('Frozen source changed: '+key)
            sources[key]={**source,'bytes':data,'text':body}
    for spec in fixture['oracle_spans'].values():
        text=sources[spec['source']]['text'][spec['start']:spec['end']]
        if sha(text.encode())!=spec['sha256']:raise ValueError('Gold span changed')
    return sources

def populate(root,sources):
    for folder in ('scripts','config','index'):(root/folder).mkdir()
    for name in ('scripts/ai.py','config/ai.json'):shutil.copyfile(ROOT/name,root/name)
    with sqlite3.connect(root/'index/catalog.sqlite') as con:
        con.executescript('''CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,body TEXT,kind TEXT,
            source_url TEXT,source_version TEXT,license TEXT,indexed_at REAL,parse_status TEXT,duplicate_of INTEGER,
            sha256 TEXT,source_id TEXT,source_verified_at REAL,last_verified REAL);
            CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);''')
        for i,(key,s) in enumerate(sources.items(),1):
            path=root/s['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(s['bytes'])
            con.execute('INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (i,s['path'],path.name,s['text'],'knowledge',None,s.get('source_version'),s.get('license'),s.get('indexed_at',time.time()),'indexed',None,s['file_sha256'],None,None,None))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(i,path.name,s['path'],s['text']))
    return {key:i for i,key in enumerate(sources,1)}

def gold_passages(case,fixture,sources):
    passages=[]
    for i,requirement in enumerate(case['requirements'],1):
        for name in requirement['oracle_spans']:
            span=fixture['oracle_spans'][name];s=sources[span['source']]
            text=s['text'][span['start']:span['end']].replace('\r\n','\n')
            existing=next((p for p in passages if p['path']==s['path'] and p['excerpt']==text),None)
            if existing:existing['requirement_ids'].append(f'r{i}')
            else:passages.append({'path':s['path'],'citation':s['path'],'excerpt':text,'source_sha256':s['file_sha256'],'requirement_ids':[f'r{i}']})
    return passages

def retrieval_score(case,passages,sources):
    checks=[]
    for req in case['requirements']:
        if not req['facts']:checks.append({'applicable':False});continue
        paths={sources[k]['path'] for k in req['expected_sources']}
        available={p['path'] for p in passages}
        text=' '.join(p['excerpt'] for p in passages if p['path'] in paths)
        hits=[matches(pattern,text) for pattern in req['facts']]
        checks.append({'applicable':True,'required_sources_present':paths<=available,'fact_hits':hits,'passed':paths<=available and all(hits)})
    eligible=[c for c in checks if c['applicable']]
    return {'requirements':checks,'passed':all(c['passed'] for c in eligible) if eligible else None}

def selection_score(case,records,sources):
    checks=[]
    for i,req in enumerate(case['requirements']):
        if i>=len(records):checks.append({'passed':False,'reason':'missing_requirement_record'});continue
        record=records[i];expected={sources[k]['path'] for k in req['expected_sources']}
        actual={e['path'] for e in record['evidence']}
        text=' '.join(c.get('support_span',{}).get('text','') for c in record['source_checks'] if c['status']=='selected')
        identity=all(e['text'].replace('\r\n','\n') in sources[next(k for k,s in sources.items() if s['path']==e['path'])]['text'].replace('\r\n','\n') and sha(e['text'].encode())==e['excerpt_sha256'] for e in record['evidence'])
        hits=[matches(p,text) for p in req['answer_patterns']]
        checks.append({'expected_sources':sorted(expected),'selected_sources':sorted(actual),'span_fact_hits':hits,'identity':identity,'status':record['status'],
                       'passed':actual==expected and identity and all(hits) and record['status'] not in ('error','budget_limited')})
    return {'requirements':checks,'passed':len(records)==len(case['requirements']) and all(c['passed'] for c in checks)}

def answer_score(case,response,http_status):
    text=response.get('answer','');clarify=response.get('outcome')=='needs_clarification'
    if case.get('expected_action')=='clarify':return {'fact_coverage':None,'appropriate_response':clarify,'automatic_passed':clarify,'manual_review':'pending'}
    patterns=[p for r in case['requirements'] for p in r['answer_patterns']]
    hits=[matches(p,text) for p in patterns]
    gaps=any(not r['expected_sources'] for r in case['requirements'])
    missing=matches(r'not (?:stated|specified|provided|established|mentioned)|no (?:supporting|matching)|cannot|unable|does not (?:specify|provide|state)|not.*(?:find|available)',text+' '+str(response.get('detail','')))
    appropriate=(not clarify and (http_status==200 or not patterns and missing) and (not gaps or missing))
    return {'fact_hits':hits,'fact_coverage':sum(hits)/len(hits) if hits else None,'gap_signal':missing if gaps else None,
            'appropriate_response':appropriate,'answer_characters':len(text),'automatic_passed':all(hits) and appropriate,'manual_review':'pending'}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm',choices=list(MODELS),required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--suite',choices=['known','fresh','confirmation'],default='fresh');parser.add_argument('--preflight',action='store_true');args=parser.parse_args()
    if args.output.exists() or args.output.with_suffix('.partial.json').exists():parser.error('Preserve existing evidence')
    plan=json.loads((ROOT/'docs/evidence/conv/retrieval-repair/plan.json').read_text())
    for name,digest in plan['frozen_hashes'].items():
        if sha((ROOT/name).read_bytes())!=digest:parser.error('Frozen input changed: '+name)
    fixture=json.loads((ROOT/plan['fixtures'][args.suite]).read_text());sources=load_sources(fixture)
    if args.preflight:
        print(json.dumps({'sources':len(sources),'cases':len(fixture['cases']),'hashes':'verified'}));return
    original=ai.request.build_opener(ai._NoRedirect()).open
    with original('http://127.0.0.1:11435/api/tags',timeout=5) as response:installed=json.load(response)['models']
    model=MODELS[args.arm]
    if not any(m['name']==model and m['digest']==plan['model_digests'][model] for m in installed):parser.error('Installed model mismatch; no downloads')
    calls=[]
    def capture(req,timeout=90):
        payload=json.loads(req.data)
        assert req.full_url=='http://127.0.0.1:11435/api/generate' and payload['model']==model
        assert payload['options']=={'num_predict':256,'num_ctx':2048}
        if len(calls)>=plan['call_caps'][args.arm]:raise RuntimeError('Evaluation call cap reached')
        event={'prompt_sha256':sha(req.data)};calls.append(event)
        with original(req,timeout=timeout) as response:raw=response.read()
        result=json.loads(raw);event.update({k:result.get(k) for k in ('done','done_reason','prompt_eval_count','eval_count','total_duration')})
        return io.BytesIO(raw)
    report={'arm':args.arm,'model':model,'records':[],'source_manifest':fixture['sources'],'classification':plan['independence']}
    for repeat in range(2):
        for case in fixture['cases']:
            with tempfile.TemporaryDirectory(prefix='library-qa-') as directory:
                root=Path(directory);ids=populate(root,sources);config=ai.load_config();config['rag']['default_model']=model
                (root/'config/ai.json').write_text(json.dumps(config));memory=UIMemory(root);memory.update_settings(auto_save=False)
                retrieved=[];original_answer=web.local_answer
                def observed_answer(*a,**kw):
                    try:return original_answer(*a,**kw)
                    finally:retrieved.extend(copy.deepcopy(kw.get('evidence_sink',[])))
                class Opener:open=staticmethod(capture)
                before=len(calls);context=None;history=[];start=time.monotonic()
                with mock.patch('urllib.request.build_opener',return_value=Opener()),mock.patch.object(web,'local_answer',side_effect=observed_answer):
                    with TestClient(web.create_app(root,login_password='fixture-only',model_list_probe=lambda:[model]),base_url='http://127.0.0.1',headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='}) as client:
                        token=client.get('/api/session').json()['csrf_token']
                        for q in [*case.get('history',[]),case['question']]:
                            retrieved.clear()
                            response=client.post('/api/chat',headers={'Origin':'http://127.0.0.1','X-CSRF-Token':token},json={
                                'prompt':q,'model':model,'scope':{'file_ids':[ids[k] for k in case['sources']]},
                                'requirement_mode':args.arm=='candidate',**({'session_context':context} if context else {})})
                            data=response.json();context=data.get('context',context);history.append({'question':q,'status':response.status_code,'response':data})
                row={'id':case['id'],'category':case['category'],'source_class':'library' if all(sources[k]['origin']=='existing_library' for k in case['sources']) else 'control','repeat':repeat+1,
                     'history':history,'response':data,'http_status':response.status_code,'retrieved':retrieved,'seconds':round(time.monotonic()-start,3),
                     'pipeline_calls':len(calls)-before,'retrieval':retrieval_score(case,retrieved,sources),'answer':answer_score(case,data,response.status_code),
                     'pipeline_selection':selection_score(case,data.get('requirement_records',[]),sources) if args.arm=='candidate' and case['requirements'] else None,
                     'saved_conversations':len(memory.list_conversations())}
                if case['requirements']:
                    oracle_config=copy.deepcopy(config);oracle_config['rag']['requirement_records']=True;before=len(calls)
                    value=ai.generate_answer(case.get('oracle_question',case['question']),gold_passages(case,fixture,sources),model,oracle_config,capture)
                    records=getattr(value,'requirement_records',[])
                    row['oracle']={'records':records,'answer':str(value),'calls':len(calls)-before,'selection':selection_score(case,records,sources)}
                report['records'].append(row);report['total_calls']=len(calls)
                args.output.parent.mkdir(parents=True,exist_ok=True);args.output.with_suffix('.partial.json').write_text(json.dumps(report,indent=2)+'\n')
                print(json.dumps({'arm':args.arm,'case':case['id'],'repeat':repeat+1,'retrieval':row['retrieval']['passed'],'oracle_selection':row.get('oracle',{}).get('selection',{}).get('passed'),'answer_auto':row['answer']['automatic_passed']}),flush=True)
    report['model_calls']=calls;args.output.write_text(json.dumps(report,indent=2)+'\n');args.output.with_suffix('.partial.json').unlink()

if __name__=='__main__':main()

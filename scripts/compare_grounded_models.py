#!/usr/bin/env python3
"""Compare installed models with identical retrieval, evidence and answer modes.

Only disposable catalogs are written. No downloads, app configuration edits or
promotion. Target-device measurements must be explicitly requested and gated.
"""
import argparse, copy, hashlib, io, json, subprocess, tempfile, threading, time
from pathlib import Path
from unittest import mock
from evaluate_library_qa import ROOT, ai, web, UIMemory, TestClient, load_sources, populate, gold_passages, retrieval_score
from score_library_qa import score_selection
import m8_trial

MODELS={'candidate':'qwen3:4b-instruct-2507-q4_K_M','default':'gemma3:1b'}


def target_hardware(chip, memory):
    return chip=='Apple M1' and memory==8*1024**3


def verify_plan(plan):
    for name,digest in plan['frozen_hashes'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Frozen input changed: '+name)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path,required=True);p.add_argument('--arm',choices=MODELS,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--require-m1',action='store_true')
    p.add_argument('--confirm-offline',action='store_true');p.add_argument('--preflight',action='store_true')
    a=p.parse_args();partial=a.output.with_suffix('.partial.json')
    if a.output.exists() or partial.exists():p.error('Preserve existing evidence')
    plan=json.loads(a.plan.read_text());verify_plan(plan)
    assembly=plan.get('answer_assembly','excerpts')
    if assembly not in ('excerpts','grounded_spans'):p.error('Unknown answer assembly')
    chip=subprocess.check_output(['/usr/sbin/sysctl','-n','machdep.cpu.brand_string'],text=True).strip()
    memory=int(subprocess.check_output(['/usr/sbin/sysctl','-n','hw.memsize'],text=True))
    target=target_hardware(chip,memory)
    if a.require_m1 and not target:p.error('Actual Apple M1 with 8 GiB required; no inference started')
    if a.require_m1 and not a.confirm_offline:p.error('Disconnect external networking and attest with --confirm-offline')
    fixture=json.loads((ROOT/plan['fixture']).read_text());sources=load_sources(fixture)
    if a.preflight:
        print(json.dumps({'cases':len(fixture['cases']),'hashes':'verified','target_hardware':target}));return
    original=ai.request.build_opener(ai._NoRedirect()).open
    with original('http://127.0.0.1:11435/api/tags',timeout=5) as r:installed=json.load(r)['models']
    assert all(any(m['name']==model and m['digest']==plan['model_digests'][model] for m in installed) for model in MODELS.values())
    # Bound cold-start comparison to these installed models; no persistent setting.
    for model in MODELS.values():
        req=ai.request.Request('http://127.0.0.1:11435/api/generate',data=json.dumps({'model':model,'keep_alive':0}).encode(),headers={'Content-Type':'application/json'})
        with original(req,timeout=30) as r:r.read()
    model=MODELS[a.arm];calls=[];samples=[];errors=[];stop=threading.Event()
    def sample():
        try:samples.append(m8_trial.sample())
        except Exception as exc:errors.append(type(exc).__name__)
    def sample_loop():
        while not stop.wait(1):sample()
    def capture(req,timeout=90):
        payload=json.loads(req.data)
        assert req.full_url=='http://127.0.0.1:11435/api/generate' and payload['model']==model
        assert payload['options']=={'num_predict':256,'num_ctx':2048}
        if len(calls)>=plan['call_cap_per_arm']:raise RuntimeError('Frozen inference call cap reached')
        event={'prompt_sha256':hashlib.sha256(payload['prompt'].encode()).hexdigest()};calls.append(event)
        start=time.monotonic()
        with original(req,timeout=timeout) as r:data=r.read()
        value=json.loads(data);event.update({k:value.get(k) for k in ('done','done_reason','prompt_eval_count','eval_count','total_duration','load_duration')})
        event['seconds']=round(time.monotonic()-start,4);event['response']=value.get('response')
        return io.BytesIO(data)
    report={'arm':a.arm,'model':model,'pipeline':'requirement_records','records':[],
            'answer_assembly':assembly,
            'host':{'chip':chip,'ram_bytes':memory,'target_m1':target},'offline_attested':a.confirm_offline,
            'acceptance':'not automatic; quality, sustained UI, recovery and frozen resource ceilings required'}
    sample();thread=threading.Thread(target=sample_loop,daemon=True);thread.start()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    try:
        for repeat in (1,2):
            for case in fixture['cases']:
                with tempfile.TemporaryDirectory(prefix='paired-grounded-') as directory:
                    root=Path(directory);ids=populate(root,sources);config=ai.load_config();config['rag']['default_model']=model
                    config['rag']['evidence_selection']=plan.get('evidence_selection', 'quote')
                    config['rag']['answer_assembly']=assembly
                    (root/'config/ai.json').write_text(json.dumps(config));memory_store=UIMemory(root);memory_store.update_settings(auto_save=False)
                    retrieved=[];original_answer=web.local_answer
                    def observed(*args,**kw):
                        try:return original_answer(*args,**kw)
                        finally:retrieved.extend(copy.deepcopy(kw.get('evidence_sink',[])))
                    class Opener:open=staticmethod(capture)
                    before=len(calls);start=time.monotonic();context=None
                    with mock.patch('urllib.request.build_opener',return_value=Opener()),mock.patch.object(web,'local_answer',side_effect=observed):
                        with TestClient(web.create_app(root,login_password='fixture-only',model_list_probe=lambda:[model]),base_url='http://127.0.0.1',headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='}) as client:
                            token=client.get('/api/session').json()['csrf_token']
                            for question in [*case.get('history',[]),case['question']]:
                                retrieved.clear()
                                response=client.post('/api/chat',headers={'Origin':'http://127.0.0.1','X-CSRF-Token':token},json={
                                    'prompt':question,'model':model,'scope':{'file_ids':[ids[k] for k in case['sources']]},'requirement_mode':True,
                                    **({'session_context':context} if context else {})})
                                data=response.json();context=data.get('context',context)
                    row={'id':case['id'],'repeat':repeat,'split':case['split'],'category':case['category'],
                         'response':data,'http_status':response.status_code,'retrieved':retrieved,
                         'seconds':round(time.monotonic()-start,4),'pipeline_calls':len(calls)-before,
                         'retrieval':retrieval_score(case,retrieved,sources),'saved_conversations':len(memory_store.list_conversations())}
                    if case['requirements']:
                        config['rag']['requirement_records']=True;before=len(calls)
                        value=ai.generate_answer(case.get('oracle_question',case['question']),gold_passages(case,fixture,sources),model,config,capture)
                        records=getattr(value,'requirement_records',[])
                        row['oracle']={'records':records,'answer':str(value),'outcome':value.outcome,'calls':len(calls)-before,'selection':score_selection(case,records,sources)}
                    report['records'].append(row);report['total_calls']=len(calls)
                    partial.write_text(json.dumps(report,indent=2)+'\n')
                    print(json.dumps({'arm':a.arm,'id':case['id'],'repeat':repeat,'retrieval':row['retrieval']['passed'],'outcome':data.get('outcome')}),flush=True)
    finally:
        stop.set();thread.join(timeout=15);sample()
        report['resources']={'sampling':'one second, best effort; includes other visible Ollama processes and system workload','samples':samples,'errors':errors,'summary':m8_trial.summarize(samples)}
        report['model_calls']=calls
        partial.write_text(json.dumps(report,indent=2)+'\n')
    verify_plan(plan)
    a.output.write_text(json.dumps(report,indent=2)+'\n');partial.unlink()

if __name__=='__main__':main()

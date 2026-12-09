#!/usr/bin/env python3
"""Isolated, explicitly invoked CONV model/sampling comparison.

Uses frozen supplied evidence and installed models only. Overrides exist solely
in outgoing evaluation requests, never in app configuration or saved settings.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import time
from urllib import request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import ai

ARMS = [('gemma_default','gemma3:1b',{}),
        ('gemma_deterministic','gemma3:1b',{'temperature':0,'seed':0}),
        ('qwen_default','qwen3:4b-instruct-2507-q4_K_M',{}),
        ('qwen_deterministic','qwen3:4b-instruct-2507-q4_K_M',{'temperature':0,'seed':0})]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_case(case, model, overrides, config):
    trace = {}
    def infer(req, timeout=90):
        if req.full_url != 'http://127.0.0.1:11435/api/generate':
            raise ValueError('Only local inference is permitted')
        payload = json.loads(req.data)
        if payload['options'] != {'num_predict':256,'num_ctx':2048}:
            raise ValueError('Unexpected runtime budget')
        trace['prompt_sha256'] = hashlib.sha256(payload['prompt'].encode()).hexdigest()
        payload['model'] = model
        payload['options'].update(overrides)
        trace['options'] = payload['options']
        outgoing = request.Request(req.full_url, data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
        with ai._local_urlopen(outgoing, timeout=timeout) as response:
            raw = response.read()
        result = json.loads(raw)
        trace.update({key:result.get(key) for key in ['done','done_reason','prompt_eval_count','eval_count','load_duration','total_duration','eval_duration']})
        return io.BytesIO(raw)
    start = time.monotonic()
    row = {'id':case['id']}
    try:
        row['answer'] = ai.generate_answer(case['question'], case['passages'], model, config, infer)
    except Exception as exc:
        row['error'] = f'{type(exc).__name__}: {exc}'
    row.update(seconds=round(time.monotonic()-start,3),trace=trace,review='pending')
    return row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args=parser.parse_args()
    if args.output.exists() or args.output.with_suffix('.partial.json').exists():
        parser.error('Preserve existing output; choose a new path')
    plan=json.loads(args.plan.read_text())
    for path,expected in plan['files'].items():
        if digest(ROOT/path)!=expected:parser.error(f'Frozen input changed: {path}')
    if digest(args.cases)!=plan['cases_sha256']:parser.error('Frozen cases changed')
    config=ai.load_config()
    if (config['rag']['max_num_ctx'],config['rag']['max_tokens'])!=(2048,256):parser.error('Unexpected budget')
    tags=json.load(ai._local_urlopen('http://127.0.0.1:11435/api/tags',timeout=10))
    installed={x['name']:x['digest'] for x in tags['models']}
    if any(installed.get(name)!=value for name,value in plan['model_digests'].items()):parser.error('Installed model identity differs')
    cases=json.loads(args.cases.read_text())
    report={'plan_sha256':digest(args.plan),'cases_sha256':digest(args.cases),'records':[]}
    for arm,model,options in ARMS:
        for repeat in (1,2):
            for case in cases:
                row=run_case(case,model,options,config)
                row.update(arm=arm,repeat=repeat)
                report['records'].append(row)
                args.output.with_suffix('.partial.json').write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps({'arm':arm,'repeat':repeat,'cases':len(cases),'errors':sum('error' in x for x in report['records'] if x['arm']==arm and x['repeat']==repeat)}),flush=True)
    report['frozen_inputs_unchanged']=all(digest(ROOT/path)==expected for path,expected in plan['files'].items())
    args.output.with_suffix('.partial.json').write_text(json.dumps(report,indent=2)+'\n')
    args.output.with_suffix('.partial.json').rename(args.output)


if __name__=='__main__':
    main()

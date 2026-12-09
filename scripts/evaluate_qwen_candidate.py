#!/usr/bin/env python3
"""Run a frozen Qwen candidate without changing app defaults or live catalogs."""
import argparse,copy,hashlib,json,subprocess,sys
from pathlib import Path
from unittest import mock
from urllib import request
import evaluate_semantic_selection as evaluator
import m8_trial
ROOT=Path(__file__).resolve().parents[1]
MODEL='qwen3:4b-instruct-2507-q4_K_M'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--split',choices=['diagnostic','held_out'],required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--require-m1',action='store_true')
    args=parser.parse_args()
    resource_path=args.output.with_suffix('.resources.json')
    if args.output.exists() or args.output.with_suffix('.partial.json').exists() or resource_path.exists():parser.error('Preserve existing results')
    plan=json.loads(args.plan.read_text())
    for name,digest in plan['frozen_hashes'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:parser.error('Frozen input changed: '+name)
    chip=subprocess.check_output(['/usr/sbin/sysctl','-n','machdep.cpu.brand_string'],text=True).strip()
    ram=int(subprocess.check_output(['/usr/sbin/sysctl','-n','hw.memsize'],text=True))
    target=chip=='Apple M1' and ram==8*1024**3
    if args.require_m1 and not target:parser.error('Requires actual Apple M1 with 8 GiB RAM; refusing to label other hardware as target acceptance')
    with request.urlopen('http://127.0.0.1:11435/api/tags',timeout=5) as r:installed=json.load(r)['models']
    if not any(m['name']==MODEL and m['digest']==plan['model_digest'] for m in installed):parser.error('Required installed model digest unavailable; no downloads')
    config=copy.deepcopy(evaluator.ai.load_config());config['rag']['default_model']=MODEL
    original=evaluator.run_case;samples=[]
    def sample():
        try:samples.append(m8_trial.sample())
        except Exception as exc:samples.append({'measurement_error':type(exc).__name__})
    def measured(*a,**kw):
        result=original(*a,**kw);sample();return result
    args.output.parent.mkdir(parents=True,exist_ok=True)
    sample()
    try:
        argv=['evaluate_semantic_selection.py','--plan',str(args.plan),'--split',args.split,'--repeat','2','--output',str(args.output)]
        with mock.patch.object(evaluator.ai,'load_config',return_value=config),mock.patch.object(evaluator,'run_case',side_effect=measured),mock.patch.object(sys,'argv',argv):evaluator.main()
    finally:
        valid=[s for s in samples if 'measurement_error' not in s]
        resource_path.write_text(json.dumps({'chip':chip,'ram_bytes':ram,'target_hardware':target,'acceptance':'not automatic; bounded API workload only','sampling':'before workload and after each case; transient peaks may be missed','samples':samples,'summary':m8_trial.summarize(valid)},indent=2)+'\n')
    for name,digest in plan['frozen_hashes'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:raise RuntimeError('Frozen input changed during evaluation')


if __name__=='__main__':main()

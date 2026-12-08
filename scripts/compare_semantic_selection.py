#!/usr/bin/env python3
"""Installed-model comparison using the frozen semantic evaluator unchanged."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
from unittest import mock
from urllib import request
import evaluate_semantic_selection as evaluator

ROOT=Path(__file__).resolve().parents[1]
MODELS=('gemma3:1b','qwen3:4b-instruct-2507-q4_K_M')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args()
    plan=json.loads((ROOT/'docs/evidence/conv/semantic-comparison/plan.json').read_text())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    for name,digest in plan['frozen_hashes'].items():
        if sha(ROOT/name)!=digest:parser.error('Frozen input changed: '+name)
    with request.urlopen('http://127.0.0.1:11435/api/tags',timeout=5) as response:
        installed=json.load(response)['models']
    actual={m['name']:m['digest'] for m in installed}
    if any(actual.get(m)!=plan['model_digests'][m] for m in MODELS):
        parser.error('Required installed model digest differs; no downloads allowed')
    args.output_dir.mkdir(parents=True,exist_ok=True)
    outputs=[args.output_dir/f'{arm}-{split}.json' for arm in ('gemma','qwen') for split in ('diagnostic','held_out')]
    if any(p.exists() or p.with_suffix('.partial.json').exists() for p in outputs):
        parser.error('Preserve existing results; choose a new output directory')
    baseline=evaluator.ai.load_config()
    snapshots=[]
    original_case=evaluator.run_case
    def measured_case(*arguments,**kwargs):
        result=original_case(*arguments,**kwargs)
        try:
            with request.urlopen('http://127.0.0.1:11435/api/ps',timeout=5) as response:
                state=json.load(response)
            snapshots.append({'id':result['id'],'models':[{k:m.get(k) for k in ('name','size','size_vram','context_length')} for m in state.get('models',[])]})
        except Exception:
            snapshots.append({'id':result['id'],'measurement':'unavailable'})
        return result
    for arm,model in zip(('gemma','qwen'),MODELS):
        # Unload both between arms so each begins cold and the other model cannot
        # consume memory. This changes transient residency only, not configuration.
        for installed_model in MODELS:
            req=request.Request('http://127.0.0.1:11435/api/generate',data=json.dumps({'model':installed_model,'keep_alive':0}).encode(),headers={'Content-Type':'application/json'})
            with request.urlopen(req,timeout=30) as response:response.read()
        config=copy.deepcopy(baseline);config['rag']['default_model']=model
        for split in ('diagnostic','held_out'):
            target=args.output_dir/f'{arm}-{split}.json'
            argv=['evaluate_semantic_selection.py','--plan',str(ROOT/'docs/evidence/conv/semantic-selection/final-plan.json'),'--split',split,'--repeat','2','--output',str(target)]
            with mock.patch.object(evaluator.ai,'load_config',return_value=copy.deepcopy(config)),mock.patch.object(evaluator,'run_case',side_effect=measured_case),mock.patch.object(sys,'argv',argv):
                evaluator.main()
        (args.output_dir/f'{arm}-residency.json').write_text(json.dumps(snapshots,indent=2)+'\n')
        snapshots=[]
    if sha(ROOT/'config/ai.json')!=plan['frozen_hashes']['config/ai.json']:
        raise RuntimeError('Configuration changed during evaluation')


if __name__=='__main__':main()

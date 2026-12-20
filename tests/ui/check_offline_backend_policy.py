"""Disposable backend/model policy integration; does not launch or qualify a browser."""
import argparse
import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'tools/offline-mode'),str(Path(__file__).parent)]
from offline_kit.offline_policy import OfflinePolicy
from lifecycle import spawn,ready,stop_group
from check_offline_mode_lifecycle import copy_model,process_table,descendants,live_pids
parser=argparse.ArgumentParser()
parser.add_argument('--model-store',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
with tempfile.TemporaryDirectory(prefix='offlink-policy-backend-',dir='/private/tmp') as temporary:
    root=Path(temporary)/'workspace';root.mkdir()
    for name in ('src','scripts','config','packages/contracts','schemas','frontend/dist'):
        shutil.copytree(ROOT/name,root/name,ignore=shutil.ignore_patterns('__pycache__'))
    (root/'index').mkdir()
    digest=copy_model(args.model_store,root/'models/ollama')
    home=Path(temporary)/'home';home.mkdir()
    proc=spawn(['/usr/bin/sandbox-exec','-p',OfflinePolicy().sandbox_profile(),sys.executable,
                '-IBu',str(ROOT/'tools/offline-mode/session.py'),'offline-kit',
                '--smoke-check','--fixture-root',str(root)],
                env={**os.environ,'HOME':str(home)},stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    known={proc.pid};logs=[]
    try:
        ports=ready(proc,timeout=140,on_line=logs.append)
        descendants(known,process_table())
        assert 'PASS private model inference' in logs
        connection=http.client.HTTPConnection('127.0.0.1',ports[0],timeout=10)
        connection.request('GET','/api/capabilities',headers={'Sec-Fetch-Site':'same-origin'})
        response=connection.getresponse();capabilities=json.loads(response.read())
        assert response.status==200 and capabilities['policy']=='offline-local-v1'
        connection.request('POST','/api/jobs/download',body='{}',headers={'Content-Type':'application/json','Sec-Fetch-Site':'same-origin'})
        response=connection.getresponse();denied=json.loads(response.read())
        assert response.status==403 and denied['code']=='offline_capability_unavailable'
        connection.close()
        proc.stdin.close()
        assert proc.wait(timeout=15)==0
        logs+=proc.stdout.read().decode().splitlines()
        assert not any('Traceback (most recent call last)' in x or x.startswith('ERROR:') for x in logs)
        deadline=time.monotonic()+5
        while live_pids(known,process_table()) and time.monotonic()<deadline:time.sleep(.1)
        assert not live_pids(known,process_table())
        result={'status':'passed','owned_model_inference':'passed','capability_deny':'passed',
                'live_observed_descendants':0,'model_manifest_sha256':digest,
                'scope':'Backend/model only. Native browser enforcement remains gated.'}
    finally:
        stop_group(proc)
        proc.stdout.close()
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(result,indent=2)+'\n')
print('Disposable backend inference, capability denial and cleanup passed.')

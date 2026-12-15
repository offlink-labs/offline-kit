"""Stage only named Ollama models into an empty private store. Never fetch models."""
import argparse, hashlib, json, os, re, shutil, subprocess
from pathlib import Path

MODELS = ('gemma3:1b', 'qwen2.5-coder:3b', 'qwen3:4b-instruct-2507-q4_K_M',
          'aya-expanse:8b', 'gemma3:12b')

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def stage(target, kit, host):
    target.mkdir(mode=0o700)
    (target/'blobs').mkdir()
    inventory = {}
    for model in MODELS:
        rel = Path('manifests/registry.ollama.ai/library', *model.split(':'))
        source = next(p for p in (kit, host) if (p/rel).is_file())
        manifest = source/rel
        if manifest.resolve() != manifest.absolute():
            raise ValueError('Linked manifest')
        raw = manifest.read_bytes()
        data = json.loads(raw)
        size = 0
        for layer in [data['config'], *data['layers']]:
            if not re.fullmatch('sha256:[0-9a-f]{64}',layer['digest']):
                raise ValueError('Unsafe layer')
            expected = layer['digest'][7:]
            src = source/'blobs'/('sha256-'+expected)
            dest = target/'blobs'/src.name
            if src.resolve()!=src.absolute() or src.stat().st_size!=layer['size']:
                raise ValueError('Unexpected source')
            if not dest.exists():
                if src.stat().st_dev == target.stat().st_dev:
                    subprocess.run(['cp','-c',src,dest],check=True)
                else:
                    shutil.copyfile(src,dest)
            if digest(dest)!=expected:
                raise ValueError('Invalid staged model layer')
            size += layer['size']
        (target/rel).parent.mkdir(parents=True,exist_ok=True)
        (target/rel).write_bytes(raw)
        inventory[model] = dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=size)
        print('Verified', model, size, flush=True)
    (target/'inventory.json').write_text(json.dumps(inventory,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('target',type=Path)
    p.add_argument('--kit',type=Path,default=Path('/Volumes/OFFLINE-KIT/offline-kit/models/ollama'))
    p.add_argument('--host',type=Path,default=Path.home()/'.ollama/models')
    a=p.parse_args()
    stage(a.target.absolute(),a.kit.absolute(),a.host.absolute())

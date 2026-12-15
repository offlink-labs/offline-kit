import json, os, subprocess, tempfile
from pathlib import Path
import benchmark, stage, report
ROOT=Path(__file__).resolve().parent
MODELS=('qwen3:4b-instruct-2507-q4_K_M','aya-expanse:8b','gemma3:12b')
benchmark.MODELS=stage.MODELS=report.MODELS=MODELS
baseline=json.loads((ROOT/'ssd-baseline/run.json').read_text())
for name, sha in baseline['hashes'].items():
 assert stage.digest(ROOT/name)==sha
volume=subprocess.check_output(['diskutil','info','-plist','/Volumes/OFFLINE-KIT'])
import plistlib
assert plistlib.loads(volume)['VolumeUUID']==Path(os.environ['OFFLINE_KIT_VOLUME_ID_FILE']).read_text().strip()
assert ROOT.stat().st_dev==Path('/Volumes/OFFLINE-KIT').stat().st_dev
host=Path.home()/'.ollama/models'
for model in MODELS:
 manifest=host/'manifests/registry.ollama.ai/library'/Path(*model.split(':'))
 assert stage.digest(manifest)==baseline['models'][model]
with tempfile.TemporaryDirectory(prefix='.model-trial-',dir=ROOT) as tmp:
 store=Path(tmp)/'models'
 stage.stage(store,host,host)
 benchmark.main(store,ROOT/'usb-run')
report.report(ROOT/'usb-run')
# Correct the existing report's fixed five-model wording for this three-model subset.
p=ROOT/'usb-run/comparison.html'
p.write_text(p.read_text().replace('All five missed','All three tested models missed'))
print('USB benchmark and report complete',flush=True)

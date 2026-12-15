import json, hashlib
from pathlib import Path
from html import escape
root=Path(__file__).resolve().parent
read=lambda p:json.loads((root/p).read_text())
a,b=read('ssd-baseline/run.json'),read('usb-run/run.json')
assert a['hashes']==b['hashes'] and a['options']==b['options']
assert all(a[k]==b[k] for k in ('chip','ram_gib','macos','ollama'))
assert all(a['models'][m]==h for m,h in b['models'].items())
s={r['model']:r for r in read('ssd-baseline/summary.json')}
u=read('usb-run/summary.json')
labels={'qwen3:4b-instruct-2507-q4_K_M':'Qwen 3 4B Instruct 2507','aya-expanse:8b':'Aya Expanse 8B','gemma3:12b':'Gemma 3 12B'}
lines=['# SSD and USB model benchmark comparison','',
'The same model manifests, prompts, inference settings and measurement code were used on the M5 MacBook Air with 24 GB RAM. The USB run selected the three requested models in their original relative order. Each answered 20 synthetic questions twice. External IPv4 and IPv6 connections were blocked for the model service.','',
'First-token latency after unload includes model loading with the current filesystem cache. It is a single observation per model and drive. Warm latency is the median across 40 scored responses. Tokens per second comes from the separate warm counting probe. These metrics differ from the earlier complete-short-response acceptance timings.','',
'| Model | SSD first token after unload (s) | USB first token after unload (s) | SSD warm first token (ms) | USB warm first token (ms) | SSD tokens/s | USB tokens/s | SSD score /40 | USB score /40 |',
'|---|---:|---:|---:|---:|---:|---:|---:|---:|']
comparisons=[]
for r in u:
 v=s[r['model']]
 assert r['responses']==40
 lines.append(f"| {labels[r['model']]} | {v['cold_ms']/1000:.3f} | {r['cold_ms']/1000:.3f} | {v['median_ms']} | {r['median_ms']} | {v['warm_tps']} | {r['warm_tps']} | {v['strict']} | {r['strict']} |")
 comparisons.append(dict(model=r['model'],ssd=v,usb=r))
lines+=['','| Model | SSD swap growth (MiB) | USB swap growth (MiB) | SSD peak pressure | USB peak pressure |','|---|---:|---:|---:|---:|']
for r in u:
 v=s[r['model']]
 lines.append(f"| {labels[r['model']]} | {v['peak_growth_mib']} | {r['peak_growth_mib']} | {v['peak_pressure']} | {r['peak_pressure']} |")
lines+=['','Pressure and swap describe the whole Mac, including other apps. Pressure codes are 1 normal, 2 warning and 4 critical. Filesystem caches were not cleared. The SSD and USB runs occurred at different times, and the USB run omitted the two smaller models that preceded these three in the SSD run. Differences cannot be attributed solely to storage.','',
'The test uses supplied synthetic notes and strict answer/citation scoring. It does not test live retrieval, browser translation, long conversations or storage throughput.','',
'[USB response explorer](usb-run/comparison.html) · [SSD baseline response explorer](ssd-baseline/comparison.html) · [Comparison data](drive-comparison.json)','']
(root/'drive-comparison.md').write_text('\n'.join(lines))
(root/'drive-comparison.json').write_text(json.dumps(dict(models=comparisons,settings=b['options'],input_hashes=b['hashes']),indent=2)+'\n')
files=['drive-comparison.md','drive-comparison.json','run_usb.py','compare_drives.py']+[str(p.relative_to(root)) for folder in ('usb-run','ssd-baseline') for p in sorted((root/folder).glob('*')) if p.is_file()]
(root/'SHA256SUMS').write_text(''.join(hashlib.sha256((root/f).read_bytes()).hexdigest()+'  '+f+'\n' for f in files))
print('\n'.join(lines))

"""Stage a private, static MAP-04 evaluation build into a new directory."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('overview', type=Path, help='verified global-overview directory')
parser.add_argument('output', type=Path, help='new, empty build destination')
parser.add_argument('--evaluation-regions', action='store_true', help='include candidate fingerprints for private evaluation')
args = parser.parse_args()
out = args.output
out.mkdir(parents=True, exist_ok=False)
manifest = json.loads((ROOT / 'config/map-viewer.json').read_text())
for name, spec in manifest['assets'].items():
    if name == 'world.pmtiles':
        continue
    data = (args.overview / name).read_bytes()
    if len(data) != spec['bytes'] or hashlib.sha256(data).hexdigest() != spec['sha256']:
        raise ValueError(f'Invalid overview dependency: {name}')
    target = out / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
for name in ['index.html', 'app.js', 'storage.js', 'phone.css', 'manifest.webmanifest', 'icon.svg']:
    shutil.copyfile(HERE / name, out / name)
deps = ROOT / 'frontend/node_modules'
(out / 'lib').mkdir()
for name in ['maplibre-gl.mjs', 'maplibre-gl-worker.mjs', 'maplibre-gl-shared.mjs', 'maplibre-gl.css']:
    shutil.copyfile(deps / 'maplibre-gl/dist' / name, out / 'lib' / name)
for name, path in [('pmtiles.js', 'pmtiles/dist'), ('basemaps.js', '@protomaps/basemaps/dist')]:
    shutil.copyfile(deps / path / name, out / 'lib' / name)
packs = [dict(id='world', name=manifest['name'], edition=manifest['edition'], license=manifest['license'],
              bounds=[-180, -85, 180, 85], max_zoom=manifest['max_zoom'], **manifest['assets']['world.pmtiles'])]
if args.evaluation_regions:
    packs.extend(json.loads((HERE / 'evaluation-packages.json').read_text())['packages'])
(out / 'packages.json').write_text(json.dumps(packs))
files = sorted(p for p in out.rglob('*') if p.is_file())
inventory = json.dumps([(p.relative_to(out).as_posix(), base64.b64encode(hashlib.sha256(p.read_bytes()).digest()).decode()) for p in files])
worker = (HERE / 'service-worker.js').read_text()
version = hashlib.sha256((inventory + worker).encode()).hexdigest()
(out / 'worker.js').write_text(f'self.MAP_ASSETS={inventory};self.MAP_VERSION="{version}";\n' + worker)
print(f'{out}: {len(files)} offline files, {sum(p.stat().st_size for p in files):,} bytes plus service worker')

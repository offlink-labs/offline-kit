#!/usr/bin/env python3
"""Build a private, portable MAP-02 test bundle from existing local assets only."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from offline_kit.map_packages import RegionPackages
from prepare_map_overview import verify
from index import scan


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('output','candidates','overview','node','playwright_modules','pmtiles'):
        parser.add_argument('--'+name.replace('_','-'),type=Path,required=True)
    args=parser.parse_args()
    output=args.output.absolute()
    if output.exists():raise ValueError('Output must be a new directory; never overwrite a bundle')
    verify(args.overview,json.loads((ROOT/'config/map-viewer.json').read_text()))
    plan=json.loads((ROOT/'docs/evidence/maps/map02/release-plan.json').read_text())
    names={'atlanta-area-candidate':'atlanta','valencia-area-candidate':'valencia','portugal-area-candidate':'portugal'}
    for item in plan['candidates']:
        source=args.candidates/(names[item['package_id']]+'.pmtiles')
        if source.stat().st_size!=item['bytes'] or hashlib.sha256(source.read_bytes()).hexdigest()!=item['sha256']:
            raise ValueError('Candidate hash or size mismatch')
    output.mkdir(parents=True)
    for folder in ('src','config'):
        shutil.copytree(ROOT/folder,output/folder,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    shutil.copytree(ROOT/'frontend/dist',output/'frontend/dist')
    (output/'scripts').mkdir()
    for file in (ROOT/'scripts').glob('*.py'):shutil.copy2(file,output/'scripts'/file.name)
    for harness in ('validate_map_viewer.mjs', 'validate_map02_isolation.mjs'):
        shutil.copy2(ROOT/'scripts'/harness, output/'scripts'/harness)
    shutil.copy2(ROOT/'scripts/map02_m1_launcher.command',output/'MAP-02 Acceptance.command')
    shutil.copy2(ROOT/'requirements-web.txt',output/'requirements-web.txt')
    shutil.copy2(ROOT/'docs/maps/MAP_02_M1_ACCEPTANCE.md',output/'README.md')
    shutil.copy2(ROOT/'docs/maps/map02-m1-manual-results.json',output/'manual-results.template.json')
    shutil.copytree(ROOT/'docs/maps/map02-release-notices',output/'release-notices-DRAFT')
    shutil.copy2(ROOT/'docs/evidence/maps/map02/release-plan.json',output/'release-plan.json')
    (output/'tools/node_modules').mkdir(parents=True)
    shutil.copy2(args.node,output/'tools/node')
    shutil.copy2(args.node.parent.parent/'LICENSE',output/'tools/NODE-LICENSE')
    shutil.copy2(args.pmtiles,output/'tools/pmtiles')
    for name in ('playwright','playwright-core'):
        shutil.copytree(args.playwright_modules/name,output/'tools/node_modules'/name)
    # Index only local rehearsal documents before installing map assets.
    data = output/'test-data'
    for folder, filename, contents in (
        ('maps', 'regional-coverage.txt', 'Regional coverage rehearsal: Atlanta, Valencia and Portugal.'),
        ('knowledge', 'viewer-guide.txt', 'Open Explore maps to view the offline worldwide overview.'),
    ):
        (data/folder).mkdir(parents=True)
        (data/folder/filename).write_text(contents+'\n')
    if scan(root=data):
        raise ValueError('Portable catalog indexing failed')
    shutil.copytree(args.overview,output/'test-data/maps/packages/global-overview')
    (output/'archives').mkdir()
    catalog=[]
    for item in plan['candidates']:
        filename=names[item['package_id']]+'.pmtiles'
        shutil.copy2(args.candidates/filename,output/'archives'/filename)
        entry={'id':item['package_id'],'name':{'atlanta':'Atlanta area','valencia':'Valencia area','portugal':'Portugal area, including islands'}[names[item['package_id']]],
               'edition':item['edition'],'source_url':'https://example.invalid/private-acceptance-only',
               'source_snapshot_date':'2026-11-16T04:00:00Z','bounds':item['bounds'],'min_zoom':item['min_zoom'],
               'max_zoom':item['max_zoom'],'bytes':item['bytes'],'sha256':item['sha256'],
               'license':'Review candidate only; redistribution not approved','attribution':'© OpenStreetMap contributors · Protomaps · Natural Earth',
               'build_recipe':'Recorded in release-notices-DRAFT/README.md; no network rebuild during testing'}
        catalog.append(entry)
        def copy(_url,target,_size):shutil.copyfile(output/'archives'/filename,target)
        RegionPackages(output/'test-data',[entry],fetch=copy).install(entry['id'],True)
    (output/'candidate-catalog.json').write_text(json.dumps({'packages':catalog},indent=2)+'\n')
    manifest={'status':'private-test-only-not-approved-for-distribution','base_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
              'note':'Includes working-tree acceptance tools; file hashes identify actual bundled contents','files':{}}
    for file in sorted(output.rglob('*')):
        if file.is_file():manifest['files'][str(file.relative_to(output))]=hashlib.sha256(file.read_bytes()).hexdigest()
    (output/'bundle-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'bundle':str(output),'files':len(manifest['files']),'bytes':sum(p.stat().st_size for p in output.rglob('*') if p.is_file())}))


if __name__=='__main__':main()

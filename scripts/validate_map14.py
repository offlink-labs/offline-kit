"""Offline MAP-14 edition rehearsal. Produces evidence only, never publishes."""
import argparse
from datetime import date
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import threading
import zipfile

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offline_kit.map_imports import copy_import_to_stage
from offline_kit.map_packages import _stage_downloaded_pmtiles_import
from offline_kit.map_source_catalog import load_catalog
from offline_kit.maps.downloads import _download, DownloadCancelled
from offline_kit.maps.preview import HEADROOM, storage_for
from offline_kit.maps.tile_checks import inspect_pmtiles


class LocalReplay:
    """Only expose the caller-supplied file to the real streaming downloader."""
    def __init__(self, path, size):
        self.path, self.size = path, size

    def open(self, request, timeout):
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        stream = os.fdopen(fd, 'rb')
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size != self.size:
            stream.close()
            raise ValueError('Local payload length or file type differs from the edition')
        stream.headers = {'Content-Length': str(info.st_size)}
        return stream


def check_views(evidence, bounds):
    if evidence.get('viewport_bounds') != bounds:
        raise ValueError('Render viewport does not match the expected region')
    west, south, east, north = bounds
    wide = evidence.get('zoom')
    if type(wide) not in (int, float) or not math.isfinite(wide):
        raise ValueError('Missing regional zoom')
    for label in ('city', 'edge'):
        probe = evidence.get(label)
        if (not isinstance(probe, dict) or probe.get('rendered') is not True
                or type(probe.get('regional_reads')) is not int or probe['regional_reads'] < 1
                or type(probe.get('external_requests')) is not int or probe['external_requests'] != 0):
            raise ValueError('Missing or failed offline view: ' + label)
        left, bottom, right, top = probe['viewport_bounds']
        zoom = probe.get('zoom')
        if (not west <= left < right <= east or not south <= bottom < top <= north
                or (label == 'edge' and left != west)
                or type(zoom) not in (int, float) or not wide < zoom <= 22):
            raise ValueError('Invalid viewport or insufficient zoom detail: ' + label)


def check_render(evidence, digest, renderer, synthetic):
    if not isinstance(evidence, dict) or evidence.get('sha256') != digest:
        raise ValueError('Missing render evidence or wrong rendered archive digest')
    if evidence.get('synthetic') is not synthetic or evidence.get('renderer') != renderer:
        raise ValueError('Render evidence belongs to another profile')
    if type(evidence.get('external_requests')) is not int or evidence['external_requests'] != 0:
        raise ValueError('External asset dependency or missing network isolation evidence')
    if (evidence.get('rendered') is not True or type(evidence.get('regional_reads')) is not int
            or evidence['regional_reads'] < 1):
        raise ValueError('Blank regional render or no regional archive reads')
    if (evidence.get('scenario') != 'pass' or not evidence.get('browser_version')
            or not evidence.get('test_version')
            or not re.fullmatch('[0-9a-f]{64}', evidence.get('ui_build_sha256', ''))):
        raise ValueError('Incomplete browser or build evidence')
    date.fromisoformat(evidence['run_date'])


def replay(item, path, bounds, zoom, layers, evidence, *, synthetic=False,
           scratch=None, cancel=None, progress=None):
    """One edition per private scratch directory. All paths are local."""
    cancel = cancel or threading.Event()
    renderer = item.get('renderer_profile', 'protomaps')
    report = dict(schema_version=1, validator='map14-v1', synthetic=synthetic,
                  identity={k: item[k] for k in ('id','provider_id','location_id','edition',
                            'bytes','sha256','installer_profile','source_snapshot_date')},
                  renderer=renderer, expected_bounds=bounds, expected_zoom=zoom,
                  required_layers=layers, automation='blocked', publication_authorized=False,
                  manual_review='pending', device_acceptance='pending', checks=[])
    stage = 'profile'
    try:
        plan = storage_for(item, None)
        if not plan or not layers or not item.get('sha256') or not item.get('source_snapshot_date'):
            raise ValueError('Unsupported installer or incomplete pinned identity')
        if item.get('integrity_basis') not in ('reviewed_manifest_sha256', 'publisher_sha256'):
            raise ValueError('Missing trusted integrity basis')
        if not all(isinstance(s, str) and s for s in layers):
            raise ValueError('Expected layers must be nonempty strings')
        report['checks'].append(stage)
        zipped = item['format'] == 'pmtiles-shortbread-zip'
        with tempfile.TemporaryDirectory(dir=scratch, prefix='map14-') as tmp:
            root = Path(tmp)
            (root/'maps').mkdir()
            def checkpoint(name, required):
                nonlocal stage
                stage = name
                if cancel.is_set():
                    raise InterruptedError('Rehearsal cancelled')
                if shutil.disk_usage(root).free < required:
                    raise ValueError('Insufficient scratch space for ' + name)
            checkpoint('transfer', plan['download_required'])
            _download(root, item, item['bytes'], item['max_bytes'], item['sha256'],
                      '.zip' if zipped else '.pmtiles', cancel, progress or (lambda *_: None),
                      opener=LocalReplay(path, item['bytes']))
            report['checks'].append(stage)
            checkpoint('import', plan['install_required'])
            if zipped:
                # Bound the central directory before the ZIP reader materializes it.
                if item['bytes'] > 16 * 1024**2:
                    raise ValueError('Shortbread ZIP exceeds the pilot transfer limit')
            _stage_downloaded_pmtiles_import(root, item, {'id':item['provider_id']})
            report['checks'].append(stage)
            checkpoint('install', plan['installed_bytes'] + HEADROOM)
            target = root/'staged.pmtiles'
            target.touch()
            digest = item['inner_sha256'] if zipped else item['sha256']
            copy_import_to_stage(root, item['id'], item['edition'], target, digest, cancel_event=cancel)
            # Only count payloads, once per inode. No metadata or filesystem slack.
            unique = {}
            for file in root.rglob('*'):
                if file.suffix in ('.pmtiles', '.zip'):
                    st = file.stat()
                    unique[(st.st_dev, st.st_ino)] = st.st_size
            report['disk'] = dict(predicted_payload_bytes=plan['retained_bytes'],
                                  observed_payload_bytes=sum(unique.values()), reserve_bytes=HEADROOM)
            if sum(unique.values()) != plan['retained_bytes']:
                raise ValueError('Observed payload peak differs from storage plan')
            report['checks'].append(stage)
            checkpoint('tiles', HEADROOM)
            report['tiles'] = inspect_pmtiles(target, bounds=bounds, min_zoom=zoom[0],
                max_zoom=zoom[1], required_layers=layers, renderer=renderer)
            report['checks'].append(stage)
            checkpoint('render', HEADROOM)
            report['render'] = evidence
            check_render(evidence, digest, renderer, synthetic)
            if not synthetic:
                check_views(evidence, bounds)
            report['checks'].append(stage)
        report['automation'] = 'passed'
    except (DownloadCancelled, InterruptedError, KeyboardInterrupt):
        report.update(failed_stage=stage, reason='Cancelled during ' + stage)
    except HTTPException as exc:
        report.update(failed_stage=stage, reason=exc.detail)
    except OSError as exc:
        report.update(failed_stage=stage, reason=exc.strerror or 'Local file unavailable')
    except (ValueError, TypeError, KeyError, IndexError, zipfile.BadZipFile, RecursionError) as exc:
        report.update(failed_stage=stage, reason=str(exc))
    return report


def candidate(key):
    """Pinned historical inputs for offline rehearsal only. No catalog mutation."""
    if key == 'fixture':
        sys.path.insert(0, str(ROOT/'tests'))
        from map13_tile import archive
        data = archive()
        row = dict(package_id='synthetic-earth', edition='2026-12-08', bytes=len(data),
                   sha256=hashlib.sha256(data).hexdigest(), bounds=[-180,-85,180,85],
                   min_zoom=0, max_zoom=0, planned_url='https://example.invalid/fixture.pmtiles')
    else:
        plan = json.loads((ROOT/'docs/evidence/maps/map02/release-plan.json').read_text())
        row = next(r for r in plan['candidates'] if r['package_id'] == key+'-area-candidate')
    w,s,e,n = row['bounds']
    item = dict(id=row['package_id'], name=key.title(), location_id=key,
                provider_id='fixture' if key=='fixture' else 'map02-private',
                edition=row['edition'], source_snapshot_date=row['edition'][:10],
                source_url=row['planned_url'], source_page=row['planned_url'],
                license='Synthetic' if key=='fixture' else 'ODbL 1.0 and MAP-02 candidate notices',
                attribution='Synthetic' if key=='fixture' else '© OpenStreetMap contributors · Protomaps · Natural Earth',
                format='pmtiles', bytes=row['bytes'], max_bytes=row['bytes'], sha256=row['sha256'],
                installer_profile='pmtiles-v3-region', integrity_basis='reviewed_manifest_sha256',
                coverage={'type':'Polygon','coordinates':[[[w,s],[e,s],[e,n],[w,n],[w,s]]]})
    layers = ['earth'] if key == 'fixture' else ['earth','roads','places','water']
    return item, row['bounds'], [row['min_zoom'], row['max_zoom']], layers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--candidate', choices=['fixture','atlanta','portugal','valencia'])
    mode.add_argument('--artifact')
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--zoom', type=int, nargs=2)
    parser.add_argument('--layer', action='append')
    parser.add_argument('--render', type=Path)
    parser.add_argument('--scratch', type=Path)
    args = parser.parse_args()
    if args.candidate and (args.layer or args.zoom or args.catalog):
        parser.error('Candidate checks use the pinned plan. Use --artifact for custom profiles.')
    if args.candidate:
        item, bounds, zoom, layers = candidate(args.candidate)
    else:
        if not args.layer or not args.zoom:
            parser.error('Supply --zoom MIN MAX and expected --layer values')
        catalog = load_catalog(args.catalog)
        item = next((r for r in catalog['artifacts'] if r['id']==args.artifact), None)
        if not item:
            parser.error('Unknown catalog artifact')
        provider = next(p for p in catalog['providers'] if p['id'] == item['provider_id'])
        if provider['status'] != 'reviewed':
            parser.error('Provider review is required before edition validation')
        ring = item['coverage']['coordinates'][0]
        xs, ys = zip(*ring)
        bounds = [min(xs),min(ys),max(xs),max(ys)]
        zoom, layers = args.zoom, args.layer
    synthetic = args.candidate == 'fixture'
    evidence = None
    if args.render:
        with args.render.open('rb') as source:
            raw = source.read(65537)
        if len(raw)>65536:
            parser.error('Oversized render evidence')
        evidence = json.loads(raw)
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        path = args.archive
        if synthetic:
            from map13_tile import archive
            path = Path(tmp)/'fixture.pmtiles'
            path.write_bytes(archive())
        if not path:
            parser.error('Supply a local --archive')
        result = replay(item, path, bounds, zoom, layers, evidence,
                        synthetic=synthetic, scratch=args.scratch)
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result['automation'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())

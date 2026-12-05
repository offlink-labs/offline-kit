#!/usr/bin/env python3
"""Read-only, offline checks for MAP-02 candidates; never grants release approval."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

GATES = (
    'written_counsel_clearance_for_each_hash',
    'complete_build_specific_notices_and_access_offer',
    'network_isolation_and_browser_trace', 'seam_review',
    'target_device_acceptance',
)


def inspect_archive(cli, path):
    def run(*args):
        return subprocess.run([str(cli), *args], capture_output=True,
                              text=True, check=True, timeout=120)
    header = json.loads(run('show', str(path), '--header-json').stdout)
    result = run('verify', str(path))
    return header, (result.stdout + result.stderr).strip()


def validate(plan, archives, cli, catalog, inspector=inspect_archive):
    errors = []
    candidates = plan.get('candidates', [])
    if plan.get('schema_version') != 1 or not isinstance(candidates, list) or not candidates:
        raise ValueError('Expected schema_version 1 and a nonempty candidates list')
    ids = [item['package_id'] for item in candidates]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate package IDs')
    if set(ids) != set(archives):
        raise ValueError('Archive mappings must match candidate IDs exactly')
    gates = plan.get('required_release_gates', {})
    if not isinstance(gates, dict):
        raise ValueError('required_release_gates must be an object')
    pending = sorted(set(name for name in GATES if gates.get(name) is not True)
                     | set(name for name, value in gates.items() if value is not True))
    catalog_empty = catalog.get('schema_version') == 1 and catalog.get('packages') == []
    if not catalog_empty:
        errors.append('This prepublication check requires an empty production catalog')
    results = []
    for item in candidates:
        result = {'package_id': item['package_id'], 'sha256': item['sha256']}
        checks = {}
        try:
            for name in ('package_id', 'edition'):
                if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]*', item[name]):
                    raise ValueError('Unsafe package ID or edition')
            if not re.fullmatch(r'[0-9a-f]{64}', item['sha256']):
                raise ValueError('Expected lowercase SHA-256')
            path = Path(archives[item['package_id']]).resolve(strict=True)
            if not path.is_file():
                raise ValueError('Archive is not a regular file')
            digest = hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
            checks['size_matches'] = type(item['bytes']) is int and path.stat().st_size == item['bytes']
            checks['sha256_matches'] = digest.hexdigest() == item['sha256']
            key = f"regions/{item['package_id']}/{item['edition']}/{item['sha256']}/region.pmtiles"
            checks['immutable_key_matches'] = item['planned_object_key'] == key
            checks['url_matches_key'] = item['planned_url'] == 'https://maps.offlinklabs.com/' + key
            header, output = inspector(cli, path)
            checks['bounds_match'] = header['bounds'] == item['bounds']
            checks['zoom_matches'] = (header['minzoom'], header['maxzoom']) == (item['min_zoom'], item['max_zoom'])
            checks['vector_tile_format'] = header['tile_type'] == 'mvt'
            checks['structure_verified'] = True
            result['verification_output'] = output
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            result['error'] = str(exc)
        result['checks'] = checks
        result['passed'] = bool(checks) and all(checks.values()) and 'error' not in result
        results.append(result)
    return {
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'Local integrity and plan consistency only; gate declarations are not evidence or publication approval',
        'production_catalog_empty': catalog_empty,
        'pending_release_gates': pending,
        'publication_authorized': False,
        'errors': errors,
        'results': results,
        'local_checks_passed': not errors and all(r['passed'] for r in results),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--pmtiles', type=Path, required=True, help='Previously verified local PMTiles CLI')
    parser.add_argument('--archive', action='append', required=True, metavar='PACKAGE_ID=PATH')
    args = parser.parse_args()
    try:
        mappings = {}
        for entry in args.archive:
            package_id, path = entry.split('=', 1)
            if package_id in mappings:
                raise ValueError('Duplicate archive mapping')
            mappings[package_id] = path
        report = validate(json.loads(args.plan.read_text()), mappings,
                          args.pmtiles.resolve(strict=True), json.loads(args.catalog.read_text()))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'local_checks_passed': False, 'publication_authorized': False,
                          'error': str(exc)}, indent=2))
        return 1
    print(json.dumps(report, indent=2))
    return 0 if report['local_checks_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

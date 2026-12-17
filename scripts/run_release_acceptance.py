"""Collect a fresh, initially blocked record without executing the distributable."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

import verify_alpha_rc as rc
import package_inventory

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / 'config/release-acceptance.json').read_text())


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def checks():
    rows = {**POLICY['mandatory'], **POLICY['manual']}
    for key, target in POLICY['environments'].items():
        setup = target[-1]
        for name, expected in {setup: POLICY['setup'][setup], **POLICY['common']}.items():
            rows[f'{key}/{name}'] = expected
    return rows


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def inspect_archive(path, sha, tag):
    if not re.fullmatch('[0-9a-f]{40}', sha) or not re.fullmatch(r'v[0-9][\w.-]*', tag):
        raise ValueError('Expected a full lowercase build SHA and version tag')
    if not re.fullmatch(r'[\w][\w.-]*\.tar\.gz', path.name):
        raise ValueError('Expected a named kit tar.gz')
    digest = rc.digest(path)
    if Path(str(path) + '.sha256').read_text().strip() != f'{digest}  {path.name}':
        raise ValueError('Sidecar mismatch')
    if git('cat-file', '-t', sha).strip() != b'commit':
        raise ValueError('Build SHA must name a commit')
    tree = {}
    for entry in git('ls-tree', '-rz', sha).split(b'\0'):
        if entry:
            meta, name = entry.split(b'\t', 1)
            tree[name.decode()] = meta.split()[-1].decode()
    required = ({name for name in rc.REQUIRED if not name.startswith('docs/releases/')}) | {
        f'docs/releases/{tag}.md', 'frontend/dist/THIRD_PARTY_NOTICES.txt',
        'manual/THIRD-PARTY-NOTICES.txt', 'schemas/product/UNICODE-LICENSE.txt'}
    required.add('config/map-gazetteer.json')
    with tempfile.TemporaryDirectory() as tmp:
        info = rc.verify(path, Path(tmp), required=required, source_commit=sha, package_version=tag)
        inventory_raw = (Path(tmp) / 'package-inventory.json').read_bytes()
        inventory = package_inventory.loads(inventory_raw)
        package_inventory.validate_against(inventory, files=info['files'],
            archive={'name':path.name, 'bytes':path.stat().st_size, 'sha256':info['sha256']},
            source_commit=sha, package_version=tag)
        inventory_digest = hashlib.sha256(inventory_raw).hexdigest()
    if info['local_path_review'] or digest != info['sha256']:
        raise ValueError('Archive changed or contains local path findings')
    policy = json.loads(git('cat-file', 'blob', tree['config/picomatch-mitigation-review.json']))
    advisory = json.loads(git('cat-file', 'blob', tree['config/dependency-advisory-review.json']))
    tracked = [name for name in info['files'] if name in tree]
    if not (required - {'frontend/dist/index.html', 'manual/index.html',
                        'frontend/dist/THIRD_PARTY_NOTICES.txt', 'manual/THIRD-PARTY-NOTICES.txt'}) <= set(tracked):
        raise ValueError('Missing corresponding source')
    # Batch reads avoid starting hundreds of git processes on removable media.
    blobs = subprocess.check_output(['git', 'cat-file', '--batch'], cwd=ROOT,
                                    input=''.join(tree[name] + '\n' for name in tracked).encode())
    offset = 0
    for name, item in info['files'].items():
        if name in tree:
            header = blobs.index(b'\n', offset)
            length = int(blobs[offset:header].split()[-1])
            raw = blobs[header + 1:header + 1 + length]
            offset = header + 2 + length
            # Compare tracked files to the nominated commit, independent of working tree edits.
            if hashlib.sha256(raw).hexdigest() != item['sha256']:
                raise ValueError('Source mismatch: ' + name)
        elif not name.startswith(('frontend/dist/', 'manual/', 'maps/packages/')):
            raise ValueError('Unexpected untracked file: ' + name)
    return dict(tag=tag, build_sha=sha, artifact=path.name, sha256=digest,
                files=len(info['files']), tracked_matches=len(tracked),
                mitigation_expires=policy['expires_at'], advisory_expires=advisory['expires_at'],
                inventory_sha256=fingerprint(info['files']), package_inventory_sha256=inventory_digest,
                policy_sha256=fingerprint(POLICY))


def ci_results(path, sha):
    results = {name: 'missing' for name in POLICY['ci']}
    if path:
        runs = json.loads(path.read_text())['check_runs']
        for run in sorted(runs, key=lambda row: row['id']):
            if (run['head_sha'] == sha and run['app']['id'] == 15368
                    and run['name'] in results):
                results[run['name']] = [run['conclusion'] or 'pending', run['html_url']]
    return results


def generate(build, ci):
    return dict(schema=1, build=build, ci=ci, collected=datetime.date.today().isoformat(),
                environments={key: dict(target=target, os_version='', machine='', browser='', runtime='')
                              for key, target in POLICY['environments'].items()},
                checks={key: dict(expected=value, observed='', status='deferred', evidence='', reviewer='')
                        for key, value in checks().items()},
                decision='reject', approval=None)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--sha', required=True)
    parser.add_argument('--tag', required=True)
    parser.add_argument('--ci', type=Path)
    parser.add_argument('--record', type=Path, required=True)
    return parser.parse_args()


if __name__ == '__main__':
    args = arguments()
    build = inspect_archive(args.archive, args.sha, args.tag)
    record = generate(build, ci_results(args.ci, args.sha))
    with args.record.open('x') as output:
        json.dump(record, output, indent=2)
        output.write('\n')

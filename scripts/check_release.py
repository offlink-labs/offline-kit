#!/usr/bin/env python3
"""Offline release guards: private-file exclusions, credentials and license drift.

This is a bounded current-tree check, not a full-history secret scanner or legal
opinion. No source, file contents or credentials leave the machine.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_ROOTS = {'models', 'knowledge', 'repositories', 'projects', 'datasets',
                 'maps', 'media', 'installers', 'index', 'cache', 'runtime',
                 'logs', 'python', 'backups', 'bin', 'metadata'}
REVIEWED_LICENSES = {'MIT', 'MIT-0', 'BSD-3-Clause', 'Apache-2.0', 'ISC', '0BSD', 'MPL-2.0', 'PSF-2.0', 'BlueOak-1.0.0', 'BSD-2-Clause',
                     '(MIT OR Apache-2.0)', 'Artistic-2.0', 'CC-BY-3.0', 'CC0-1.0', 'WordNet'}
LICENSE_SHA256 = '0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0'
SECRET_PATTERNS = {
    'private-key': re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
    'github-token': re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b'),
    'aws-access-key': re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
}


def normalize(name):
    return re.sub(r'[-_.]+', '-', name).lower()


def pinned_requirements(path):
    result = {}
    for name, version in re.findall(r'^([A-Za-z0-9_.-]+)==([^\s\\]+)', path.read_text(), re.M):
        key = normalize(name)
        if key in result:
            raise ValueError(f'Duplicate pinned dependency: {key}')
        result[key] = version
    if not result:
        raise ValueError(f'No exact dependency pins: {path.name}')
    return result


def source_files(root):
    result = subprocess.run(['git', '-C', str(root), 'ls-files', '-z', '--cached',
                             '--others', '--exclude-standard'], check=True, capture_output=True)
    return sorted(set(result.stdout.decode().split('\0')) - {''})


ONBOARDING_FILES = {
    "knowledge/START_HERE.md",
    "knowledge/ADD_YOUR_FIRST_FILE.md",
    "knowledge/DOWNLOAD_YOUR_FIRST_CONTENT_PACK.md",
}


def inspect_sources(root, names):
    issues = []
    for name in names:
        path = Path(name)
        if path.is_absolute() or '..' in path.parts:
            issues.append('Unsafe release path'); continue
        if ((path.parts[0] in PRIVATE_ROOTS and name not in ONBOARDING_FILES) or path.name == '.env' or
                (path.name.startswith('.env.') and path.name != '.env.example') or
                path.suffix in {'.pem', '.key', '.p12', '.pfx'}):
            issues.append(f'Private-data path included: {name}'); continue
        target = root / path
        node = root
        linked = root.is_symlink()
        for component in path.parts:
            node = node / component
            if node.is_symlink():
                linked = True
                break
        if linked:
            issues.append(f'Symlink included in source release: {name}'); continue
        if not target.exists():
            continue  # A tracked deletion is not a release member.
        if not target.is_file():
            issues.append(f'Nonregular release path: {name}'); continue
        content = target.read_bytes()
        if b'\0' in content[:4096]:
            continue
        for kind, pattern in SECRET_PATTERNS.items():
            if pattern.search(content):
                issues.append(f'Possible {kind} in {name} (value withheld)')
    return issues


def check(root, installed_frontend=False):
    names = source_files(root)
    issues = inspect_sources(root, names)
    if hashlib.sha256((root / 'LICENSE').read_bytes()).hexdigest() != LICENSE_SHA256:
        issues.append('Project LICENSE differs from reviewed official AGPLv3 text')
    inventory = json.loads((root / 'config/release-dependencies.json').read_text())
    if inventory.get('schema_version') != 1 or inventory.get('project_license') != 'AGPL-3.0-only':
        issues.append('Invalid release license inventory schema/project license')
    records = inventory['packages']
    for record in records:
        if record.get('license') not in REVIEWED_LICENSES or not record.get('license_source'):
            issues.append(f'Unreviewed license metadata: {record.get("name")}')
        if record.get('scope') == 'optional-runtime-data':
            notice = root / record.get('notice', '')
            if not notice.is_file() or hashlib.sha256(notice.read_bytes()).hexdigest() != record.get('notice_sha256'):
                issues.append(f'Optional data license notice changed: {record.get("name")}')
    lock = json.loads((root / 'frontend/package-lock.json').read_text())
    actual = {(path.split('node_modules/')[-1], p['version'], p.get('license'))
              for path, p in lock['packages'].items() if path}
    recorded = {(p['name'], p['version'], p['license']) for p in records if p['scope'] in ('frontend-build', 'frontend-runtime')}
    if actual != recorded:
        issues.append('Frontend dependency/license inventory differs from lockfile')
    manager = json.loads((root / 'frontend/package.json').read_text())['packageManager']
    tool = [p for p in records if p['scope'] == 'build-tool-npm' and p['name'] == 'npm']
    if len(tool) != 1 or manager != 'npm@' + tool[0]['version']:
        issues.append('Pinned npm CLI differs from reviewed tool inventory')
    ci = pinned_requirements(root / 'requirements-ci.txt')
    recorded_ci = {normalize(p['name']): p['version'] for p in records if p['scope'] == 'ci'}
    if ci != recorded_ci:
        issues.append('CI Python inventory differs from hash-locked requirements')
    for name in ('requirements-web.txt', 'requirements-index.txt'):
        if any(ci.get(package) != version for package, version in pinned_requirements(root / name).items()):
            issues.append(f'{name} pins disagree with CI lock')
    updater = pinned_requirements(root / 'requirements-updater.txt')
    recorded_updater = {normalize(p['name']): p['version'] for p in records if p['scope'] == 'optional-updater-runtime'}
    if updater != recorded_updater:
        issues.append('Optional updater inventory differs from hash-locked requirements')
    for package in (p for p in records if p['scope'] == 'optional-updater-runtime'):
        notice = root / package.get('notice', '')
        if not notice.is_file() or hashlib.sha256(notice.read_bytes()).hexdigest() != package.get('notice_sha256'):
            issues.append('Optional updater license notice changed: ' + package['name'])
    for font in inventory['fonts']:
        notice = root / font['notice']
        if (font['license'] != 'OFL-1.1' or hashlib.sha256(notice.read_bytes()).hexdigest() != font['sha256']):
            issues.append(f'Font notice changed: {font["name"]}')
    for workflow in (root / '.github/workflows').glob('*.yml'):
        text = workflow.read_text()
        privileged = (re.search(r'permissions\s*:\s*[\"\']?write-all\b', text) or
                      re.search(r'permissions\s*:\s*\{[^}]*\bwrite\b', text, re.S) or
                      re.search(r'^\s+[\"\']?\w[\w-]*[\"\']?:\s*[\"\']?write[\"\']?\s*(?:#.*)?$', text, re.M))
        if 'pull_request_target' in text or privileged:
            issues.append(f'Privileged CI trigger/permission requires review: {workflow.name}')
        for action in re.findall(r'uses:\s*(\S+)', text):
            if not re.fullmatch(r'[\w./-]+@[0-9a-f]{40}', action):
                issues.append(f'Unpinned CI action: {workflow.name}')
    if installed_frontend:
        for name in ('react', 'react-dom', 'scheduler'):
            directory = root / 'frontend/node_modules' / name
            metadata = json.loads((directory / 'package.json').read_text())
            expected = lock['packages']['node_modules/' + name]
            if metadata['version'] != expected['version']:
                issues.append(f'Installed runtime version drift: {name}')
            notices = [p for p in directory.iterdir() if p.is_file() and p.name.lower().startswith(('license', 'copying'))]
            if not notices or not any(p.stat().st_size > 100 for p in notices):
                issues.append(f'Missing installed runtime license text: {name}')
    return {'status': 'failed' if issues else 'passed', 'source_files_checked': len(names),
            'dependency_records': len(records), 'font_notices': len(inventory['fonts']),
            'project_license': 'AGPL-3.0-only', 'issues': issues,
            'scope': 'Current release tree, high-confidence credential patterns and recorded license metadata; not full Git history or legal review'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--installed-frontend', action='store_true')
    args = parser.parse_args()
    try:
        report = check(args.root, args.installed_frontend)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(f'Release checks incomplete: {error}', file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(bool(report['issues']))


if __name__ == '__main__':
    sys.exit(main())

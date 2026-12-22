#!/usr/bin/env python3
"""Explicit online OSV advisory check for pinned public dependency metadata."""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = 'https://api.osv.dev/v1/querybatch'
INPUTS = ('frontend/package-lock.json', 'requirements-ci.txt', 'config/release-dependencies.json')
MAX_BYTES = 4 * 1024 * 1024
BATCH_SIZE = 100
POLICY_INPUTS = ('frontend/package.json', 'frontend/package-lock.json',
                 'frontend/.node-version', '.github/workflows/ui-tests.yml',
                 'scripts/prepare_npm_ci.py')
WORDNET_DATA = {
    'ecosystem': 'lexical-data', 'name': 'princeton-wordnet-nouns', 'version': '3.0',
    'scope': 'optional-runtime-data', 'license': 'WordNet',
    'license_source': 'https://wordnet.princeton.edu/license-and-commercial-use',
    'notice': 'docs/third-party/WordNet-LICENSE.txt',
    'notice_sha256': '49b6785d639f9f5b7e8ffc84aed2708c337e57f77d2f3b15cc78a0cc730b7fe9',
}


class AuditError(ValueError):
    pass


def _package(ecosystem, name, version):
    if ecosystem not in ('npm', 'PyPI') or not isinstance(name, str) or not isinstance(version, str):
        raise AuditError('Dependencies require npm/PyPI names and exact versions')
    if ecosystem == 'PyPI':
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', name):
            raise AuditError('Invalid PyPI package name')
        name = re.sub(r'[-_.]+', '-', name).lower()
    elif not re.fullmatch(r'(?:@[a-z0-9._-]+/)?[a-z0-9][a-z0-9._-]*', name):
        raise AuditError('Invalid npm package name')
    if not re.fullmatch(r'[0-9][A-Za-z0-9.!+_-]*', version):
        raise AuditError('Dependencies must have exact registry versions, not URLs or ranges')
    return ecosystem, name, version


def _python_requirements(text):
    logical = ''
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        continued = line.endswith('\\')
        logical += ' ' + (line[:-1] if continued else line)
        if continued:
            continue
        match = re.fullmatch(r'\s*([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;]+)((?:\s+--hash=sha256:[0-9a-f]{64})*)\s*', logical)
        if not match:
            raise AuditError('CI requirements must contain only exact pins and SHA-256 hashes')
        yield _package('PyPI', match[1], match[2])
        logical = ''
    if logical:
        raise AuditError('Incomplete requirements continuation')


def _operational_package(root, item):
    """Exclude only the verified noun data asset, never unknown ecosystems/code."""
    if not isinstance(item, dict):
        raise AuditError('Malformed operational dependency record')
    if item.get('ecosystem') == 'lexical-data':
        if item != WORDNET_DATA:
            raise AuditError('Unrecognized lexical-data dependency record')
        notice = _relative_file(root, item['notice'])
        with notice.open('rb') as stream:
            raw = stream.read(MAX_BYTES + 1)
        if hashlib.sha256(raw).hexdigest() != WORDNET_DATA['notice_sha256']:
            raise AuditError('Lexical-data license notice differs from the reviewed asset')
        return None  # WordNet noun data has no npm/PyPI registry coordinate.
    return _package(item.get('ecosystem'), item.get('name'), item.get('version'))


def inventory(root):
    inputs, data = {}, {}
    for relative in INPUTS:
        raw = (Path(root) / relative).read_bytes()
        if len(raw) > MAX_BYTES:
            raise AuditError('Dependency input exceeds the size limit')
        inputs[relative] = hashlib.sha256(raw).hexdigest()
        data[relative] = raw.decode('utf-8')
    lock = json.loads(data[INPUTS[0]])
    if not isinstance(lock, dict) or lock.get('lockfileVersion') not in (2, 3) or not isinstance(lock.get('packages'), dict):
        raise AuditError('Expected an npm v2/v3 package lock')
    packages = set()
    for location, metadata in lock['packages'].items():
        if location == '':
            continue  # The private application itself is not a registry dependency.
        if not isinstance(location, str) or not location.startswith('node_modules/') or not isinstance(metadata, dict) or metadata.get('link'):
            raise AuditError('Unsupported linked or malformed npm dependency')
        name = metadata.get('name', location.rsplit('node_modules/', 1)[-1])
        packages.add(_package('npm', name, metadata.get('version')))
    packages.update(_python_requirements(data[INPUTS[1]]))
    runtime = json.loads(data[INPUTS[2]])
    if not isinstance(runtime, dict) or runtime.get('schema_version') != 1 or not isinstance(runtime.get('packages'), list):
        raise AuditError('Expected schema-1 operational dependency records')
    for item in runtime['packages']:
        coordinate = _operational_package(root, item)
        if coordinate is not None:
            packages.add(coordinate)
    if not packages:
        raise AuditError('Dependency inventory is empty')
    return inputs, [{'package': {'ecosystem': ecosystem, 'name': name}, 'version': version}
                    for ecosystem, name, version in sorted(packages)]


def _tls_context():
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def query_batch(queries):
    request = Request(ENDPOINT, data=json.dumps({'queries': queries}).encode(),
                      headers={'Content-Type': 'application/json', 'User-Agent': 'OfflineKit-release-audit/1'},
                      method='POST')
    with urlopen(request, timeout=45, context=_tls_context()) as response:
        if response.geturl() != ENDPOINT or response.status != 200:
            raise AuditError('Unexpected advisory service response or redirect')
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise AuditError('Advisory response exceeds the size limit')
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {'results'} or not isinstance(data['results'], list) or len(data['results']) != len(queries):
        raise AuditError('Advisory response is incomplete or malformed')
    for result in data['results']:
        if (not isinstance(result, dict) or set(result) - {'vulns', 'next_page_token'} or
                ('next_page_token' in result and result['next_page_token'] != '') or
                not isinstance(result.get('vulns', []), list)):
            raise AuditError('Advisory result is incomplete, paginated, or malformed')
        for vuln in result.get('vulns', []):
            if not isinstance(vuln, dict) or not isinstance(vuln.get('id'), str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9:._-]{0,199}', vuln['id']):
                raise AuditError('Advisory identifier is missing or malformed')
    return data['results']


def _relative_file(root, relative):
    if (not isinstance(relative, str) or not relative or relative.startswith('/') or
            '\\' in relative or any(part in ('', '.', '..') for part in relative.split('/'))):
        raise AuditError('Review evidence must use a confined relative path')
    path = Path(root) / relative
    if not path.resolve().is_relative_to(Path(root).resolve()):
        raise AuditError('Review evidence escapes the checkout')
    return path


def apply_review(root, report, policy_path):
    """Classify only exact build-tool matches with current, bound reachability evidence."""
    policy = json.loads(Path(policy_path).read_text())
    if (not isinstance(policy, dict) or policy.get('schema_version') != 1 or
            policy.get('scope') != 'build-tool-npm' or not isinstance(policy.get('reviews'), list)):
        raise AuditError('Malformed dependency applicability review')
    try:
        expires = date.fromisoformat(policy['expires_at'])
        reviewed = date.fromisoformat(policy['reviewed_at'])
    except (KeyError, TypeError, ValueError) as exc:
        raise AuditError('Review dates are missing or malformed') from exc
    today = datetime.now(timezone.utc).date()
    if reviewed > today or today > expires or expires < reviewed or (expires - reviewed).days > 31:
        raise AuditError('Dependency applicability review is expired or outside its bounded review window')
    bound = policy.get('bound_inputs_sha256')
    if not isinstance(bound, dict) or set(bound) != set(POLICY_INPUTS):
        raise AuditError('Review must bind the frontend inputs, Node version, CI build workflow and npm bootstrap helper')
    for relative, digest in bound.items():
        if hashlib.sha256((Path(root) / relative).read_bytes()).hexdigest() != digest:
            raise AuditError('Reviewed build inputs changed; recheck advisory reachability')
    for relative, digest in report['input_sha256'].items():
        if hashlib.sha256((Path(root) / relative).read_bytes()).hexdigest() != digest:
            raise AuditError('Dependency inputs changed during the advisory lookup')
    tool = policy.get('tool')
    if (not isinstance(tool, dict) or tool.get('name') != 'npm' or
            not isinstance(tool.get('version'), str) or
            not isinstance(tool.get('artifact_sha256'), str) or
            not re.fullmatch(r'[0-9a-f]{64}', tool['artifact_sha256'])):
        raise AuditError('Review requires the exact npm tool version and artifact hash')
    package = json.loads((Path(root) / 'frontend/package.json').read_text())
    if package.get('packageManager') != 'npm@' + tool['version'] or package.get('workspaces'):
        raise AuditError('Reviewed npm version or non-workspace build scope changed')
    if package.get('scripts') != {'build': 'tsc --noEmit && vite build'}:
        raise AuditError('Reviewed frontend command set changed')
    for filename in ('config/provisioning.json', 'config/provisioning-m1.json'):
        manifest = json.loads((Path(root) / filename).read_text())
        matches = [item for item in manifest.get('artifacts', []) if item.get('id') == 'npm-cli']
        if len(matches) != 1 or any(matches[0].get(key) != value for key, value in (
                ('version', tool['version']), ('path', tool.get('artifact_path')),
                ('sha256_local', tool['artifact_sha256']))):
            raise AuditError('Provisioned npm artifact differs from the reviewed tool')
    artifact = _relative_file(root, tool.get('artifact_path'))
    if artifact.exists() and hashlib.sha256(artifact.read_bytes()).hexdigest() != tool['artifact_sha256']:
        raise AuditError('Staged npm artifact differs from the reviewed bytes')
    evidence = policy.get('evidence')
    if not isinstance(evidence, dict):
        raise AuditError('Reachability proof is required')
    raw = _relative_file(root, evidence.get('path')).read_bytes()
    if hashlib.sha256(raw).hexdigest() != evidence.get('sha256'):
        raise AuditError('Reachability evidence hash changed')
    proof = json.loads(raw)
    expected_commands = {
        'offline': [['npm', 'ci', '--ignore-scripts', '--offline', '--no-audit', '--no-fund'],
                    ['npm', 'run', 'build']],
        'online': [['npm', 'ci', '--ignore-scripts', '--no-audit', '--no-fund'],
                   ['npm', 'run', 'build']],
    }
    if (proof.get('npm') != tool['version'] or
            proof.get('node') != (Path(root) / 'frontend/.node-version').read_text().strip().removeprefix('v') or
            proof.get('frontend_inputs_sha256') != {name: bound['frontend/' + name] for name in ('package.json', 'package-lock.json')}):
        raise AuditError('Reachability evidence does not establish the reviewed build inputs')
    executions = proof.get('executions')
    if not isinstance(executions, dict) or set(executions) != set(expected_commands):
        raise AuditError('Both exact online CI and offline rebuild reachability proofs are required')
    for mode, commands in expected_commands.items():
        run = executions[mode]
        if (not isinstance(run, dict) or run.get('observed_instrumented_calls') != [] or
                type(run.get('observed_glob_minimatch_module_loads')) is not int or run['observed_glob_minimatch_module_loads'] < 1 or
                not {'glob.glob', 'Minimatch', 'minimatch.minimatch'}.issubset(run.get('positive_control_kinds', [])) or
                not isinstance(run.get('commands'), list) or
                [c.get('command') for c in run['commands']] != commands or
                any(c.get('exit_code') != 0 for c in run['commands']) or
                (mode == 'online' and run.get('fresh_empty_cache') is not True)):
            raise AuditError('Reachability evidence does not establish both reviewed command paths')
    runtime = json.loads((Path(root) / INPUTS[2]).read_text())
    scopes = {}
    for item in runtime['packages']:
        coordinate = _operational_package(root, item)
        if coordinate is not None:
            scopes.setdefault(coordinate, set()).add(item.get('scope'))
    lock = json.loads((Path(root) / INPUTS[0]).read_text())
    frontend = {_package('npm', meta.get('name', path.rsplit('node_modules/', 1)[-1]), meta.get('version'))
                for path, meta in lock['packages'].items() if path}
    reviews = {}
    for item in policy['reviews']:
        if not isinstance(item, dict) or item.get('classification') != 'reviewed_unreachable' or not item.get('rationale'):
            raise AuditError('Malformed advisory applicability entry')
        coordinate = _package(item.get('ecosystem'), item.get('name'), item.get('version'))
        source_evidence = item.get('callpath_evidence')
        if not isinstance(source_evidence, dict) or not isinstance(source_evidence.get('sha256'), str):
            raise AuditError('Advisory review requires bound callpath evidence')
        source_bytes = _relative_file(root, source_evidence.get('path')).read_bytes()
        if hashlib.sha256(source_bytes).hexdigest() != source_evidence['sha256']:
            raise AuditError('Advisory callpath evidence changed')
        source_proof = json.loads(source_bytes)
        if (source_proof.get('package') != f'{coordinate[1]}@{coordinate[2]}' or
                source_proof.get('advisory_id') != item.get('advisory_id') or
                source_proof.get('npm_archive_sha256') != tool['artifact_sha256'] or
                source_proof.get('reviewed_commands') != expected_commands):
            raise AuditError('Advisory callpath evidence does not match the reviewed tool and commands')
        if coordinate[0] != 'npm' or scopes.get(coordinate) != {'build-tool-npm'} or coordinate in frontend:
            raise AuditError('Review applies only to exclusive npm build-tool inventory entries')
        key = (*coordinate, item.get('advisory_id'))
        if not isinstance(key[-1], str) or key in reviews:
            raise AuditError('Review must identify unique exact advisory IDs')
        reviews[key] = item
    classifications = []
    for query, result in zip(report['queries'], report['results']):
        coordinate = _package(query['package']['ecosystem'], query['package']['name'], query['version'])
        for vuln in result.get('vulns', []):
            reviewed_match = (*coordinate, vuln['id']) in reviews
            classifications.append({'package': query['package'], 'version': query['version'],
                'advisory_id': vuln['id'],
                'classification': 'reviewed_unreachable' if reviewed_match else 'blocking'})
    report['applicability_review'] = {'expires_at': policy['expires_at'],
        'policy_sha256': hashlib.sha256(Path(policy_path).read_bytes()).hexdigest(),
        'tool': tool, 'evidence': evidence, 'classifications': classifications}
    blockers = sum(item['classification'] == 'blocking' for item in classifications)
    report['blocking_matches'] = blockers
    if classifications and not blockers:
        report['status'] = 'no_applicable_advisories_with_reviewed_tool_matches'
    return int(bool(blockers))


def audit(root, *, online=False, policy=None, picomatch_online=None, picomatch_offline=None):
    report = {'schema_version': 1, 'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'service': ENDPOINT, 'status': 'incomplete',
              'scope': 'Pinned npm, CI Python and recorded operational registry packages; public names/versions only; verified WordNet noun data excluded from OSV queries'}
    try:
        report['input_sha256'], report['queries'] = inventory(root)
        if not online:
            raise AuditError('Pass --online to send public package names and versions to OSV')
        report['results'] = []
        for offset in range(0, len(report['queries']), BATCH_SIZE):
            report['results'].extend(query_batch(report['queries'][offset:offset + BATCH_SIZE]))
        report['advisory_matches'] = sum(len(result.get('vulns', [])) for result in report['results'])
        report['status'] = 'advisories_found' if report['advisory_matches'] else 'no_known_advisories'
        report['limitations'] = 'A point-in-time advisory lookup is not proof that dependencies are vulnerability-free.'
        status = apply_review(root, report, policy) if policy else int(bool(report['advisory_matches']))
        if picomatch_online is not None or picomatch_offline is not None:
            if not policy or picomatch_online is None or picomatch_offline is None:
                raise AuditError('Both enforced Picomatch builds and an applicability policy are required')
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import verify_picomatch_build
            status = verify_picomatch_build.apply(root, report, picomatch_online, picomatch_offline)
        return report, status
    except (AuditError, OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError, HTTPError, URLError) as exc:
        # Avoid serializing response bodies, URLs supplied by an error, or local paths.
        report['error'] = str(exc) if isinstance(exc, AuditError) else 'Dependency input or advisory request failed; audit incomplete'
        report['status'] = 'incomplete'
        return report, 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--online', action='store_true', help='Send public names/versions to OSV over verified HTTPS')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--policy', type=Path, help='Apply an exact, expiring build-tool reachability review; raw findings remain')
    parser.add_argument('--picomatch-online-build', type=Path)
    parser.add_argument('--picomatch-offline-build', type=Path)
    args = parser.parse_args(argv)
    report, status = audit(args.root, online=args.online, policy=args.policy,
                           picomatch_online=args.picomatch_online_build,
                           picomatch_offline=args.picomatch_offline_build)
    encoded = json.dumps(report, indent=2) + '\n'
    if args.output is None:
        print(encoded, end='')
    else:
        temporary = None
        try:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', dir=args.output.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, args.output)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        # CI saves the full report, but must also expose why its step failed.
        print(json.dumps({key: report[key] for key in
                          ('status', 'advisory_matches', 'blocking_matches', 'error')
                          if key in report}))
    return status


if __name__ == '__main__':
    sys.exit(main())

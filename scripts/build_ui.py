#!/usr/bin/env python3
"""Build with an isolated verified npm and enforced Picomatch restriction.

Offline by default. --online explicitly downloads the pinned npm archive and
locked dependencies. No installed host npm or runtime package is modified.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

import picomatch_guard as guard
import prepare_npm_ci as npm

ROOT = Path(__file__).resolve().parents[1]
BOUND_INPUTS = ('frontend/reader/build.mjs', 'frontend/reader/engine.js', 'frontend/vendor/foliate-js/PROVENANCE.json', 'frontend/package.json', 'frontend/package-lock.json', 'frontend/.node-version',
                'frontend/vite.config.ts', 'Makefile', '.github/workflows/ui-tests.yml',
                '.github/workflows/dependency-audit.yml', 'scripts/build_ui.py',
                'scripts/picomatch_guard.py', 'scripts/prepare_npm_ci.py', 'scripts/qualify_npm.py',
                'config/npm-toolchain-components.json', 'scripts/npm-toolchain/pacote-extract.js',
                'scripts/audit_dependencies.py', 'scripts/verify_picomatch_build.py',
                'config/picomatch-mitigation.json', 'tests/ui/check_picomatch_guard.cjs',
                'tests/test_picomatch_guard.py', 'docs/evidence/maps/map01/npm-reachability-hook.cjs')


def bindings(root):
    result = {}
    for name in BOUND_INPUTS:
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('Linked build input')
        result[name] = guard.sha(path.read_bytes())
    return result


def verify_npm(work, root, spec):
    """Verify the complete extracted CLI, not only its modified parser."""
    data = (work / 'npm-qualified.tar').read_bytes()
    record = npm.artifact_record(root)
    if guard.sha(data) != record['qualified_sha256']:
        raise ValueError('npm archive changed')
    expected = {}
    modified = 'package/' + spec['copies']['npm']['path'] + '/lib/parse.js'
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:*') as archive:
        for member in archive.getmembers():
            if member.isfile():
                raw = archive.extractfile(member).read()
                if member.name == modified:
                    raw = guard.restricted(raw)
                expected[member.name] = guard.sha(raw)
    if guard.files(work / 'npm') != expected:
        raise ValueError('Extracted npm CLI is missing, unguarded or altered')
    return guard.enforce(work / 'npm/package', 'npm', spec)


def node_version(node, root):
    expected = 'v' + (root / 'frontend/.node-version').read_text().strip()
    if subprocess.check_output([node, '--version'], text=True, timeout=10).strip() != expected:
        raise ValueError('Wrong Node version; see docs/OFFLINE_REBUILD.md')


def build(root, work, cache, *, online=False, archive=None, review_modes=()):
    root = root.resolve()
    from verify_picomatch_build import review
    review(root)  # Expired or changed mitigation inputs must block offline builds too.
    node = shutil.which('node')
    if not node:
        raise ValueError('Node is unavailable')
    node_version(node, root)
    work = Path(os.path.abspath(work))
    npm.require_new_destination(work)
    work.mkdir()
    spec = guard.load_spec(root)
    initial = bindings(root)
    cache = cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    fresh = not any(cache.iterdir())
    if online and not fresh:
        raise ValueError('Online evidence requires a fresh empty npm cache')
    record = npm.artifact_record(root)
    data = npm.qualified_data(root, record, online=online, archive=archive)
    (work / 'npm-qualified.tar').write_bytes(data)
    cli = npm.unpack(data, {**record, 'sha256_local': record['qualified_sha256']}, work / 'npm')
    npm_package = guard.enforce(work / 'npm/package', 'npm', spec, apply=True)
    verify_npm(work, root, spec)
    guard.probe(node, npm_package, root)
    (work / 'user.conf').write_text('')
    (work / 'global.conf').write_text('')
    env = {k: v for k, v in os.environ.items()
           if not k.lower().startswith('npm_config_') and k not in ('NODE_OPTIONS', 'NODE_PATH')}
    env.update(NPM_CONFIG_CACHE=str(cache), NPM_CONFIG_USERCONFIG=str(work / 'user.conf'),
               NPM_CONFIG_GLOBALCONFIG=str(work / 'global.conf'))
    if (root / 'frontend/.npmrc').exists():
        raise ValueError('Unreviewed frontend npm configuration')
    hook = root / 'docs/evidence/maps/map01/npm-reachability-hook.cjs'
    env['NODE_OPTIONS'] = '--require=' + json.dumps(str(hook))
    env['MAP_HOOK_LOG'] = str(work / 'positive.jsonl')
    controls = "const p=process.argv[1]; const m=require(p+'/node_modules/minimatch'); new m.Minimatch('x'); m.minimatch('x','x'); require(p+'/node_modules/glob').glob('OFFLINE_KIT_POSITIVE_CONTROL_NO_MATCH');"
    subprocess.run([node, '-e', controls, str(work / 'npm/package')], env=env, check=True, timeout=15)
    positive = {v['name'] for v in map(json.loads, (work / 'positive.jsonl').read_text().splitlines()) if v['kind'] == 'call'}
    if not {'minimatch.Minimatch', 'minimatch.minimatch', 'glob.glob'} <= positive:
        raise ValueError('Missing reachability positive controls')
    env['MAP_HOOK_LOG'] = str(work / 'calls.jsonl')
    commands = []

    def run(command, frontend_ready=False):
        verify_npm(work, root, spec)
        if frontend_ready:
            guard.probe(node, guard.enforce(root / 'frontend', 'frontend', spec), root)
        subprocess.run(command, cwd=root / 'frontend', env=env, check=True, timeout=600)
        verify_npm(work, root, spec)
        if frontend_ready:
            guard.enforce(root / 'frontend', 'frontend', spec)
        commands.append({'command': command[1:], 'exit_code': 0})

    install = [node, str(cli), 'ci', '--ignore-scripts']
    if not online:
        install.append('--offline')
    run(install + ['--no-audit', '--no-fund'])
    guard.enforce(root / 'frontend', 'frontend', spec, apply=True)
    run([node, str(cli), 'run', 'build'], True)
    for mode in review_modes:
        if mode not in ('review', 'screen-review', 'brand-review'):
            raise ValueError('Unreviewed build mode')
        run([node, str(root / 'frontend/node_modules/vite/bin/vite.js'), 'build', '--mode', mode], True)
    observed = [json.loads(v) for v in (work / 'calls.jsonl').read_text().splitlines()]
    if any(v['kind'] == 'call' for v in observed) or not any(v['kind'] == 'load' for v in observed):
        raise ValueError('npm glob/minimatch reachability changed')
    if initial != bindings(root):
        raise ValueError('Build inputs changed during execution')
    result = {'schema_version': 1, 'mode': 'online' if online else 'offline',
              'status': 'passed', 'fresh_empty_cache': fresh, 'bound_inputs_sha256': initial,
              'commands': commands, 'review_modes': list(review_modes),
              'reachability': {'calls': [], 'loads': sum(v['kind'] == 'load' for v in observed),
                               'positive_controls': sorted(positive)}}
    (work / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print('Verified restricted UI build passed: ' + result['mode'])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--online', action='store_true')
    parser.add_argument('--work-dir', type=Path)
    parser.add_argument('--cache', type=Path, default=Path(os.environ.get('NPM_CONFIG_CACHE', Path.home() / '.npm')))
    parser.add_argument('--npm-archive', type=Path, default=os.environ.get('OFFLINE_KIT_NPM_ARCHIVE'))
    parser.add_argument('--review-mode', action='append', default=[])
    args = parser.parse_args()
    if args.work_dir:
        build(args.root, args.work_dir, args.cache, online=args.online, archive=args.npm_archive, review_modes=args.review_mode)
    else:
        with tempfile.TemporaryDirectory(prefix='offline-kit-ui-') as temporary:
            build(args.root, Path(temporary).resolve() / 'build', args.cache, online=args.online,
                  archive=args.npm_archive, review_modes=args.review_mode)


if __name__ == '__main__':
    main()

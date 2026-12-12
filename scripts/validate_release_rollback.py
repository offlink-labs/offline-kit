#!/usr/bin/env python3
"""Rehearse a pinned local code rollback using synthetic data, never a live checkout.

Uses the bundled, hash-verified source fixture by default, so a fresh repository
does not need the original Git history. Explicit local commit IDs remain supported.
No fetch, reset, installation, service launch or network request.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Export specific application manifests and the two synthetic search indexes.
CODE_PATHS = ('scripts', 'src', 'schemas', 'bootstrap.sh', 'Makefile',
              'config/map-regions.json', 'config/app-metadata.json', 'packages/contracts/category-formats.json', 'config/map-viewer.json',
              'config/bergamot-assets.json', 'packages/contracts/library-lookups.json',
              'config/map-gazetteer.json', 'config/map-places.json', 'config/map-package-catalog.json',
              'config/maps/fixtures/atlanta-demo-v1.mapindex', 'config/maps/fixtures/atlanta-demo-v2.mapindex')


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def require(condition, message='Rollback compatibility check failed'):
    if not condition:
        raise AssertionError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(root):
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('Release source snapshots must not contain symlinks')
        if path.is_file():
            result[path.relative_to(root).as_posix()] = digest(path)
    return result


def verify_snapshot(root, expected):
    if inventory(root) != expected:
        raise ValueError('Release source snapshot changed; refusing execution')


def export_baseline(root, revision, target):
    if revision == 'fixture':
        return export_fixture_baseline(root, target)
    if not re.fullmatch(r'[a-fA-F0-9]{7,40}', revision):
        raise ValueError('Use a reviewed hexadecimal local baseline commit ID')
    commit = git(root, 'rev-parse', '--verify', revision + '^{commit}').decode().strip()
    git(root, 'merge-base', '--is-ancestor', commit, 'HEAD')
    # Older releases predate the map manifest. Archive only paths present in
    # that revision while retaining the same explicit application allowlist.
    names = git(root, 'ls-tree', '-r', '--name-only', '-z', commit, '--', *CODE_PATHS)
    paths = [name for name in names.decode().split('\0') if name]
    if not paths:
        raise ValueError('Baseline contains no application source')
    archive = git(root, 'archive', '--format=tar', commit, '--', *paths)
    target.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:') as source:
        for member in source.getmembers():
            relative = PurePosixPath(member.name)
            if (relative.is_absolute() or '..' in relative.parts or
                    (not member.isdir() and not member.isfile())):
                raise ValueError('Unsupported member in trusted Git source archive')
            path = target.joinpath(*relative.parts)
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with source.extractfile(member) as handle:
                    path.write_bytes(handle.read())
                path.chmod(member.mode & 0o777)
    return commit, inventory(target)


def export_fixture_baseline(root, target):
    """Verify a bounded, source-only baseline before extracting or executing it."""
    fixture = root / 'tests/fixtures/rollback-baseline'
    manifest = json.loads(fixture.with_suffix('.json').read_text())
    archive = fixture.with_suffix('.tar.gz').read_bytes()
    expected = manifest.get('files')
    if (manifest.get('schema_version') != 1 or not isinstance(expected, dict) or
            not expected or len(expected) > 1000 or len(archive) > 10_000_000 or
            hashlib.sha256(archive).hexdigest() != manifest.get('archive_sha256') or
            not re.fullmatch(r'[a-f0-9]{40}', manifest.get('source_commit', ''))):
        raise ValueError('Invalid rollback fixture manifest or archive digest')
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as source:
        members = source.getmembers()
        names = [member.name for member in members]
        if (len(names) != len(set(names)) or set(names) != set(expected) or
                sum(member.size for member in members) > 50_000_000):
            raise ValueError('Invalid rollback fixture member inventory')
        for member in members:
            path = PurePosixPath(member.name)
            if (not member.isfile() or path.is_absolute() or '..' in path.parts or
                    not any(member.name == allowed or member.name.startswith(allowed + '/')
                            for allowed in CODE_PATHS)):
                raise ValueError('Unsafe rollback fixture member')
        target.mkdir()
        for member in members:
            path = target.joinpath(*PurePosixPath(member.name).parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source.extractfile(member).read())
            path.chmod(member.mode & 0o777)
    verify_snapshot(target, expected)
    return manifest['source_commit'], expected


def export_candidate(root, target):
    # Tracked application source only. Personal files and generated artifacts
    # cannot enter this snapshot, even if they live alongside the checkout.
    names = git(root, 'ls-files', '-z', '--', *CODE_PATHS).decode().split('\0')
    target.mkdir()
    for name in filter(None, names):
        source = root / name
        node = root
        for component in Path(name).parts:
            node = node / component
            if node.is_symlink():
                raise ValueError('Candidate code must not contain symlinks')
        if not source.exists():  # A reviewed working-tree deletion.
            continue
        if not source.is_file():
            raise ValueError('Candidate source must contain regular files')
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return inventory(target)


def worker(source, workspace, phase, state_file):
    """Execute each version in a fresh interpreter to avoid cached module reuse."""
    sys.path.insert(0, str(source / 'scripts'))
    sys.path.insert(0, str(source / 'src'))
    import importlib.util
    spec = importlib.util.spec_from_file_location('rollback_index', source / 'scripts/index.py')
    index = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(index)
    index.ROOT, index.DB = workspace, workspace / 'index/catalog.sqlite'
    with contextlib.redirect_stdout(io.StringIO()):
        if index.scan():
            raise AssertionError('Synthetic catalog rebuild failed')
        if index.verify():
            raise AssertionError('Synthetic catalog hash verification failed')
        with contextlib.redirect_stdout(io.StringIO()) as output:
            if index.search('rollback', json_output=True):
                raise AssertionError('Synthetic search failed')
    rows = json.loads(output.getvalue())
    if len(rows) != 2:
        raise AssertionError('Expected two searchable original sources')

    from fastapi.testclient import TestClient
    from offline_kit.web import create_app
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    import inspect
    credentials = {'login_password': 'fixture-only'} if 'login_password' in inspect.signature(create_app).parameters else {}
    app = create_app(workspace, **credentials, answer_responder=lambda *_: ('Synthetic cited answer.', ['knowledge/reference.txt']),
                     model_probe=lambda _: True, model_list_probe=lambda: ['fixture:1b'])
    expected_before = {'baseline': 0, 'candidate': 2, 'rollback': 4}[phase]
    with TestClient(app, base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='}) as client:
        token = client.get('/api/session').json()['csrf_token']
        headers = {'Origin': 'http://127.0.0.1', 'X-CSRF-Token': token}
        if state:
            prior = client.get('/api/conversations/' + state['conversation_id'])
            require(prior.status_code == 200)
            messages = prior.json()['messages']
            require(len(messages) == expected_before)
            require([{key: message[key] for key in ('role', 'text', 'citations')}
                     for message in messages] == state['expected_messages'])
            require(messages[0]['text'] == 'Synthetic baseline rollback question')
            require(messages[1]['text'] == 'Synthetic cited answer.')
            require(messages[1]['citations'] == ['knowledge/reference.txt'])
        payload = {'prompt': 'Synthetic ' + phase + ' rollback question'}
        if state:
            payload['conversation_id'] = state['conversation_id']
        response = client.post('/api/chat', headers=headers, json=payload)
        require(response.status_code == 200, response.text)
        require(response.headers['cache-control'] == 'no-store')
        state['conversation_id'] = response.json()['conversation_id']
        history = client.get('/api/conversations/' + state['conversation_id'])
        require(history.status_code == 200)
        require(len(history.json()['messages']) == expected_before + 2)
        require(history.headers['cache-control'] == 'no-store')
        transcript = [{key: message[key] for key in ('role', 'text', 'citations')}
                      for message in history.json()['messages']]
        require(transcript[:-2] == state.get('expected_messages', []))
        require(transcript[-2:] == [
            {'role': 'user', 'text': payload['prompt'], 'citations': []},
            {'role': 'assistant', 'text': 'Synthetic cited answer.', 'citations': ['knowledge/reference.txt']}])
        state['expected_messages'] = transcript
        if phase == 'candidate':
            changed = client.put('/api/settings', headers=headers, json={'display_name': 'Synthetic user', 'retention_days': 30})
            require(changed.status_code == 200)
        if phase == 'rollback':
            settings = client.get('/api/settings').json()
            require(settings['display_name'] == 'Synthetic user')
            require(settings['retention_days'] == 30)
    state_file.write_text(json.dumps(state))
    return {'phase': phase, 'catalog_sources': len(rows), 'messages_after': expected_before + 2,
            'chat_and_history_no_store': True, 'catalog_hash_verification': 'passed',
            'prior_conversation_and_settings_readable': True}


def rehearse(root, baseline, parent=None, python=sys.executable):
    root = root.resolve(strict=True)
    # tempfile chooses an unused directory. No caller-supplied active workspace
    # or existing rollback directory can be replaced by this validation command.
    with tempfile.TemporaryDirectory(prefix='offline-kit-rollback-', dir=parent) as directory:
        scratch = Path(directory).resolve()
        old, candidate = scratch / 'baseline-code', scratch / 'candidate-code'
        commit, old_files = export_baseline(root, baseline, old)
        candidate_files = export_candidate(root, candidate)
        workspace = scratch / 'synthetic workspace'
        for folder in ('knowledge', 'projects/demo', 'config', 'index', 'models/ollama/blobs'):
            (workspace / folder).mkdir(parents=True, exist_ok=True)
        (workspace / 'knowledge/reference.txt').write_text('Rollback reference: synthetic original source.\n')
        (workspace / 'projects/demo/note.txt').write_text('Rollback project: preserve this original.\n')
        (workspace / 'config/ai.json').write_text(json.dumps({'rag': {'default_model': 'fixture:1b', 'ollama_host': '127.0.0.1:11435'}}))
        (workspace / 'index/library-state.json').write_text('{"state_schema_version": 2, "assets": {}}\n')
        model = 'models/ollama/blobs/synthetic-model'
        (workspace / model).write_bytes(b'alpha upgrade model sentinel')
        protected = {name: digest(workspace / name) for name in (
            'knowledge/reference.txt', 'projects/demo/note.txt', 'config/ai.json', 'index/library-state.json', model)}
        state_file = scratch / 'synthetic-control.json'
        phases = []
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
        # Prevent Python socket connections even without an OS network sandbox;
        # TestClient uses an in-process ASGI transport, so no listener is required.
        guard = scratch / 'python-guard'
        guard.mkdir()
        (guard / 'sitecustomize.py').write_text(
            "import socket\ndef denied(*a, **k): raise RuntimeError('network forbidden in rollback rehearsal')\n"
            "socket.socket.connect=denied\nsocket.socket.connect_ex=denied\nsocket.create_connection=denied\n")
        env['PYTHONPATH'] = str(guard)
        for phase, code, expected in (('baseline', old, old_files), ('candidate', candidate, candidate_files), ('rollback', old, old_files)):
            verify_snapshot(code, expected)
            if phase == 'rollback':
                # Only the derived catalog is retired, keeping original content,
                # configuration, download metadata and private UI history in place.
                (workspace / 'index/catalog.sqlite').rename(scratch / 'candidate-catalog.sqlite')
            result = subprocess.run([python, str(Path(__file__).resolve()), '--worker', str(code),
                str(workspace), phase, str(state_file)], cwd=scratch, env=env,
                check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
            if result.returncode:
                raise RuntimeError(f"{phase} worker failed: {result.stderr}")
            phases.append(json.loads(result.stdout))
            require(all(digest(workspace / name) == value for name, value in protected.items()),
                    "Original source/configuration/download metadata changed")
        # A corrupted rollback artifact must fail validation before any execution.
        altered = old / 'bootstrap.sh'
        altered.write_bytes(altered.read_bytes() + b'\n# corrupted fixture\n')
        try:
            verify_snapshot(old, old_files)
        except ValueError:
            corruption_rejected = True
        else:
            raise AssertionError('Corrupt source snapshot was accepted')
        return {'status': 'passed', 'baseline_commit': commit,
                'baseline_source': 'bundled verified fixture' if baseline == 'fixture' else 'local Git commit',
                'candidate_base_commit': git(root, 'rev-parse', 'HEAD').decode().strip(),
                'candidate_source_digest': hashlib.sha256(json.dumps(candidate_files, sort_keys=True).encode()).hexdigest(),
                'source_snapshot_files': {'baseline': len(old_files), 'candidate': len(candidate_files)},
                'source_manifests': {'baseline': old_files, 'candidate': candidate_files},
                'phases': phases, 'original_source_config_and_metadata_unchanged': True,
                'corrupt_source_snapshot_rejected': corruption_rejected,
                'candidate_catalog_retained_separately_before_rebuild': True,
                'private_ui_history_preserved_across_code_rollback': True,
                'network': 'Python connection calls denied; in-process ASGI only',
                'limitations': ['Synthetic workspace; no production deployment or physical disk recovery',
                    'One provided Python environment for both code revisions; no host-tool or dependency downgrade',
                    'Baseline must be reviewed before use: rollback can reintroduce older security defects',
                    'Compatibility established only for the exact recorded baseline/candidate source snapshots']}


def main():
    if len(sys.argv) == 6 and sys.argv[1] == '--worker':
        print(json.dumps(worker(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], Path(sys.argv[5]))))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--baseline', default='fixture',
                        help='Bundled fixture (default), or a reviewed local hexadecimal commit ID')
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--temporary-parent', type=Path)
    parser.add_argument('--python', default=sys.executable)
    args = parser.parse_args()
    # Report publication is exclusive; existing evidence must not be overwritten.
    if args.report.exists() or args.report.is_symlink():
        parser.error('Report already exists; choose a new filename')
    report = rehearse(args.root, args.baseline, args.temporary_parent, args.python)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open('x') as handle:
        json.dump(report, handle, indent=2)
        handle.write('\n')
    print('Rollback rehearsal passed:', args.report)


if __name__ == '__main__':
    main()

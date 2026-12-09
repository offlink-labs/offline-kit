"""Exercise a built launcher's setup protocol on a disposable external-SSD folder.

The application and live library are never modified. Requires diskutil access;
run outside the tool sandbox. Each operation uses the app's bundled interpreter.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def digest_files(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and not p.is_symlink()}


def validate(app, workspace_parent):
    resources = app / 'Contents/Resources'
    runtime = resources / 'python/bin/python3'
    script = resources / 'backend/scripts/workspace_setup.py'
    before = digest_files(resources)
    checks = {}
    with tempfile.TemporaryDirectory(prefix='mac012-workspace-fixture-', dir=workspace_parent) as temporary, \
         tempfile.TemporaryDirectory(prefix='mac012-host-fixture-') as host:
        parent = Path(temporary)
        sentinel = parent / 'unrelated.txt'
        sentinel.write_text('Preserve this existing file.\n')
        original = sentinel.read_bytes()
        env = {'PATH':'/usr/bin:/bin', 'HOME':host, 'TMPDIR':host, 'LANG':'C'}

        def request(body):
            response = subprocess.run([str(runtime), '-I', '-B', str(script)],
                                      input=json.dumps(body) + '\n', text=True,
                                      capture_output=True, cwd=host, env=env, timeout=30)
            messages = [json.loads(line) for line in response.stdout.splitlines() if line.strip()]
            finals = [message for message in messages if 'ok' in message]
            if len(finals) != 1:
                raise AssertionError('Setup did not return exactly one protocol result')
            assert response.returncode == (0 if finals[0]['ok'] else 1), 'Unexpected setup exit status'
            return finals[0], messages

        inspected, _ = request({'action':'inspect', 'path':str(parent)})
        assert inspected['ok'], inspected.get('error')
        info = inspected['result']
        assert info['filesystem'].lower() == 'apfs' and info['external'] is True
        checks['external_apfs_inspection'] = True
        assert sorted(p.name for p in parent.iterdir()) == ['unrelated.txt']
        checks['inspection_read_only'] = True
        bad, _ = request({'action':'create', 'parent':str(parent), 'name':'Rejected',
                          'expected_parent_identity':'[0,0,"wrong-volume"]'})
        assert bad['ok'] is False and not (parent / 'Rejected').exists()
        checks['parent_identity_rejected_before_write'] = True
        created, messages = request({'action':'create', 'parent':str(parent), 'name':'Fixture Kit é',
                                     'expected_parent_identity':info['parent_identity']})
        assert created['ok'], created.get('error')
        result = created['result']
        workspace = Path(result['workspace'])
        assert workspace == parent / 'Fixture Kit é' and result['state'] == 'ready'
        assert (workspace / 'kit.json').is_file() and (workspace / 'index/catalog.sqlite').is_file()
        checks['new_workspace_and_catalog'] = True
        opened, _ = request({'action':'open', 'path':str(workspace),
                             'expected_kit_id':result['kit_id'],
                             'expected_workspace_identity':result['workspace_identity']})
        assert opened['ok'] and opened['result']['kit_id'] == result['kit_id']
        checks['reopen_recognized_kit'] = True
        unchanged = digest_files(workspace)
        duplicate, _ = request({'action':'create', 'parent':str(parent), 'name':'Fixture Kit é',
                                'expected_parent_identity':info['parent_identity']})
        assert duplicate['ok'] is False and digest_files(workspace) == unchanged
        checks['collision_preserves_existing_kit'] = True
        wrong, _ = request({'action':'open', 'path':str(workspace), 'expected_kit_id':'wrong-kit'})
        assert wrong['ok'] is False and digest_files(workspace) == unchanged
        checks['remembered_kit_identity_rejected'] = True
        foreign = parent / 'Foreign folder'
        foreign.mkdir()
        (foreign / 'keep.txt').write_text('Existing unrelated content')
        refused, _ = request({'action':'open', 'path':str(foreign)})
        assert refused['ok'] is False and list(foreign.iterdir()) == [foreign / 'keep.txt']
        checks['foreign_folder_not_adopted'] = True
        assert sentinel.read_bytes() == original
        checks['unrelated_files_preserved'] = True
        checks['application_resources_unchanged'] = digest_files(resources) == before
        assert all(checks.values())
        return {'schema_version':1, 'passed':True, 'checks':checks,
                'runtime_version':'3.12.16', 'target':'development launcher setup protocol',
                'source_sha256':{name:digest for name,digest in before.items()
                                 if name.startswith('backend/')},
                'application_resources_sha256':hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest(),
                'notes':['All workspace changes confined to a temporary mounted-SSD fixture.',
                         'Native UI interaction is recorded separately.',
                         'No sample content installed in MAC-01.2.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, required=True)
    parser.add_argument('--workspace-parent', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = validate(args.app.resolve(strict=True), args.workspace_parent.resolve(strict=True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2) + '\n')
    print(json.dumps({'passed':result['passed'], 'checks':result['checks']}))


if __name__ == '__main__':
    main()

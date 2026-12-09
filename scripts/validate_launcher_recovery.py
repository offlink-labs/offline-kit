"""Exercise packaged shutdown/recovery using only a marked disposable workspace.

This simulates loss by renaming a newly created fixture directory. It does not
unmount/eject any volume and does not claim physical cable-removal acceptance.
Credentials, command lines and raw diagnostics stay out of the evidence report.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import urlsplit
import uuid

from validate_launcher_backend import Backend, http, inventory, listener_closed


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def validate(app, workspace_parent):
    resources = app / 'Contents/Resources'
    python = resources / 'python/bin/python3'
    before = inventory(resources)
    checks, children, secrets = {}, [], []
    with tempfile.TemporaryDirectory(prefix='mac015-recovery-fixture-', dir=workspace_parent) as temporary, \
         tempfile.TemporaryDirectory(prefix='mac015-recovery-host-') as host:
        parent = Path(temporary)
        (parent / '.mac015-recovery-fixture').write_text('Disposable recovery validation only.\n')
        sentinel = parent / 'unrelated.txt'
        sentinel.write_text('Unrelated data must remain.\n')
        env = {'PATH':'/usr/bin:/bin:/usr/sbin:/sbin', 'HOME':host, 'TMPDIR':host, 'LANG':'C'}
        source = Path(__file__).resolve().parents[1]
        profile = Path(host) / 'isolation.sb'
        profile.write_text('\n'.join([
            '(version 1)', '(allow default)', '(deny network*)',
            '(allow network-inbound (local ip "localhost:*"))',
            '(allow network-outbound (remote ip "localhost:*"))',
            '(allow network-bind (local ip "localhost:*"))',
            f'(deny file-read* file-write* (subpath {json.dumps(str(source))}))',
            '(deny file-read* (subpath "/opt/homebrew") (subpath "/usr/local"))',
            f'(deny file-write* (subpath {json.dumps(str(resources))}))']))
        prefix = ['/usr/bin/sandbox-exec', '-f', str(profile)]
        probe = subprocess.run(prefix + [str(python), '-I', '-B', '-c',
            'import socket,errno; s=socket.socket(); s.settimeout(1); '
            'raise SystemExit(0 if s.connect_ex(("203.0.113.1",9)) in (errno.EPERM,errno.EACCES) else 1)'],
            cwd=host, env=env, capture_output=True, timeout=10)
        require(probe.returncode == 0, 'External network isolation probe failed')
        checks['external_network_denied'] = True

        def setup(body, *, ok=True, code=None):
            response = subprocess.run(prefix + [str(python), '-I', '-B', str(resources / 'backend/scripts/workspace_setup.py')],
                input=json.dumps(body), text=True, capture_output=True, cwd=host, env=env, timeout=45)
            try:
                envelopes = [json.loads(line) for line in response.stdout.splitlines() if line.strip()]
                finals = [line for line in envelopes if 'ok' in line]
            except (ValueError, TypeError):
                raise AssertionError('Setup emitted an invalid protocol reply') from None
            require(len(finals) == 1, 'Setup did not return one final reply')
            final = finals[0]
            safe_codes = {'workspace_busy','drive_changed','kit_changed','catalog_needs_repair','catalog_recovery_required',
                          'sample_conflict','sample_index_failed','sample_invalid','setup_unavailable','insufficient_space'}
            failure_code = final.get('error', {}).get('code')
            safe_code = failure_code if failure_code in safe_codes else 'unclassified'
            require(final['ok'] is ok and response.returncode == (0 if ok else 1),
                    'Unexpected setup recovery outcome (' + safe_code + ')')
            if code is not None:
                require(final.get('error', {}).get('code') == code, 'Unexpected setup recovery error code')
            return final.get('result') if ok else final.get('error')

        inspected = setup({'action':'inspect', 'path':str(parent)})
        kit = setup({'action':'create', 'parent':str(parent), 'name':'Recovery Kit é',
                     'expected_parent_identity':inspected['parent_identity']})
        workspace = Path(kit['workspace'])
        require(workspace.parent == parent and kit['sample_library_installed'], 'Invalid disposable fixture')
        user_file = workspace / 'knowledge/unrelated.txt'
        user_file.write_text('Unrelated source content must survive recovery.\n')

        def request(action, selected):
            return {'action':action, 'path':selected['workspace'],
                    'expected_workspace_identity':selected['workspace_identity'],
                    'expected_kit_id':selected['kit_id'], 'expected_volume_uuid':selected['volume_uuid']}

        def start(selected):
            arguments = prefix + [str(python), '-I', '-B', str(resources / 'backend/scripts/serve_packaged.py'),
                '--launcher-mode', '--resource-root', str(resources / 'backend'), '--workspace', selected['workspace'],
                '--host-state-root', str(Path(host) / 'state'), '--static-root', str(resources / 'ui'),
                '--expected-workspace-identity', selected['workspace_identity'], '--expected-kit-id', selected['kit_id'],
                '--expected-volume-uuid', selected['volume_uuid']]
            child = Backend(arguments, env, host)
            children.append(child)
            return child

        def ready(child):
            event = child.event()
            require(event.get('event') == 'ready', 'Recovery backend did not become ready')
            return event

        def session(child, running):
            request_id = str(uuid.uuid4())
            child.send('open', request_id)
            event = child.event()
            require(event.get('event') == 'session' and event.get('request_id') == request_id, 'Session reply missing')
            token = urlsplit(event['url']).fragment
            secrets.append(token.encode())
            port = running['port']
            status, _, raw = http(port, '/launcher/exchange', 'POST', json.dumps({'token':token}),
                {'Origin':f'http://127.0.0.1:{port}', 'Content-Type':'application/json'})
            require(status == 200, 'Recovery browser authentication failed')
            session_token = json.loads(raw)['session_token']
            secrets.append(session_token.encode())
            authorization = 'Bearer ' + session_token
            status, _, raw = http(port, '/api/session', headers={'Authorization':authorization})
            require(status == 200, 'Recovery session unavailable')
            csrf = json.loads(raw)['csrf_token']
            secrets.append(csrf.encode())
            return authorization, csrf

        def stop(child, port):
            child.send('stop')
            require(child.event().get('event') == 'stopped', 'Owned stop acknowledgement missing')
            require(child.wait() == 0 and listener_closed(port), 'Owned stop left a listener')

        try:
            child = start(kit)
            running = ready(child)
            authorization, csrf = session(child, running)
            port = running['port']
            status, _, _ = http(port, '/api/onboarding/events', 'POST', json.dumps({'action':'skip'}),
                {'Authorization':authorization, 'Origin':f'http://127.0.0.1:{port}', 'Content-Type':'application/json', 'X-CSRF-Token':csrf})
            require(status == 200, 'Fixture progress was not saved')
            progress_before = (workspace / 'runtime/onboarding/progress.json').read_bytes()
            checks['real_bundled_session_and_progress'] = True

            unchanged = inventory(workspace)
            setup(request('repair_samples', kit), ok=False, code='workspace_busy')
            require(inventory(workspace) == unchanged, 'Busy repair changed workspace data')
            checks['active_backend_blocks_repair_without_mutation'] = True

            # The directory is owned by this fixture. The physical volume stays mounted.
            disconnected = parent / 'disconnected-original'
            workspace.rename(disconnected)
            workspace.mkdir()
            replacement = workspace / 'replacement.txt'
            replacement.write_text('Same path, different directory: never adopt or change.\n')
            replacement_before = inventory(workspace)
            event = child.event(timeout=8)
            require(event.get('event') == 'error' and event.get('code') in ('workspace_unavailable', 'workspace_changed', 'drive_changed'),
                    'Workspace loss was not reported')
            checks['workspace_loss_reports_recovery_event'] = True
            require(inventory(workspace) == replacement_before, 'Replacement workspace was modified')
            checks['same_path_replacement_preserved'] = True

            # Restore the original before process exit: invalidation must remain latched.
            replacement_folder = parent / 'untouched-replacement'
            workspace.rename(replacement_folder)
            disconnected.rename(workspace)
            try:
                code, _, _ = http(port, '/api/session', headers={'Authorization':authorization})
                require(code in (401, 403, 503), 'Old session survived detected workspace loss')
            except (OSError, TimeoutError, HTTPException):
                pass  # Already closed is the expected stricter outcome.
            require(child.event(timeout=12).get('event') == 'stopped', 'Loss did not stop owned backend')
            require(child.wait() == 0 and listener_closed(port), 'Loss left backend listener running')
            checks['restoring_path_cannot_revive_invalidated_session'] = True
            checks['workspace_loss_stops_listener_and_releases_lock'] = True

            reopened = setup({'action':'open', 'path':str(workspace), 'expected_kit_id':kit['kit_id'],
                              'expected_volume_uuid':kit['volume_uuid']})
            require(reopened['state'] == 'ready' and reopened['kit_id'] == kit['kit_id'], 'Original kit did not recover')
            require((workspace / 'runtime/onboarding/progress.json').read_bytes() == progress_before, 'Reopen changed saved progress')
            checks['reconnect_revalidates_original_kit_and_preserves_progress'] = True
            child = start(reopened)
            recovered = ready(child)
            require(http(recovered['port'], '/api/session', headers={'Authorization':authorization})[0] == 401, 'Old session authenticated restarted backend')
            session(child, recovered)
            stop(child, recovered['port'])
            checks['recovered_backend_requires_fresh_authentication'] = True

            # Metadata rejects a different remembered kit before any repair writes.
            before_wrong = inventory(workspace)
            wrong = request('repair_samples', reopened)
            wrong['expected_kit_id'] = str(uuid.uuid4())
            setup(wrong, ok=False, code='kit_changed')
            require(inventory(workspace) == before_wrong, 'Wrong-kit repair changed data')
            checks['wrong_kit_repair_refused_without_mutation'] = True

            missing = workspace / 'knowledge/docs/offline-kit-sample/welcome.md'
            original_sample = missing.read_bytes()
            missing.unlink()
            partial = setup({'action':'open', 'path':str(workspace), 'expected_kit_id':kit['kit_id'],
                             'expected_volume_uuid':kit['volume_uuid']})
            require(not partial['sample_library_installed'] and partial.get('sample_repair_needed') is True
                    and partial.get('recovery_status') == 'samples_need_repair', 'Missing sample did not offer scoped recovery')
            repaired = setup(request('repair_samples', partial))
            require(repaired['sample_library_installed'] and missing.read_bytes() == original_sample, 'Missing sample repair failed')
            require(user_file.read_text() == 'Unrelated source content must survive recovery.\n', 'Sample repair changed unrelated source')
            require((workspace / 'runtime/onboarding/progress.json').read_bytes() == progress_before, 'Sample repair changed saved progress')
            checks['scoped_sample_repair_restores_missing_file_and_preserves_progress'] = True

            # Use the bundled SQLite runtime to leave an authentic hot rollback
            # journal. Only this disposable catalog is deliberately interrupted.
            catalog = workspace / 'index/catalog.sqlite'
            def fixture_program(program):
                result = subprocess.run(prefix + [str(python), '-I', '-B', '-c', program, str(catalog)],
                                        cwd=host, env=env, capture_output=True, timeout=15)
                require(result.returncode == 0, 'Bundled SQLite fixture operation failed')
            fixture_program("""
import os,sqlite3,sys
con=sqlite3.connect(sys.argv[1])
con.execute('CREATE TABLE retained_recovery_rows(id INTEGER PRIMARY KEY, value TEXT)')
con.executemany('INSERT INTO retained_recovery_rows VALUES(?,?)',((i,'committed'*512) for i in range(150)))
con.commit();con.execute('PRAGMA cache_size=3');con.execute('PRAGMA cache_spill=1');con.execute('PRAGMA synchronous=FULL')
con.execute('BEGIN IMMEDIATE');con.execute('UPDATE retained_recovery_rows SET value=?',('uncommitted'*512,))
os._exit(0)
""")
            require((catalog.parent / 'catalog.sqlite-journal').is_file(), 'Abrupt transaction did not leave rollback journal')
            interrupted_before = inventory(workspace)
            pending = setup(request('open', repaired))
            require(pending['state'] == 'incomplete' and pending.get('recovery_status') == 'catalog_recovery_required'
                    and pending.get('sample_repair_needed') is True, 'Interrupted transaction did not offer explicit recovery')
            require(inventory(workspace) == interrupted_before, 'Inspection silently recovered the database')
            wrong_volume = request('repair_samples', pending)
            wrong_volume['expected_volume_uuid'] = str(uuid.uuid4())
            setup(wrong_volume, ok=False, code='drive_changed')
            require(inventory(workspace) == interrupted_before, 'Wrong-volume repair touched interrupted database')
            repaired = setup(request('repair_samples', pending))
            require(repaired['state'] == 'ready' and repaired['sample_library_installed'], 'Explicit rollback recovery failed')
            fixture_program("""
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as con:
    rows=con.execute('SELECT COUNT(*) FROM retained_recovery_rows WHERE value=?',('committed'*512,)).fetchone()[0]
    raise SystemExit(0 if rows == 150 else 1)
""")
            require(not (catalog.parent / 'catalog.sqlite-journal').exists(), 'Rollback journal remained after recovery')
            require((workspace / 'runtime/onboarding/progress.json').read_bytes() == progress_before, 'Rollback changed saved progress')
            checks['explicit_hot_journal_recovery_preserves_committed_unrelated_rows'] = True

            # A crash before cache spill leaves a valid zero-header cold journal
            # and an unchanged committed database. It still needs explicit cleanup.
            committed_database_hash = hashlib.sha256(catalog.read_bytes()).hexdigest()
            fixture_program("""
import os,sqlite3,sys
con=sqlite3.connect(sys.argv[1]);con.execute('PRAGMA cache_spill=OFF');con.execute('PRAGMA synchronous=FULL')
con.execute('BEGIN IMMEDIATE')
con.execute('UPDATE retained_recovery_rows SET value=? WHERE id=0',('cold-uncommitted'*512,))
os._exit(0)
""")
            journal = catalog.parent / 'catalog.sqlite-journal'
            require(journal.is_file() and journal.stat().st_size >= 512
                    and journal.read_bytes()[:8] == bytes(8), 'Bundled transaction did not leave a cold zero-header journal')
            require(hashlib.sha256(catalog.read_bytes()).hexdigest() == committed_database_hash,
                    'Cold journal fixture changed the committed database before recovery')
            cold_before = inventory(workspace)
            pending = setup(request('open', repaired))
            require(pending.get('recovery_status') == 'catalog_recovery_required', 'Cold journal did not offer explicit recovery')
            require(inventory(workspace) == cold_before, 'Inspection silently cleaned a cold journal')
            repaired = setup(request('repair_samples', pending))
            require(repaired['state'] == 'ready' and repaired['sample_library_installed'], 'Cold journal cleanup failed')
            fixture_program("""
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as con:
    rows=con.execute('SELECT COUNT(*) FROM retained_recovery_rows WHERE value=?',('committed'*512,)).fetchone()[0]
    raise SystemExit(0 if rows == 150 else 1)
""")
            require(not journal.exists(), 'Cold rollback journal remained after explicit cleanup')
            require((workspace / 'runtime/onboarding/progress.json').read_bytes() == progress_before, 'Cold journal cleanup changed saved progress')
            checks['explicit_cold_journal_cleanup_preserves_unchanged_committed_rows'] = True

            fixture_program("""
import os,sqlite3,sys
con=sqlite3.connect(sys.argv[1]);con.execute('PRAGMA journal_mode=WAL')
con.execute('CREATE TABLE retained_wal_rows(value TEXT)')
con.execute("INSERT INTO retained_wal_rows VALUES('committed')");con.commit();os._exit(0)
""")
            wal_before = inventory(workspace)
            pending = setup(request('open', repaired))
            require(pending.get('recovery_status') == 'catalog_recovery_required', 'WAL recovery was not offered')
            require(inventory(workspace) == wal_before, 'Inspection silently checkpointed WAL')
            repaired = setup(request('repair_samples', pending))
            require(repaired['state'] == 'ready', 'Explicit WAL checkpoint failed')
            fixture_program("""
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as con:
    value=con.execute('SELECT value FROM retained_wal_rows').fetchone()
    mode=con.execute('PRAGMA journal_mode').fetchone()
    raise SystemExit(0 if value == ('committed',) and mode == ('delete',) else 1)
""")
            checks['explicit_wal_checkpoint_preserves_committed_rows'] = True

            missing.write_text('An edited sample must not be overwritten.\n')
            before_conflict = inventory(workspace)
            setup(request('repair_samples', repaired), ok=False, code='sample_conflict')
            require(inventory(workspace) == before_conflict, 'Conflicting sample repair changed data')
            checks['edited_sample_repair_conflict_preserves_entire_workspace'] = True

            # Corruption is never interpreted as permission to reset a catalog.
            catalog = workspace / 'index/catalog.sqlite'
            catalog.write_bytes(b'Fixture corruption, not a SQLite catalog.\n')
            before_corrupt = inventory(workspace)
            setup(request('open', repaired), ok=False, code='catalog_needs_repair')
            setup(request('repair_samples', repaired), ok=False, code='catalog_needs_repair')
            require(inventory(workspace) == before_corrupt, 'Recovery reset or changed corrupt catalog')
            checks['corrupt_catalog_refused_without_reset'] = True

            require(sentinel.read_text() == 'Unrelated data must remain.\n', 'Unrelated fixture sentinel changed')
            require(inventory(replacement_folder) == replacement_before, 'Replacement contents changed after recovery')
            checks['unrelated_data_preserved'] = True
            for item in children:
                require(all(secret not in item.diagnostics for secret in secrets), 'Credential appeared in child diagnostics')
                require(all(secret not in json.dumps(item.arguments).encode() for secret in secrets), 'Credential appeared in process arguments')
            for root in (parent, Path(host)):
                for path in root.rglob('*'):
                    if path.is_file() and not path.is_symlink():
                        require(all(secret not in path.read_bytes() for secret in secrets), 'Credential persisted to fixture storage')
            checks['credentials_absent_from_diagnostics_arguments_and_storage'] = True
        finally:
            for child in children:
                child.close()
        require(inventory(resources) == before, 'Application resources changed')
        checks['application_resources_unchanged'] = True
    return {'schema_version':1, 'passed':True, 'checks':checks,
            'scope':'Bundled backend and setup recovery with simulated workspace disappearance; no volume ejection',
            'resources_inventory_sha256':hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
            'notes':['Only a newly created marked disposable SSD directory was renamed, replaced, repaired and removed.',
                     'No physical unplug, filesystem unmount, disk ejection or live-library access occurred.',
                     'Child external networking and live-checkout access were denied.',
                     'Native ejection and user-facing recovery views require separate acceptance evidence.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, required=True)
    parser.add_argument('--workspace-parent', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = validate(args.app.resolve(strict=True), args.workspace_parent.resolve(strict=True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'passed':report['passed'], 'checks':report['checks']}))


if __name__ == '__main__':
    main()

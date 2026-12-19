#!/usr/bin/env python3
"""Disposable API-level journey traces. Never run against an existing workspace.

CPython audit events record attempted mutations, not proof of their success.
Snapshots cover persistent native SQLite writes. This is not an OS traffic capture.
"""
import argparse
from contextlib import contextmanager, redirect_stdout
import fcntl
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import socket
import sys
import tempfile
from threading import Thread
from unittest.mock import patch
from urllib import request

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from offline_kit.workspace_setup import WorkspaceSetup
from offline_kit.ui_memory import UIMemory
from offline_kit.diagnostics import DiagnosticStore, support_report, serialize
from scripts import ai, index, recovery, upgrade_alpha4 as upgrade


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(base):
    return {str(p.relative_to(base)): sha(p) for p in sorted(base.rglob('*')) if p.is_file()}


def fd_path(fd):
    if sys.platform == 'darwin':
        return os.fsdecode(fcntl.fcntl(fd, 50, b'\0' * 1024).split(b'\0', 1)[0])
    return os.readlink(f'/proc/self/fd/{fd}')


class Trace:
    """One reusable audit hook; inactive outside the explicitly traced block."""
    def __init__(self, base, rules, allowed_address=None):
        self.base = base
        self.rules = rules
        self.allowed_address = allowed_address
        self.active = False
        self.events = []
        self.network = []
        self.open_dir = None

    def path(self, value, dir_fd=None, *, existing_ancestor=False):
        if isinstance(value, int):
            value = fd_path(value)
        value = os.fsdecode(value)
        match = re.match(r'/dev/fd/(\d+)(.*)', value)
        if match:
            value = fd_path(int(match[1])) + match[2]
        if not os.path.isabs(value):
            value = os.path.join(fd_path(dir_fd) if dir_fd not in (None, -1) else os.getcwd(), value)
        # Do not resolve symlinks after a deleted/renamed path: audit records intent.
        path = Path(os.path.abspath(value))
        if existing_ancestor and os.path.commonpath([self.base, path]) == str(path) and path.is_dir():
            return '<existing-fixture-ancestor>'
        if os.path.commonpath([self.base, path]) != str(self.base):
            raise RuntimeError('Fixture attempted mutation outside its disposable root')
        return os.path.relpath(path, self.base)

    def record(self, event, value, dir_fd=None):
        self.events.append({'event': event, 'path': self.path(value, dir_fd, existing_ancestor=event == 'os.mkdir')})

    def audit(self, event, args):
        if not self.active:
            return
        if event == 'open':
            path, mode, flags = args
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                self.record(event, path, self.open_dir)
        elif event in ('os.mkdir', 'os.chmod'):
            self.record(event, args[0], args[2])
        elif event in ('os.remove', 'os.rmdir'):
            self.record(event, args[0], args[1])
        elif event in ('os.rename', 'os.link'):
            self.record(event + '.source', args[0], args[2])
            self.record(event + '.destination', args[1], args[3])
        elif event == 'os.utime':
            self.record(event, args[0], args[3])
        elif event in ('socket.connect', 'socket.sendto', 'socket.getaddrinfo'):
            address = args[1] if event == 'socket.connect' else (args[-1] if event == 'socket.sendto' else args[:2])
            allowed = tuple(address[:2]) == self.allowed_address if isinstance(address, (tuple, list)) else False
            self.network.append({'event': event, 'destination': 'fixture-loopback' if allowed else 'blocked-unexpected', 'allowed': allowed})
            if not allowed:
                raise RuntimeError('Unexpected network attempt blocked')
        elif event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'os.exec', 'os.fork'):
            raise RuntimeError('Child processes are disabled in fixture traces')
        elif event == 'os.symlink':
            raise RuntimeError('Symlink creation is disabled in fixture traces')

    @contextmanager
    def capture(self):
        original = os.open
        def tracked_open(path, flags, mode=0o777, *, dir_fd=None):
            old = self.open_dir
            self.open_dir = dir_fd
            try:
                return original(path, flags, mode, dir_fd=dir_fd)
            finally:
                self.open_dir = old
        self.active = True
        try:
            with patch('os.open', tracked_open):
                yield
        finally:
            self.active = False

    def classify(self, path):
        for rule in self.rules:
            if re.fullmatch(rule['pattern'], path):
                return rule['store']
        return None

    def run(self, name, action, inventory):
        self.events, self.network = [], []
        before = snapshot(self.base)
        with self.capture(), redirect_stdout(io.StringIO()):
            checks = action()
        if any(not event['allowed'] for event in self.network):
            raise RuntimeError('Journey attempted unexpected network activity, even if the application caught it')
        after = snapshot(self.base)
        changes = [{'path': p, 'before_sha256': before.get(p), 'after_sha256': after.get(p)}
                   for p in sorted(before.keys() | after.keys()) if before.get(p) != after.get(p)]
        events = []
        for event in self.events:
            normalized = {**event, 'path': re.sub(r'(?<=setup-)[a-f0-9]{32}|(?<=backup-)[a-f0-9]{32}|(?<=restore-)[a-f0-9]{32}', '<id>', event['path'])}
            normalized['path'] = re.sub(r'offline-kit-empty-index-[^/]+', 'offline-kit-empty-index-<id>', normalized['path'])
            if normalized not in events:
                events.append(normalized)
        for item in events + changes:
            item['store'] = self.classify(item['path'])
        operations = {'setup': 'setup-local', 'chat': 'local-inference', 'indexing': 'index-local', 'export': 'export-local', 'update': 'upgrade-local', 'restore': 'backup-restore'}
        declared = set(inventory['journeys'][name]['stores'])
        observed = {e['store'] for e in events + changes if e['store']}
        # Only the browser job wrapper records index outcomes. This fixture calls index.scan directly.
        if name == 'indexing' and 'diagnostics' in observed:
            raise RuntimeError('Direct index scan wrote diagnostics outside the browser job')
        return {'journey': name, 'checks': checks, 'mutation_attempts': events, 'persistent_changes': changes,
                'network': list(self.network), 'observed_operations': [operations[name]],
                'operations_missing_from_journey': sorted({operations[name]} - set(inventory['journeys'][name]['operations'])), 'unclassified_paths': sorted({e['path'] for e in events + changes if not e['store']}),
                'stores_missing_from_journey': sorted(observed - declared), 'observed_stores': sorted(observed)}


def run_suite(inventory):
    if not __debug__:
        raise RuntimeError('Run fixture assertions without Python optimization')
    with tempfile.TemporaryDirectory(prefix='offlink-journeys-') as temp:
        base = Path(temp).resolve()
        for name in ('ssd', 'resources', 'tmp', 'exports'):
            (base / name).mkdir()
        kit = base / 'ssd/Kit'
        volume = {'filesystem': 'apfs', 'external': True, 'volume_uuid': 'FIXTURE', 'mount': str(base / 'ssd')}
        engine = WorkspaceSetup(base / 'resources', volume_inspector=lambda path: dict(volume), require_mount=False)
        trace = Trace(base, inventory['fixture_trace_rules'])
        sys.addaudithook(trace.audit)
        results = []
        old_tempdir = tempfile.tempdir
        tempfile.tempdir = str(base / 'tmp')
        try:
            def setup():
                plan = engine.inspect({'path': str(base / 'ssd')})
                result = engine.create({'parent': plan['path'], 'name': 'Kit', 'expected_parent_identity': plan['parent_identity']})
                req = {'path': result['workspace'], 'expected_workspace_identity': result['workspace_identity'],
                       'expected_kit_id': result['kit_id'], 'expected_volume_uuid': result['volume_uuid']}
                assert engine.open(req)['kit_id'] == engine.resume(req)['kit_id']
                assert result['state'] == 'ready'
                return {'created_ready': True, 'open_resume_preserve_identity': True}
            results.append(trace.run('setup', setup, inventory))
            (kit / 'knowledge/note.txt').write_text('Fixture orchard trees grow apples.\n')
            def indexing():
                index.scan(root=kit)
                first = sha(kit / 'knowledge/note.txt')
                index.scan(root=kit)
                import sqlite3
                with sqlite3.connect(kit / 'index/catalog.sqlite') as db:
                    count = db.execute('select count(*) from files').fetchone()[0]
                assert count == 1 and first == sha(kit / 'knowledge/note.txt')
                return {'one_indexed_file_after_repeat': True, 'source_unchanged': True}
            results.append(trace.run('indexing', indexing, inventory))

            class Handler(BaseHTTPRequestHandler):
                def do_POST(self):
                    payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                    assert payload['model'] == 'fixture-model' and 'prompt' in payload
                    body = json.dumps({'response': json.dumps({'answer': 'Fixture orchard trees grow apples.'}), 'done': True}).encode()
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(body)
                def log_message(self, *args):
                    pass
            server = HTTPServer(('127.0.0.1', 0), Handler)
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            trace.allowed_address = server.server_address
            opener = request.build_opener(request.ProxyHandler({}))
            def fixture_open(req, timeout):
                assert req.full_url == 'http://127.0.0.1:11435/api/generate'
                forwarded = request.Request(f'http://127.0.0.1:{server.server_port}/api/generate', data=req.data, headers=dict(req.headers))
                return opener.open(forwarded, timeout=timeout)
            def chat():
                config = json.loads((ROOT / 'config/ai.json').read_text())
                answer = ai.generate_answer('What grows here?', [{'excerpt': 'Fixture orchard trees grow apples.'}], 'fixture-model', config, fixture_open)
                assert 'apples' in answer
                memory = UIMemory(kit)
                saved = memory.save_exchange('Fixture question', answer, [], 'fixture-model')
                assert saved['saved'] and len(memory.get_conversation(saved['conversation_id'])['messages']) == 2
                reopened = UIMemory(kit)
                assert len(reopened.get_conversation(saved['conversation_id'])['messages']) == 2
                memory.update_settings(auto_save=False)
                assert not memory.save_exchange('Unsaved fixture', answer, [], 'fixture-model')['saved']
                reopened.delete_memory()
                assert reopened.list_conversations() == []
                return {'exchange_persisted': True, 'restart_preserves_saved_exchange': True, 'auto_save_off_respected': True, 'delete_memory_clears_exchange': True, 'intended_endpoint_verified': True}
            try:
                results.append(trace.run('chat', chat, inventory))
            finally:
                server.shutdown()
                server.server_close()
                worker.join()
                trace.allowed_address = None
            def export():
                store = DiagnosticStore(kit, retention=lambda: 90)
                assert store.record('backend_started')
                report = support_report({'drive_status': 'connected', 'private_fixture': 'PRIVATE-CANARY'}, store.snapshot())
                payload = serialize(report)
                assert 'PRIVATE-CANARY' not in payload and 'Fixture question' not in payload
                # Browser download is explicitly simulated, not a browser acceptance test.
                destination = base / 'exports/offline-kit-support-report.json'
                destination.write_text(payload)
                assert json.loads(destination.read_text()) == report
                return {'private_fields_excluded': True, 'saved_bytes_equal_preview': True}
            results.append(trace.run('export', export, inventory))
            (kit / 'config/fixture.json').write_text('{"fixture":true}\n')
            (kit / 'projects').mkdir()
            (kit / 'projects/fixture.txt').write_text('Fixture project\n')
            def restore():
                guard = recovery.MountGuard(kit, require_mount=False)
                recovery.create(kit, base / 'backup', guard)
                recovery.verify(base / 'backup')
                recovery.restore(base / 'backup', base / 'restored', guard)
                for name in ('config/fixture.json', 'projects/fixture.txt'):
                    assert sha(kit / name) == sha(base / 'restored' / name)
                assert not (base / 'restored/runtime').exists() and not (base / 'restored/knowledge').exists()
                return {'metadata_round_trip': True, 'ui_and_knowledge_excluded': True}
            results.append(trace.run('restore', restore, inventory))
            # A small synthetic release manifest exercises production copy/check/swap logic.
            candidate = base / 'candidate'
            candidate.mkdir()
            for folder in (kit, candidate):
                for name in ('frontend/dist/index.html', 'manual/index.html', 'scripts/fixture.py'):
                    (folder / name).parent.mkdir(parents=True, exist_ok=True)
                    (folder / name).write_text('old fixture' if folder == kit else 'new fixture')
            (candidate / 'config').mkdir()
            (candidate / 'config/alpha4-upgrade.json').write_text(json.dumps({'scripts/fixture.py': sha(kit / 'scripts/fixture.py')}))
            original_parents = Path.parents
            fake_volume = Path('/Volumes/fixture')
            def parents(path):
                return [fake_volume] if path == kit else original_parents.__get__(path)
            def native(call, a, b, flags):
                if call == 'clonefile':
                    shutil.copytree(a, b)
                elif call == 'renamex_np':
                    swap = base / 'swap'
                    a.rename(swap)
                    b.rename(a)
                    swap.rename(b)
                else:
                    raise AssertionError('Unexpected native operation')
            def update():
                before_private = sha(kit / 'runtime/ui/state.sqlite')
                with patch.object(upgrade, 'SOURCE', candidate), patch.object(upgrade, 'ADDITIONS', ('config/alpha4-upgrade.json',)), patch.object(upgrade, 'native', native), patch.object(upgrade, 'stopped'), patch.object(Path, 'parents', property(parents)), patch.object(Path, 'is_mount', lambda p: p == fake_volume), patch.object(upgrade.subprocess, 'check_output', return_value=plistlib.dumps({'FilesystemType': 'apfs', 'VolumeUUID': 'fixture-volume', 'DeviceIdentifier': 'fixture-disk', 'MountPoint': str(fake_volume)})):
                    upgrade.upgrade(kit)
                    assert sha(kit / 'runtime/ui/state.sqlite') == before_private
                    assert (kit / 'scripts/fixture.py').read_text() == 'new fixture'
                    (kit / 'projects/fixture.txt').write_text('Post-update fixture edit\n')
                    try:
                        upgrade.upgrade(kit, rollback=True)
                    except ValueError as exc:
                        assert 'Rollback is blocked' in str(exc)
                    else:
                        raise AssertionError('Later edits did not block rollback')
                    upgrade.upgrade(kit, rollback=True, retain_upgraded_copy=True)
                assert (kit / 'scripts/fixture.py').read_text() == 'old fixture'
                assert (kit / 'projects/fixture.txt').read_text() == 'Fixture project\n'
                assert (base / 'ssd/Kit.alpha4-backup/projects/fixture.txt').read_text() == 'Post-update fixture edit\n'
                return {'ui_state_preserved_on_update': True, 'rollback_restores_old_copy': True, 'later_edit_blocked_by_default': True, 'later_edit_retained_in_adjacent_copy_only': True}
            results.append(trace.run('update', update, inventory))
        finally:
            tempfile.tempdir = old_tempdir
        return {'schema_version': 1, 'scope': 'disposable API-level fixtures',
                'inventory_sha256': sha(ROOT / 'config/data-ownership.json'),
                'implementation_sha256': {p: sha(ROOT / p) for p in ('scripts/trace_data_journeys.py', 'src/offline_kit/workspace_setup.py', 'src/offline_kit/ui_memory.py', 'src/offline_kit/diagnostics.py', 'scripts/index.py', 'scripts/ai.py', 'scripts/recovery.py', 'scripts/upgrade_alpha4.py')},
                'substitutions': ['Setup volume inspection supplied by fixture; no installer runs.',
                    'Model request redirected from validated production loopback URL to disposable loopback HTTP server.',
                    'Export uses production diagnostic projection; browser download is simulated.',
                    'Update uses small synthetic manifest, emulated clone/swap, mocked APFS and stopped-process inspection.',
                    'Recovery uses real metadata copy/verify/restore with mount enforcement disabled.'],
                'limits': ['Audit events are attempted mutations; snapshots verify persistent file changes. Native SQLite sidecars created and removed between snapshots are not observable through this hook.',
                    'The swap path is a harness-only stand-in for native atomic exchange. Existing ancestor mkdir attempts fail with EEXIST; no ancestor content is changed.',
                    'No OS packet capture, browser storage trace, real model process, child processes or physical-drive failure qualification.',
                    'Fixture preparation and cleanup are outside journey observations. Full #37 and #18 acceptance remains open.'],
                'journeys': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    inventory = json.loads((ROOT / 'config/data-ownership.json').read_text())
    report = run_suite(inventory)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    gaps = sum(len(j['unclassified_paths']) + len(j['stores_missing_from_journey']) + len(j['operations_missing_from_journey']) for j in report['journeys'])
    print(f"Six fixture journeys completed; {gaps} classification gaps. Evidence: {args.output}")
    return bool(gaps)


if __name__ == '__main__':
    sys.exit(main())

"""Validate a built launcher's private backend protocol using disposable SSD data.

No browser is automated here: real HTTP requests exercise the handoff separately
from native browser-opening acceptance. Credentials remain only in process memory.
"""
from __future__ import annotations

import argparse
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import selectors
import socket
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit
import uuid


def inventory(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and not p.is_symlink()}


class Backend:
    """Bounded private protocol reader; never include raw events in errors."""
    def __init__(self, arguments, env, cwd):
        self.arguments = arguments
        self.child = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, env=env, cwd=cwd)
        self.buffer = bytearray()
        self.diagnostics = bytearray()
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.child.stdout, selectors.EVENT_READ)
        self.drain = threading.Thread(target=self._diagnostics, daemon=True)
        self.drain.start()

    def _diagnostics(self):
        while chunk := self.child.stderr.read(4096):
            # Limit retained diagnostics without ever blocking the child.
            if len(self.diagnostics) < 128 * 1024:
                self.diagnostics.extend(chunk[:128 * 1024 - len(self.diagnostics)])

    def event(self, timeout=25):
        deadline = time.monotonic() + timeout
        while True:
            if b'\n' in self.buffer:
                line, _, rest = self.buffer.partition(b'\n')
                self.buffer = bytearray(rest)
                try:
                    event = json.loads(line)
                except (ValueError, UnicodeError):
                    raise AssertionError('Invalid private protocol reply') from None
                assert isinstance(event, dict), 'Unexpected protocol envelope'
                return event
            remaining = deadline - time.monotonic()
            assert remaining > 0, 'Backend protocol timeout'
            assert self.selector.select(remaining), 'Backend protocol timeout'
            chunk = os.read(self.child.stdout.fileno(), 4096)
            assert chunk, 'Backend exited before expected protocol event'
            self.buffer.extend(chunk)
            assert len(self.buffer) <= 128 * 1024, 'Backend protocol exceeded bound'

    def send(self, command, request_id=None):
        value = {'command':command}
        if request_id is not None:
            value['request_id'] = request_id
        self.child.stdin.write((json.dumps(value) + '\n').encode())
        self.child.stdin.flush()

    def wait(self, timeout=12):
        self.child.wait(timeout=timeout)
        self.drain.join(timeout=2)
        return self.child.returncode

    def close(self):
        if self.child.poll() is None:
            self.child.terminate()
            try:
                self.wait(8)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.wait(5)
        self.selector.close()
        for stream in (self.child.stdin, self.child.stdout, self.child.stderr):
            if stream and not stream.closed:
                stream.close()


def http(port, path, method='GET', body=None, headers=None):
    connection = HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read(2 * 1024 * 1024)
        return response.status, dict(response.getheaders()), data
    finally:
        connection.close()


def listener_closed(port):
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(('127.0.0.1', port)) != 0


def validate(app, workspace_parent):
    resources = app / 'Contents/Resources'
    python = resources / 'python/bin/python3'
    before = inventory(resources)
    checks, secrets, children = {}, [], []
    with tempfile.TemporaryDirectory(prefix='mac013-ssd-fixture-', dir=workspace_parent) as temp, \
         tempfile.TemporaryDirectory(prefix='mac013-host-fixture-') as host:
        parent = Path(temp)
        sentinel = parent / 'unrelated.txt'
        sentinel.write_text('Unrelated validation sentinel.\n')
        original = sentinel.read_bytes()
        env = {'PATH':'/usr/bin:/bin:/usr/sbin:/sbin', 'HOME':host, 'TMPDIR':host, 'LANG':'C'}

        def setup(request):
            response = subprocess.run([str(python), '-I', '-B', str(resources / 'backend/scripts/workspace_setup.py')],
                                      input=json.dumps(request), text=True, capture_output=True,
                                      env=env, cwd=host, timeout=30)
            finals = [json.loads(line) for line in response.stdout.splitlines() if line.strip()]
            finals = [line for line in finals if 'ok' in line]
            assert len(finals) == 1 and finals[0]['ok'] and response.returncode == 0, 'Fixture setup failed'
            return finals[0]['result']

        info = setup({'action':'inspect', 'path':str(parent)})
        kit = setup({'action':'create', 'parent':str(parent), 'name':'Library é',
                     'expected_parent_identity':info['parent_identity']})
        workspace = Path(kit['workspace'])
        arguments = [str(python), '-I', '-B', str(resources / 'backend/scripts/serve_packaged.py'),
                     '--launcher-mode', '--resource-root', str(resources / 'backend'),
                     '--workspace', str(workspace), '--host-state-root', str(Path(host) / 'state'),
                     '--static-root', str(resources / 'ui'), '--expected-workspace-identity', kit['workspace_identity'],
                     '--expected-kit-id', kit['kit_id'], '--expected-volume-uuid', kit['volume_uuid']]

        def start():
            backend = Backend(arguments, env, host)
            children.append(backend)
            return backend

        def ready(backend):
            event = backend.event()
            assert event.get('event') == 'ready', 'Backend failed before ready'
            for name in ('kit_id', 'volume_uuid', 'workspace_identity'):
                assert event.get(name) == kit[name], 'Ready workspace identity mismatch'
            assert type(event.get('port')) is int and 0 < event['port'] <= 65535, 'Invalid assigned port'
            assert event.get('process_group') == backend.child.pid, 'Backend process-group ownership mismatch'
            uuid.UUID(event['instance_id'])
            return event

        def handoff(backend, running):
            request_id = str(uuid.uuid4())
            backend.send('open', request_id)
            reply = backend.event()
            assert reply.get('event') == 'session', 'Expected private session event'
            assert reply.get('request_id') == request_id and reply.get('instance_id') == running['instance_id'], 'Session identity mismatch'
            parsed = urlsplit(reply['url'])
            assert parsed.scheme == 'http' and parsed.hostname == '127.0.0.1' and parsed.port == running['port'], 'Invalid handoff origin'
            assert parsed.path == '/launcher/bootstrap' and not parsed.query and parsed.fragment, 'Invalid bootstrap URL'
            secrets.append(parsed.fragment.encode())
            return parsed.fragment

        def exchange(port, token, origin=None):
            headers = {'Content-Type':'application/json', 'Origin':origin or f'http://127.0.0.1:{port}', 'Sec-Fetch-Site':'same-origin'}
            return http(port, '/launcher/exchange', 'POST', json.dumps({'token':token}), headers)

        try:
            backend = start()
            running = ready(backend)
            port = running['port']
            checks['bound_dynamic_loopback_ready'] = True
            assert http(port, '/api/session')[0] == 401, 'Unauthenticated API accepted'
            checks['unauthenticated_api_rejected'] = True
            status, headers, page = http(port, '/launcher/bootstrap')
            assert status == 200 and b'replaceState' in page and b'fetch' in page, 'Bootstrap page unavailable'
            assert headers.get('cache-control') == 'no-store', 'Bootstrap caching permitted'
            checks['public_bootstrap_clears_fragment'] = True
            token = handoff(backend, running)
            assert exchange(port, token, 'https://unrelated.invalid')[0] == 403, 'Cross-origin exchange accepted'
            checks['cross_origin_exchange_rejected'] = True
            status, headers, raw = exchange(port, token)
            assert status == 200, 'Bootstrap exchange failed'
            assert 'set-cookie' not in headers, 'Launcher unexpectedly issued a cookie'
            session = json.loads(raw)['session_token']
            secrets.append(session.encode())
            authorization = 'Bearer ' + session
            status, _, raw = http(port, '/api/session', headers={'Authorization':authorization})
            assert status == 200, 'Authenticated session unavailable'
            checks['authenticated_session_established'] = True
            renderer = urlsplit(json.loads(raw)['reader_origin'])
            assert renderer.scheme == 'http' and renderer.hostname == '127.0.0.1' and renderer.port != port
            renderer_status, renderer_headers, _ = http(renderer.port, '/reader')
            assert renderer_status == 200 and f'frame-ancestors http://127.0.0.1:{port};' in renderer_headers['content-security-policy']
            assert http(renderer.port, '/api/session', headers={'Authorization':authorization})[0] == 403
            assert http(port, '/reader')[0] == 403
            checks['isolated_reader_listener'] = True
            assert exchange(port, token)[0] in (401, 403), 'Bootstrap token replay accepted'
            checks['bootstrap_replay_rejected'] = True
            status = http(port, '/api/session', headers={'Authorization':authorization, 'Origin':'https://unrelated.invalid'})[0]
            assert status == 403, 'Cross-origin authenticated API accepted'
            checks['cross_origin_session_rejected'] = True
            assert http(port, '/api/session', headers={'Authorization':authorization, 'Host':'unrelated.invalid'})[0] in (400, 403), 'Untrusted Host accepted'
            checks['untrusted_host_rejected'] = True
            next_token = handoff(backend, running)
            assert next_token != token and exchange(port, next_token)[0] == 200, 'Repeated browser open failed'
            checks['fresh_browser_handoff'] = True
            second = start()
            rejected = second.event()
            assert rejected.get('event') == 'error', 'Concurrent workspace backend accepted'
            assert second.wait() != 0, 'Concurrent workspace backend did not exit'
            checks['second_writer_rejected'] = True
            backend.send('stop')
            assert backend.event().get('event') == 'stopped', 'Graceful stop acknowledgement missing'
            assert backend.wait() == 0 and listener_closed(port) and listener_closed(renderer.port), 'Graceful shutdown left a listener running'
            checks['graceful_stop_closes_listener'] = True
            backend = start(); reopened = ready(backend)
            assert reopened['instance_id'] != running['instance_id'], 'Backend instance identity reused'
            assert http(reopened['port'], '/api/session', headers={'Authorization':authorization})[0] == 401, 'Old session survived restart'
            restarted_token = handoff(backend, reopened)
            status, restarted_headers, raw = exchange(reopened['port'], restarted_token)
            assert status == 200, 'Restarted session exchange failed'
            restarted_session = json.loads(raw)['session_token']
            assert restarted_session != session and 'set-cookie' not in restarted_headers, 'Restarted session is not isolated'
            secrets.append(restarted_session.encode())
            checks['restart_invalidates_session'] = True
            checks['session_tokens_isolated_per_instance'] = True
            backend.child.stdin.close()
            backend.wait()
            assert listener_closed(reopened['port']), 'Parent pipe loss left listener running'
            checks['parent_pipe_loss_stops_backend'] = True
            backend = start(); crashed = ready(backend)
            backend.child.kill(); backend.wait()
            assert listener_closed(crashed['port']), 'Killed backend listener remained'
            backend = start(); recovered = ready(backend)
            backend.send('stop'); assert backend.event().get('event') == 'stopped'; backend.wait()
            assert listener_closed(recovered['port']), 'Recovery stop failed'
            checks['crash_releases_lock_and_restart_succeeds'] = True
            for item in children:
                assert all(secret not in item.diagnostics for secret in secrets), 'Credential appeared in diagnostics'
                encoded_args = json.dumps(item.arguments).encode()
                assert all(secret not in encoded_args for secret in secrets), 'Credential appeared in command arguments'
            for root in (workspace, Path(host)):
                for path in root.rglob('*'):
                    if path.is_file() and not path.is_symlink():
                        data = path.read_bytes()
                        assert all(secret not in data for secret in secrets), 'Credential persisted to fixture storage'
            checks['credentials_absent_from_argv_diagnostics_storage'] = True
            assert sentinel.read_bytes() == original, 'Unrelated file changed'
            checks['unrelated_files_preserved'] = True
        finally:
            for child in children:
                child.close()
        assert inventory(resources) == before, 'Application resources changed'
        checks['application_resources_unchanged'] = True
    return {'schema_version':1, 'passed':True, 'checks':checks,
            'target':'bundled backend lifecycle and HTTP handoff; native browser opening tested separately',
            'application_resources_inventory_sha256':hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
            'notes':['Only disposable workspace and host-state folders used.',
                     'No credential values, process command lines or raw logs retained in evidence.',
                     'No network-disconnection claim: HTTP checks use loopback; no external network requests are made.',
                     'Token expiry is covered by focused session tests; this harness does not wait for expiry.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, required=True)
    parser.add_argument('--workspace-parent', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = validate(args.app.resolve(strict=True), args.workspace_parent.resolve(strict=True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'passed':result['passed'], 'checks':result['checks']}))


if __name__ == '__main__':
    main()

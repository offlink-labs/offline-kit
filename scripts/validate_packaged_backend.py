"""Exercise the real backend from a disposable, read-only Mac application tree.

Uses the separately built runtime archive, source-only resource copies and a new
fixture workspace. Never opens the live catalog or provisions tools/models.
Run outside an outer sandbox: this harness applies its own stricter child policy.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import secrets
import select
import shutil
import signal
import socket
import subprocess
import tarfile
import tempfile
import time


CONFIG_FILES = (
    'app-metadata.json', 'library-packs.json', 'map-viewer.json',
    'map-regions.json', 'map-source-catalog.json', 'map-source-catalog.schema.json',
    'map-gazetteer.json', 'map-places.json', 'map-package-catalog.json',
)
ARCHIVE_SHA256 = '0ded6e7cc43d7f8c3092846c3354180ef3ebf4d48f74f638852b4fd401fb367f'


def inventory(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and not p.is_symlink()}


def copy_sources(source, destination, suffixes):
    if source.is_symlink():
        raise ValueError('Source tree root is a symlink')
    for path in source.rglob('*'):
        if path.is_symlink():
            raise ValueError('Source tree contains a symlink')
        if path.is_file() and path.suffix in suffixes:
            target = destination / path.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def make_read_only(root):
    for path in root.rglob('*'):
        if not path.is_symlink():
            path.chmod(0o555 if path.is_dir() or path.stat().st_mode & 0o111 else 0o444)
    root.chmod(0o555)


def make_removable(root):
    for path in root.rglob('*'):
        if path.is_dir() and not path.is_symlink():
            path.chmod(0o700)
    root.chmod(0o700)


CHILD = r'''
import errno, json, os, pathlib, socket, sys
settings = json.load(os.fdopen(int(sys.argv[1])))
resource = pathlib.Path(settings['resource'])
sys.path[:0] = [str(resource / 'src'), str(resource)]
from offline_kit.runtime_context import RuntimeContext
from offline_kit.web import create_app
import uvicorn

blocked = {}
for label, path, mode in [('live_source_read', settings['forbidden_read'], 'rb'),
                          ('resource_write', str(resource / 'must-not-write'), 'wb')]:
    try:
        with open(path, mode): pass
    except PermissionError:
        blocked[label] = True
    else:
        raise AssertionError(label + ' was not blocked')
with socket.socket() as probe:
    probe.settimeout(1)
    result = probe.connect_ex(('203.0.113.1', 9))
    assert result in (errno.EPERM, errno.EACCES), 'External network was not denied'
blocked['external_network'] = True
context = RuntimeContext(resource_root=resource,
    workspace_root=pathlib.Path(settings['workspace']),
    host_state_root=pathlib.Path(settings['host']),
    static_root=pathlib.Path(settings['static']), mode='packaged',
    require_mount=settings['require_mount'])
app = create_app(runtime_context=context, login_password=settings['password'])
@app.on_event('shutdown')
def observed_shutdown():
    pathlib.Path(settings['host'], 'shutdown.json').write_text('{"completed":true}')
pathlib.Path(settings['host'], 'isolation.json').write_text(json.dumps(blocked))
server = uvicorn.Server(uvicorn.Config(app, log_level='error', access_log=False))
server.run(sockets=[socket.socket(fileno=int(sys.argv[2]))])
'''


def validate(source, archive, workspace_parent=None):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError('Candidate archive checksum mismatch')
    report = {'schema_version': 1, 'runtime_archive_sha256': ARCHIVE_SHA256,
              'checks': {}, 'scope': 'full backend HTTP startup on disposable data; no native launcher',
              'host': {'macos': platform.mac_ver()[0], 'architecture': platform.machine()},
              'ui_build': 'existing compiled frontend/dist; no frontend rebuild',
              'harness_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    process = None
    with tempfile.TemporaryDirectory(prefix='mac011-app-') as temporary, \
            tempfile.TemporaryDirectory(prefix='mac011-fixture-', dir=workspace_parent) as workspace_temp:
        base = Path(temporary).resolve()
        workspace = Path(workspace_temp).resolve()
        resources = base / 'Offline Kit.app/Contents/Resources'
        resource = resources / 'backend'
        static = resources / 'ui'
        host = base / 'host'
        host.mkdir()
        (base / 'empty-home').mkdir()
        (base / 'cwd').mkdir()
        for name in ('src', 'scripts'):
            copy_sources(source / name, resource / name, {'.py', '.js'})
        copy_sources(source / 'schemas', resource / 'schemas', {'.json'})
        copy_sources(source / 'packages/contracts', resource / 'packages/contracts', {'.json'})
        (resource / 'config').mkdir(parents=True)
        for name in CONFIG_FILES:
            shutil.copy2(source / 'config' / name, resource / 'config' / name)
        distribution = source / 'frontend/dist'
        if distribution.is_symlink() or any(p.is_symlink() for p in distribution.rglob('*')):
            raise ValueError('Compiled UI contains a symlink')
        shutil.copytree(distribution, static, symlinks=False)
        with tarfile.open(archive) as package:
            package.extractall(resources, filter='data')
        runtime = resources / 'python'
        (resources / 'python-3.12.16-macos14-arm64').rename(runtime)
        fixture = workspace / 'knowledge/docs/sample.md'
        fixture.parent.mkdir(parents=True)
        fixture.write_text('# Fixture\nThe blue travel pouch contains a paper map.\n')
        # A workspace-supplied executable must never be selected by indexing.
        (workspace / 'scripts').mkdir()
        (workspace / 'scripts/index.py').write_text("raise RuntimeError('SSD executable was selected')\n")
        original = inventory(resources)
        report['application_inventory_sha256'] = hashlib.sha256(
            json.dumps(original, sort_keys=True).encode()).hexdigest()
        report['source_sha256'] = {key.removeprefix('backend/'): value
            for key, value in original.items() if key.startswith('backend/')}
        make_read_only(resources)
        bootstrap = base / 'child.py'
        bootstrap.write_text(CHILD)
        profile = base / 'loopback.sb'
        profile.write_text('\n'.join([
            '(version 1)', '(allow default)', '(deny network*)',
            '(allow network-inbound (local ip "localhost:*"))',
            '(allow network-outbound (remote ip "localhost:*"))',
            '(allow network-bind (local ip "localhost:*"))',
            f'(deny file-read* (subpath {json.dumps(str(source))}) (subpath "/opt/homebrew") (subpath "/usr/local"))',
            f'(deny file-write* (subpath {json.dumps(str(resources))}))',
        ]))
        password = secrets.token_urlsafe(24)
        authorization = 'Basic ' + base64.b64encode(('kit:' + password).encode()).decode()
        settings = {'resource':str(resource), 'workspace':str(workspace), 'host':str(host),
                    'static':str(static), 'password':password,
                    'forbidden_read':str(source / 'README.md'), 'require_mount':workspace_parent is not None}
        read_fd, write_fd = os.pipe()
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(128)
        port = listener.getsockname()[1]
        env = {'PATH':'/usr/bin:/bin', 'HOME':str(base / 'empty-home'), 'TMPDIR':str(base),
               'LANG':'C', 'PYTHONDONTWRITEBYTECODE':'1'}
        log_path = base / 'backend.log'
        phase = 'startup'
        try:
            with log_path.open('w') as log:
                process = subprocess.Popen(['/usr/bin/sandbox-exec', '-f', str(profile),
                    str(runtime / 'bin/python3'), '-I', '-B', str(bootstrap), str(read_fd), str(listener.fileno())],
                    cwd=base / 'cwd', env=env, stdout=log, stderr=log,
                    pass_fds=(read_fd, listener.fileno()))
                os.close(read_fd)
                with os.fdopen(write_fd, 'w') as pipe:
                    json.dump(settings, pipe)

                def request(path, method='GET', body=None, authenticated=True, csrf=None):
                    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
                    headers = {'Authorization':authorization} if authenticated else {}
                    if body is not None:
                        body = json.dumps(body).encode()
                        headers['Content-Type'] = 'application/json'
                    if csrf is not None:
                        headers.update({'Origin':f'http://127.0.0.1:{port}', 'X-CSRF-Token':csrf})
                    try:
                        connection.request(method, path, body=body, headers=headers)
                        response = connection.getresponse()
                        data = response.read()
                        return response.status, data
                    finally:
                        connection.close()

                deadline = time.monotonic() + 30
                while True:
                    if process.poll() is not None:
                        raise RuntimeError('Backend exited during startup')
                    try:
                        code, payload = request('/api/session')
                        if code == 200:
                            csrf = json.loads(payload)['csrf_token']
                            break
                    except (OSError, http.client.HTTPException):
                        pass
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Backend startup timed out')
                    time.sleep(.1)
                report['checks']['http_startup'] = True
                code, _ = request('/api/health', authenticated=False)
                assert code == 401, 'Unauthenticated health access was not rejected'
                report['checks']['authentication_required'] = True
                code, payload = request('/api/capabilities')
                capabilities = json.loads(payload)
                assert code == 200 and capabilities['mode'] == 'packaged'
                assert {'library', 'search', 'index'} <= set(capabilities['enabled'])
                report['checks']['packaged_capabilities'] = True
                code, _ = request('/api/chat', method='POST', body={'prompt':'fixture'}, csrf=csrf)
                assert code == 503, 'Optional chat capability was not rejected'
                report['checks']['optional_chat_disabled'] = True
                code, payload = request('/')
                assert code == 200 and b'<html' in payload.lower(), 'Compiled UI failed'
                assets = [p for p in (static / 'assets').iterdir() if p.is_file()]
                assert assets, 'No compiled UI assets'
                code, _ = request('/assets/' + assets[0].name)
                assert code == 200, 'Compiled asset failed'
                report['checks']['compiled_ui_and_asset'] = True
                phase = 'index_job'
                code, _ = request('/api/jobs/index', method='POST', body={'confirm':True})
                assert code == 403, 'Index mutation did not enforce CSRF'
                code, payload = request('/api/jobs/index', method='POST', body={'confirm':True}, csrf=csrf)
                assert code == 202, 'Index job was not accepted'
                job = json.loads(payload)
                deadline = time.monotonic() + 30
                while job['state'] not in ('completed', 'failed', 'cancelled'):
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Index job timed out')
                    time.sleep(.1)
                    code, payload = request('/api/jobs/' + job['id'])
                    assert code == 200
                    job = json.loads(payload)
                assert job['state'] == 'completed', 'Index job failed: ' + str(job.get('error'))
                report['checks']['real_index_job_and_csrf'] = True
                phase = 'read_search'
                code, payload = request('/api/health')
                assert code == 200 and json.loads(payload)['status'] == 'ready'
                code, payload = request('/api/search?q=pouch')
                assert code == 200
                items = json.loads(payload)['items']
                match = next(item for item in items if item['path'] == 'knowledge/docs/sample.md')
                code, payload = request(f"/api/items/{match['id']}/preview")
                assert code == 200 and 'blue travel pouch' in json.loads(payload)['text']
                report['checks']['health_search_preview'] = True
                report['checks'].update(json.loads((host / 'isolation.json').read_text()))
                process.terminate()
                process.wait(timeout=10)
                # Uvicorn re-raises its captured SIGTERM after lifecycle shutdown.
                # Observe that lifecycle, rather than mistaking -SIGTERM for a crash.
                report['checks']['clean_shutdown'] = (
                    process.returncode in (0, -signal.SIGTERM) and
                    (host / 'shutdown.json').is_file())
                phase = 'packaged_entrypoint'
                # The native-launcher entry point validates the adjacent bundled
                # interpreter and actual mounted workspace; exercise it separately
                # from the observation wrapper used above.
                listener.close()
                login_read, login_write = os.pipe()
                try:
                    process = subprocess.Popen(['/usr/bin/sandbox-exec', '-f', str(profile),
                        str(runtime / 'bin/python3'), '-I', '-B', str(resource / 'scripts/serve_packaged.py'),
                        '--resource-root', str(resource), '--workspace', str(workspace),
                        '--host-state-root', str(host), '--static-root', str(static),
                        '--port', str(port), '--login-output-fd', str(login_write)],
                        cwd=base / 'cwd', env=env, stdout=log, stderr=log, pass_fds=(login_write,))
                    os.close(login_write)
                    login_write = None
                    readable, _, _ = select.select([login_read], [], [], 20)
                    assert readable, 'Packaged entry did not provide its private login handoff'
                    login = os.read(login_read, 4096).decode().strip()
                    assert login and '\n' not in login, 'Invalid packaged login handoff'
                finally:
                    os.close(login_read)
                    if login_write is not None:
                        os.close(login_write)
                authorization = 'Basic ' + base64.b64encode(('kit:' + login).encode()).decode()
                deadline = time.monotonic() + 20
                while True:
                    assert process.poll() is None, 'Packaged entry exited during startup'
                    try:
                        code, payload = request('/api/health')
                        if code == 200 and json.loads(payload)['status'] == 'ready':
                            break
                    except (OSError, http.client.HTTPException):
                        pass
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Packaged entry startup timed out')
                    time.sleep(.1)
                report['checks']['packaged_entrypoint_http_and_private_login'] = True
                process.terminate()
                process.wait(timeout=10)
                log.flush()
                report['checks']['packaged_entrypoint_shutdown'] = (
                    process.returncode in (0, -signal.SIGTERM) and
                    'Application shutdown complete.' in log_path.read_text(errors='replace'))
                report['checks']['resources_unchanged'] = inventory(resources) == original
                report['checks']['ssd_catalog_created'] = (workspace / 'index/catalog.sqlite').is_file()
                report['checks']['no_catalog_in_resources'] = not (resource / 'index').exists()
                assert all(report['checks'].values()), 'One or more final checks failed'
                report['passed'] = True
                report['mounted_workspace_guard'] = workspace_parent is not None
        except Exception as error:
            report['passed'] = False
            report['failed_phase'] = phase
            report['error'] = str(error).replace(str(base), '<temporary-app>').replace(str(workspace), '<fixture-workspace>')
            if log_path.exists():
                report['backend_log_tail'] = log_path.read_text(errors='replace')[-6000:].replace(str(base), '<temporary-app>').replace(str(workspace), '<fixture-workspace>').replace(str(source), '<source-checkout>').replace(password, '<redacted>')
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            listener.close()
            make_removable(resources)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--runtime-archive', type=Path, required=True)
    parser.add_argument('--workspace-parent', type=Path, required=True,
                        help='Existing mounted-volume directory; only a new disposable child is used')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = validate(args.source.resolve(strict=True), args.runtime_archive.resolve(strict=True),
                      args.workspace_parent.resolve(strict=True) if args.workspace_parent else None)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key:value for key,value in result.items() if key != 'source_sha256'}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

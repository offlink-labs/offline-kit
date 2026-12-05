#!/usr/bin/env python3
"""One-command synthetic Safari measurement. No install, download or personal data."""
import argparse
import contextlib
import ctypes
import datetime
import hashlib
import http.client
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
PORT = 18019
MODEL = 'gemma3:1b'


def command(args):
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=10).strip()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def regular(root, relative):
    rel = Path(relative)
    if rel.is_absolute() or '..' in rel.parts:
        raise ValueError('Unsafe input path')
    path = root / rel
    if any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
        raise ValueError('Symlinked input refused')
    if not path.is_file():
        raise ValueError('Required regular input missing')
    return path


def prepare(root, dest):
    """Copy code/UI and only hash-verified Gemma assets; no user catalog/history."""
    for folder in ('scripts', 'src/offline_kit', 'frontend/dist'):
        source = root / folder
        for path in source.rglob('*'):
            if '__pycache__' in path.parts:
                continue
            if path.is_symlink():
                raise ValueError('Symlinked code/UI input refused')
            if path.is_file():
                relative = path.relative_to(root)
                source_file = regular(root, relative)
                target = dest / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source_file, target)
    (dest / 'config').mkdir()
    shutil.copyfile(regular(root, 'config/ai.json'), dest / 'config/ai.json')
    manifest = json.loads(regular(root, 'config/provisioning-m1.json').read_text())
    item = next(a for a in manifest['artifacts'] if a['id'] == 'gemma3-1b-model')
    for part in {p['path']: p for p in [item, *item['components']]}.values():
        if not part['path'].startswith('models/ollama/'):
            raise ValueError('Unexpected model component path')
        src = regular(root, part['path'])
        dst = dest / part['path']
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if digest(dst) != part['sha256_local']:
            raise ValueError('Model checksum mismatch')
    (dest / 'knowledge').mkdir()
    (dest / 'knowledge/rehearsal.txt').write_text(
        'M1 offline measurement fixture. The rehearsal lantern color is amber.\n'
        'This synthetic document is dedicated to the public domain under CC0.\n')
    spec = importlib.util.spec_from_file_location('measurement_index', dest / 'scripts/index.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with contextlib.redirect_stdout(io.StringIO()):
        if module.scan():
            raise ValueError('Synthetic catalog indexing failed')
    (dest / 'home').mkdir()


class RUsage(ctypes.Structure):
    # Darwin sys/resource.h rusage_info_v0, public proc_pid_rusage ABI.
    _fields_ = [('uuid', ctypes.c_uint8 * 16)] + [(name, ctypes.c_uint64) for name in (
        'user', 'system', 'idle', 'interrupt', 'pageins', 'wired', 'resident',
        'footprint', 'start', 'exit')]


def footprint(pid):
    lib = ctypes.CDLL('/usr/lib/libproc.dylib', use_errno=True)
    lib.proc_pid_rusage.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    lib.proc_pid_rusage.restype = ctypes.c_int
    usage = RUsage()
    if lib.proc_pid_rusage(pid, 0, ctypes.byref(usage)):
        return None
    return {'resident_bytes': usage.resident, 'physical_footprint_bytes': usage.footprint}


def parse_swap(raw):
    match = re.search(r'\bused\s*=\s*([\d.]+)([KMGT])\b', raw)
    if not match:
        raise ValueError('Unrecognized swap counter')
    return round(float(match[1]) * 1024 ** ('KMGT'.index(match[2]) + 1))


def system_sample():
    return {'swap_used_bytes': parse_swap(command(['/usr/sbin/sysctl', '-n', 'vm.swapusage'])),
            'pressure_level': int(command(['/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level']))}


def processes(raw, roots):
    """Classify without retaining process paths, titles, arguments or usernames."""
    rows = []
    for line in raw.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4 and parts[0].isdigit() and parts[1].isdigit() and parts[2].isdigit():
            rows.append((int(parts[0]), int(parts[1]), int(parts[2]) * 1024, parts[3]))
    groups = dict(roots)
    for _ in range(len(rows)):
        old = len(groups)
        for pid, parent, _, _ in rows:
            if parent in groups:
                groups.setdefault(pid, groups[parent])
        if len(groups) == old:
            break
    selected = []
    for pid, _, rss, executable in rows:
        group = groups.get(pid)
        # Shared WebKit services may belong to other apps: explicitly report scope.
        if '/Safari.app/' in executable or '/com.apple.WebKit.' in executable:
            group = 'safari_and_shared_webkit'
        if group:
            selected.append((pid, group, rss))
    return selected


class Sampler:
    def __init__(self, roots):
        self.roots = roots
        self.stop_event = threading.Event()
        self.samples = []
        self.errors = 0
        self.started = time.monotonic()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def sample(self):
        sample = system_sample()
        sample['elapsed_seconds'] = round(time.monotonic() - self.started, 3)
        sample['groups'] = {}
        rows = processes(command(['/bin/ps', '-axo', 'pid=,ppid=,rss=,comm=']), self.roots)
        for pid, group, rss in rows:
            values = footprint(pid)
            entry = sample['groups'].setdefault(group, {'rss_bytes': 0, 'physical_footprint_bytes': 0,
                                                        'processes': 0, 'footprint_unavailable': 0})
            entry['rss_bytes'] += rss
            entry['processes'] += 1
            if values is None:
                entry['footprint_unavailable'] += 1
            else:
                entry['physical_footprint_bytes'] += values['physical_footprint_bytes']
        for group in sample['groups'].values():
            if group['footprint_unavailable']:
                group['physical_footprint_bytes'] = None
        self.samples.append(sample)

    def run(self):
        while not self.stop_event.is_set():
            start = time.monotonic()
            try:
                self.sample()
            except (OSError, ValueError, subprocess.SubprocessError):
                self.errors += 1
            self.stop_event.wait(max(0, 1 - (time.monotonic() - start)))

    def finish(self):
        self.stop_event.set()
        self.thread.join(timeout=35)
        peaks = {}
        for sample in self.samples:
            for name, group in sample['groups'].items():
                peak = peaks.setdefault(name, {'rss_bytes': None, 'physical_footprint_bytes': None})
                for metric in peak:
                    if group[metric] is not None:
                        peak[metric] = max(peak[metric] or 0, group[metric])
        return {'interval_target_seconds': 1, 'sample_errors': self.errors, 'samples': self.samples,
                'group_sampled_peaks': peaks,
                'before': self.samples[0] if self.samples else None,
                'after': self.samples[-1] if self.samples else None}


def validate_browser(data):
    """Strict allowlist: never save a browser payload, user agent or chat text."""
    expected = ['search', 'chat_0', 'chat_1', 'chat_2', 'chat_3']
    result = {'passed': data.get('passed') is True, 'safari': data.get('safari') is True,
              'safari_version': None, 'results': []}
    version = data.get('safari_version')
    if isinstance(version, str) and re.fullmatch(r'[0-9.]{1,30}', version):
        result['safari_version'] = version
    rows = data.get('results')
    if not isinstance(rows, list) or len(rows) > 5:
        raise ValueError('Invalid measurement result count')
    for row in rows:
        if not isinstance(row, dict) or row.get('phase') not in expected:
            raise ValueError('Invalid measurement phase')
        safe = {'phase': row['phase'], 'status': row.get('status') if type(row.get('status')) is int else None,
                'valid': row.get('valid') is True, 'no_store': row.get('no_store') is True}
        for name in ('seconds', 'rendered_seconds'):
            value = row.get(name)
            if value is not None:
                if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 600:
                    raise ValueError('Invalid measurement duration')
                safe[name] = round(value, 4)
        result['results'].append(safe)
    result['passed'] &= ([row['phase'] for row in result['results']] == expected and all(
        row.get('seconds') is not None and row['valid'] and row['no_store'] and row['status'] == 200
        and (row['phase'] == 'search' or row.get('rendered_seconds') is not None)
        for row in result['results']))
    return result


def measurement_app(workspace, token, login_password=None):
    from fastapi import FastAPI, Request, HTTPException
    from fastapi.responses import HTMLResponse, Response
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from offline_kit.web import create_app, protect_browser
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1'], www_redirect=False)
    login_password = login_password or secrets.token_urlsafe(24)
    protect_browser(app, login_password)
    real = create_app(workspace, login_password=login_password)
    @app.get('/')
    def home():
        page = (workspace / 'frontend/dist/index.html').read_text()
        page = page.replace('</head>', '<script src="/measurement/driver.js"></script></head>')
        return HTMLResponse(page, headers={'Cache-Control': 'no-store', 'Content-Security-Policy':
            "default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'"})
    @app.get('/measurement/driver.js')
    def driver():
        js = (workspace / 'scripts/measure_m1_browser.js').read_text()
        return Response('const TOKEN=' + json.dumps(token) + ';\n' + js,
                        media_type='application/javascript', headers={'Cache-Control': 'no-store'})
    @app.post('/measurement/result')
    async def result(request: Request):
        if (request.headers.get('origin') != f'http://127.0.0.1:{PORT}' or
                not secrets.compare_digest(request.headers.get('x-measurement-token', ''), token)):
            raise HTTPException(403)
        raw = b''
        async for chunk in request.stream():
            raw += chunk
            if len(raw) > 8192:
                raise HTTPException(413)
        try:
            value = validate_browser(json.loads(raw))
        except (ValueError, TypeError, AttributeError):
            raise HTTPException(400)
        path = workspace / 'browser-result.json'
        if not path.exists():
            temporary = path.with_suffix('.tmp')
            temporary.write_text(json.dumps(value))
            os.replace(temporary, path)
        return {'saved': True}
    app.mount('/', real)
    return app


def get_json(port, path, login_password=None):
    with contextlib.closing(http.client.HTTPConnection('127.0.0.1', port, timeout=2)) as connection:
        headers = {}
        if login_password:
            import base64
            headers['Authorization'] = 'Basic ' + base64.b64encode(('kit:' + login_password).encode()).decode()
        connection.request('GET', path, headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError('Service not ready')
        return json.loads(response.read(1_000_000))


def wait_ready(process, port, path, login_password=None):
    until = time.monotonic() + 40
    while time.monotonic() < until:
        if process.poll() is not None:
            raise ValueError('Owned service exited during startup')
        try:
            return get_json(port, path, login_password)
        except (OSError, ValueError, http.client.HTTPException):
            time.sleep(.2)
    raise ValueError('Service startup timed out')


def stop_owned(process):
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-offline', action='store_true')
    parser.add_argument('--development', action='store_true', help='Allow a non-M1 development run; never counts as M1 evidence')
    parser.add_argument('--serve', nargs=2, metavar=('WORKSPACE', 'TOKEN'), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.serve:
        import uvicorn
        uvicorn.run(measurement_app(Path(args.serve[0]), args.serve[1], os.environ.pop('MEASUREMENT_LOGIN_PASSWORD')), host='127.0.0.1', port=PORT, access_log=False)
        return 0
    if platform.system() != 'Darwin' or not (args.confirm_offline or args.development):
        parser.error('Run on macOS with --confirm-offline after disconnecting networking')
    host = {'chip': command(['/usr/sbin/sysctl', '-n', 'machdep.cpu.brand_string']),
            'memory_bytes': int(command(['/usr/sbin/sysctl', '-n', 'hw.memsize'])),
            'macos': command(['/usr/bin/sw_vers', '-productVersion'])}
    is_target = host['chip'] == 'Apple M1' and host['memory_bytes'] == 8 * 1024**3
    if not is_target and not args.development:
        parser.error('This is not the target 8 GB M1; no measurement started')
    # Never attach to or stop an existing user's model service.
    for port in (11434, PORT):
        with socket.socket() as sock:
            try:
                sock.bind(('127.0.0.1', port))
            except OSError:
                parser.error(f'Port {port} is busy. Stop your existing toolkit session normally and retry. No service was stopped.')
    app = next((p for p in (Path.home() / 'Applications/Ollama.app', Path('/Applications/Ollama.app')) if p.is_dir()), None)
    if app is None:
        parser.error('Installed Ollama app missing; use the account whose offline setup passed')
    subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(app)], check=True)
    from storage import WorkspaceGuard
    guard = WorkspaceGuard(ROOT)
    guard.check()
    if (ROOT / 'runtime').is_symlink():
        parser.error('Symlinked runtime directory refused')
    os.umask(0o077)
    report_dir = Path(tempfile.mkdtemp(prefix='offline-kit-m1-results-', dir='/private/tmp'))
    # Preserve model/catalog I/O on SSD; all content and chat state here is synthetic.
    workspace = Path(tempfile.mkdtemp(prefix='m7-measure-', dir=ROOT / 'runtime'))
    report = {'schema_version': 1, 'host': host, 'target_m1': is_target,
              'recorded_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'network_disconnected': ('development run; physical disconnection not asserted' if args.development else 'operator confirmation, not independently verified'),
              'status': 'incomplete', 'scope': 'Synthetic Safari UI; one Search, first observed Chat and three warm-following Chats',
              'limitations': ['One-second sampled group peaks, not absolute peaks',
                'Safari/shared WebKit group may include other tabs and apps; close those before running',
                'Group physical footprints can double-count shared memory; system pressure/swap are reported separately',
                'First Chat is first observed; not a certified cold-start measurement',
                'Fetch timing includes body read/JSON inspection; rendered timing includes UI polling (50 ms)',
                'No automatic performance threshold or milestone sign-off']}
    children, streams, sampler = [], [], None
    def start(command_line, name, extra):
        stream = (workspace / name).open('w'); streams.append(stream)
        env = {k: v for k, v in os.environ.items() if 'proxy' not in k.lower() and not k.startswith('OLLAMA_')}
        env.update(extra)
        proc = subprocess.Popen(command_line, env=env, cwd=workspace, stdout=stream,
                                stderr=subprocess.STDOUT, start_new_session=True)
        children.append(proc)
        return proc
    stage = 'preparation'
    def interrupted(signum, frame):
        raise KeyboardInterrupt
    previous_term = signal.signal(signal.SIGTERM, interrupted)
    try:
        print('Preparing isolated synthetic workspace and verified model copy…', flush=True)
        prepare(ROOT, workspace)
        guard.check()
        report['input_sha256'] = {str(p.relative_to(workspace)): digest(p)
            for folder in ('scripts', 'src', 'frontend/dist', 'config')
            for p in sorted((workspace / folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}
        env = {'HOME': str(workspace / 'home'), 'OLLAMA_MODELS': str(workspace / 'models/ollama'),
               'OLLAMA_HOST': '127.0.0.1:11434', 'OLLAMA_NO_CLOUD': '1',
               'OLLAMA_MAX_LOADED_MODELS': '1', 'OLLAMA_NUM_PARALLEL': '1', 'OLLAMA_KEEP_ALIVE': '10m'}
        stage = 'ollama_startup'
        ollama = start([str(app / 'Contents/Resources/ollama'), 'serve'], 'ollama.log', env)
        wait_ready(ollama, 11434, '/api/tags')
        stage = 'ui_startup'
        token = secrets.token_urlsafe(32)
        login_password = secrets.token_urlsafe(24)
        ui = start([sys.executable, '-B', str(workspace / 'scripts/measure_m1.py'), '--serve', str(workspace), token],
                   'ui.log', {'MEASUREMENT_LOGIN_PASSWORD': login_password, 'PYTHONPATH': str(workspace / 'src'), 'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1'})
        wait_ready(ui, PORT, '/api/session', login_password)
        with open('/dev/tty', 'w') as tty:
            print(f'Safari login — username kit, password {login_password}', file=tty)
        stage = 'browser_measurement'
        sampler = Sampler({ui.pid: 'ui_python', ollama.pid: 'ollama_with_runner'})
        sampler.thread.start()
        time.sleep(2)
        print('Opening Safari. Keep the measurement tab visible; it runs automatically (up to 10 minutes).', flush=True)
        subprocess.run(['/usr/bin/open', '-a', 'Safari', f'http://127.0.0.1:{PORT}/'], check=True)
        deadline = time.monotonic() + 600
        result_path = workspace / 'browser-result.json'
        while time.monotonic() < deadline and not result_path.exists():
            guard.check()
            if ui.poll() is not None or ollama.poll() is not None:
                raise ValueError('Owned service exited during measurement')
            time.sleep(.5)
        if not result_path.exists():
            raise ValueError('Safari measurement timed out')
        report['browser'] = validate_browser(json.loads(result_path.read_text()))
        time.sleep(2)
        report['status'] = 'captured' if report['browser']['passed'] and report['browser']['safari'] else 'incomplete'
    except (Exception, KeyboardInterrupt) as exc:
        report['failure_type'] = type(exc).__name__
        report['failure_stage'] = stage
        print('Capture incomplete. A sanitized partial report will be saved.', flush=True)
    finally:
        if sampler:
            report['memory'] = sampler.finish()
            if sampler.errors or not sampler.samples or any(
                    report['memory']['group_sampled_peaks'].get(name, {}).get('physical_footprint_bytes') is None
                    for name in ('ui_python', 'ollama_with_runner', 'safari_and_shared_webkit')):
                report['status'] = 'incomplete'
        cleanup_errors = 0
        for child in reversed(children):
            try:
                stop_owned(child)
            except (OSError, subprocess.SubprocessError):
                cleanup_errors += 1
        if cleanup_errors:
            report['status'] = 'incomplete'
        report['cleanup_errors'] = cleanup_errors
        for stream in streams:
            stream.close()
        report['owned_services_stopped'] = all(p.poll() is not None for p in children)
        path = report_dir / 'report.json'
        path.write_text(json.dumps(report, indent=2) + '\n')
        try:
            guard.check()
            shutil.copyfile(path, workspace / 'report.json')
            print(f'SSD report copy: {workspace / "report.json"}', flush=True)
        except (OSError, ValueError, RuntimeError):
            print('SSD report copy unavailable; use the internal report below.', flush=True)
        signal.signal(signal.SIGTERM, previous_term)
        print(f"Result: {report['status']}\nSend this file: {path}\nSynthetic workspace retained: {workspace}", flush=True)
    return 0 if report['status'] == 'captured' else 1


if __name__ == '__main__':
    sys.exit(main())

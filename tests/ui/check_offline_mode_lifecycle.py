"""Disposable real-browser/Ollama lifecycle validation; no model downloads.

Run manually on macOS with an installed Playwright browser and Ollama:
  python3 -B tests/ui/check_offline_mode_lifecycle.py --model-store PATH --output PATH
Only the selected model's verified blobs are copied; installed state is never opened.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/offline-mode'))
from lifecycle import spawn


def process_table():
    rows = subprocess.check_output(['/bin/ps', '-axo', 'pid=,ppid=,stat='], text=True)
    return {int(p): (int(parent), state) for p, parent, state in
            (line.split() for line in rows.splitlines())}


def descendants(known, table):
    while True:
        found = {pid for pid, (parent, _) in table.items() if parent in known}
        if found <= known:
            return
        known.update(found)


def live_pids(known, table):
    return {pid for pid in known if pid in table and not table[pid][1].startswith('Z')}


def copy_model(source, target):
    relative = Path('manifests/registry.ollama.ai/library/gemma3/1b')
    raw = (source/relative).read_bytes()
    manifest = json.loads(raw)
    (target/relative).parent.mkdir(parents=True)
    (target/relative).write_bytes(raw)
    (target/'blobs').mkdir()
    for entry in [manifest['config'], *manifest['layers']]:
        digest = entry['digest']
        if not re.fullmatch(r'sha256:[a-f0-9]{64}', digest):
            raise ValueError('Invalid local model digest')
        name = digest.replace(':', '-')
        original = source/'blobs'/name
        copied = target/'blobs'/name
        shutil.copy2(original, copied)
        with copied.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != digest.split(':')[1] or copied.stat().st_size != entry['size']:
            raise ValueError('Local model blob failed verification')
    return hashlib.sha256(raw).hexdigest()


def run_case(root, home, scenario):
    command = [sys.executable, '-IBu', str(ROOT/'tools/offline-mode/browser.py'),
               'offline-kit', '--headless', '--fixture-root', str(root)]
    if scenario == 'inference_and_browser_close':
        command.append('--smoke-check')
    env = dict(os.environ, HOME=str(home), PYTHONDONTWRITEBYTECODE='1',
               PLAYWRIGHT_BROWSERS_PATH=os.environ.get('PLAYWRIGHT_BROWSERS_PATH',
                   str(Path.home()/'Library/Caches/ms-playwright')))
    proc = spawn(command, env=env, stdin=subprocess.DEVNULL,
                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = queue.Queue()
    def read():
        for line in proc.stdout:
            lines.put(line.rstrip())
    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    known = {proc.pid}
    logs = []
    backend = model_guard = None
    ports = []
    triggered = False
    finished = False
    deadline = time.monotonic()+180
    failure_at = None
    try:
        while time.monotonic() < deadline:
            table = process_table()
            descendants(known, table)
            while not lines.empty():
                line = lines.get_nowait()
                logs.append(line)
                match = re.search(r'controller (\d+) model supervisor (\d+)', line)
                if match:
                    backend, model_guard = map(int, match.groups())
                    known.update((backend, model_guard))
                    if scenario == 'backend_startup_kill' and not triggered:
                        triggered = True
                        failure_at = time.monotonic()
                        os.kill(backend, signal.SIGKILL)
                if line.startswith('READY '):
                    ports = list(map(int, line.split()[1:]))
                if line.startswith('Local UI ready') and not triggered:
                    triggered = True
                    failure_at = time.monotonic()
                    if scenario == 'backend_kill':
                        os.kill(backend, signal.SIGKILL)
                    elif scenario == 'model_kill':
                        children = [p for p, (parent, state) in table.items()
                                    if parent == model_guard and not state.startswith('Z')]
                        if len(children) != 1:
                            raise AssertionError('Expected one supervised model process')
                        os.kill(children[0], signal.SIGKILL)
                    elif scenario == 'browser_controller_kill':
                        proc.kill()
            if proc.poll() is not None:
                finished = True
                break
            time.sleep(.05)
        if not finished:
            raise AssertionError('Browser session exceeded validation deadline')
        reader.join(timeout=2)
        while not lines.empty():
            logs.append(lines.get_nowait())
        if not triggered:
            raise AssertionError('Browser never became ready: '+ '\n'.join(logs[-60:]))
        if scenario == 'inference_and_browser_close':
            if proc.returncode != 0:
                raise AssertionError('Smoke check failed: '+ '\n'.join(logs[-60:]))
            if any('Traceback (most recent call last)' in line or line.startswith('ERROR:') for line in logs):
                raise AssertionError('Normal closure emitted an error: '+ '\n'.join(logs[-60:]))
            for required in ('PASS private model inference', 'PASS installed model discovery',
                             'PASS blocked actions and external browser request'):
                if not any(required in line for line in logs):
                    raise AssertionError('Missing check: '+required)
        elif proc.returncode == 0:
            raise AssertionError('Failure must produce a nonzero controller exit')
        deadline = time.monotonic()+10
        while time.monotonic() < deadline:
            table = process_table()
            descendants(known, table)
            live = live_pids(known, table)
            if not live:
                break
            time.sleep(.1)
        if live:
            raise AssertionError('Session left live descendant processes: '+str(sorted(live)))
        for port in ports:
            with socket.socket() as probe:
                probe.settimeout(.5)
                if probe.connect_ex(('127.0.0.1',port)) == 0:
                    raise AssertionError('Fixture listener survived cleanup')
        return {'scenario':scenario, 'status':'passed', 'exit_code':proc.returncode,
                'observed_processes':len(known), 'live_descendants_after_cleanup':0, 'closed_ui_listeners':len(ports),
                'seconds_after_ready':round(time.monotonic()-failure_at, 2), 'log':logs}
    finally:
        # Only fixture-owned process IDs are eligible for emergency teardown.
        table = process_table()
        descendants(known, table)
        for pid in live_pids(known, table):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        proc.wait(timeout=5)
        proc.stdout.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-store', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT/'src'))
    from offline_kit.offline_policy import require_native_browser_enforcement, NativeEnforcementUnavailable
    try:
        require_native_browser_enforcement()
    except NativeEnforcementUnavailable as exc:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps({'status':'blocked', 'scenarios':[],
            'reason':str(exc), 'native_enforcement':'not-qualified'}, indent=2)+'\n')
        print(str(exc))
        return 2
    result = {'status':'running', 'scenarios':[], 'model':'gemma3:1b',
              'limitations':['Software-only local host observation; no physical acceptance.',
                             'No process-wide packet capture or production enrollment.']}
    try:
        with tempfile.TemporaryDirectory(prefix='offlink-lifecycle-', dir='/private/tmp') as tmp:
            root = Path(tmp)/'workspace'
            root.mkdir()
            for name in ('src', 'scripts', 'config', 'packages/contracts', 'schemas', 'frontend/dist'):
                shutil.copytree(ROOT/name, root/name, ignore=shutil.ignore_patterns('__pycache__'))
            (root/'index').mkdir()
            result['model_manifest_sha256'] = copy_model(args.model_store, root/'models/ollama')
            for scenario in ('inference_and_browser_close','backend_kill','model_kill',
                             'browser_controller_kill', 'backend_startup_kill'):
                home = Path(tmp)/scenario
                home.mkdir()
                result['scenarios'].append(run_case(root, home, scenario))
                print('PASS', scenario, flush=True)
            result['status'] = 'passed'
    except BaseException as exc:
        result['status'] = 'failed'
        result['failure'] = str(exc)
        raise
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    raise SystemExit(main())

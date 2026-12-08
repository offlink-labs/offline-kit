"""Audit a trusted local runtime in a disposable relocated bundle; no installation.

This is a feasibility probe, not a signing, dependency-closure or OS certification.
The interpreter and site-packages supplied by the caller will be executed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile


MACH_MAGICS = {bytes.fromhex(x) for x in (
    'feedface', 'cefaedfe', 'feedfacf', 'cffaedfe',
    'cafebabe', 'bebafeca', 'cafebabf', 'bfbafeca')}


def version(value):
    parts = tuple(int(p) for p in value.split('.'))
    return parts + (0,) * (3 - len(parts))


def parse_load_commands(output):
    """Retain dependency commands, excluding a dylib's own LC_ID_DYLIB."""
    minimums, dependencies, rpaths = [], [], []
    for block in re.split(r'Load command \d+', output)[1:]:
        command = re.search(r'\bcmd (LC_\w+)', block)
        if not command:
            continue
        name = command.group(1)
        if name in ('LC_BUILD_VERSION', 'LC_VERSION_MIN_MACOSX'):
            match = re.search(r'\b(?:minos|version) ([\d.]+)', block)
            if match:
                minimums.append(match.group(1))
        if name in ('LC_LOAD_DYLIB', 'LC_LOAD_WEAK_DYLIB', 'LC_REEXPORT_DYLIB',
                    'LC_LOAD_UPWARD_DYLIB'):
            match = re.search(r'\bname (.+?) \(offset', block)
            if match:
                dependencies.append(match.group(1))
        if name == 'LC_RPATH':
            match = re.search(r'\bpath (.+?) \(offset', block)
            if match:
                rpaths.append(match.group(1))
    return minimums, dependencies, rpaths


def external_path(value):
    return value.startswith('/') and not value.startswith(('/usr/lib/', '/System/Library/'))


def validate_tree(root):
    """Reject links outside the trusted input before copy/execution."""
    root = root.resolve(strict=True)
    for path in root.rglob('*'):
        if path.is_symlink():
            target = path.resolve(strict=True)
            if not target.is_relative_to(root):
                raise ValueError('input contains an escaping symlink: ' + str(path.relative_to(root)))
        elif not path.is_dir() and not path.is_file():
            raise ValueError('input contains a special file')


def digest_tree(root):
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_file() and not path.is_symlink():
            result[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


SMOKE = r'''
import asyncio, ctypes, importlib.metadata, json, pathlib, sqlite3, ssl, sys
import fastapi, uvicorn, pydantic_core
root = pathlib.Path(sys.prefix).resolve()
assert root == pathlib.Path(sys.argv[1]).resolve()
for module in (fastapi, uvicorn, pydantic_core):
    assert pathlib.Path(module.__file__).resolve().is_relative_to(root)
with sqlite3.connect(':memory:') as db:
    db.execute('CREATE VIRTUAL TABLE docs USING fts5(body)')
    db.execute('INSERT INTO docs VALUES (?)', ('blue travel pouch',))
    assert db.execute("SELECT body FROM docs WHERE docs MATCH 'pouch'").fetchone()[0] == 'blue travel pouch'
app = fastapi.FastAPI()
@app.get('/probe')
def probe(): return {'ready': True}
async def check():
    messages = []
    async def receive(): return {'type':'http.request', 'body':b'', 'more_body':False}
    async def send(message): messages.append(message)
    await app({'type':'http','asgi':{'version':'3.0'},'http_version':'1.1',
               'method':'GET','scheme':'http','path':'/probe','raw_path':b'/probe',
               'query_string':b'','root_path':'','headers':[],
               'server':('127.0.0.1',0),'client':('127.0.0.1',1)}, receive, send)
    assert messages[0]['status'] == 200
    assert json.loads(b''.join(m.get('body',b'') for m in messages)) == {'ready':True}
asyncio.run(check())
dyld = ctypes.CDLL(None)
dyld._dyld_image_count.restype = ctypes.c_uint32
dyld._dyld_get_image_name.argtypes = [ctypes.c_uint32]
dyld._dyld_get_image_name.restype = ctypes.c_char_p
external_images = []
bundled_images = []
for i in range(dyld._dyld_image_count()):
    name = dyld._dyld_get_image_name(i).decode()
    path = pathlib.Path(name).resolve()
    if path.is_relative_to(root): bundled_images.append(str(path.relative_to(root)))
    elif not name.startswith(('/usr/lib/', '/System/Library/')):
        # Retain dependency identity without leaking host account or temp paths.
        external_images.append(path.name)
print(json.dumps({'python':sys.version.split()[0], 'ssl':ssl.OPENSSL_VERSION,
                  'sqlite':sqlite3.sqlite_version, 'fts5':True, 'asgi_request':True,
                  'imports':{name:importlib.metadata.version(name) for name in ('fastapi','uvicorn','pydantic-core')},
                  'external_native_images':external_images, 'bundled_native_images':bundled_images,
                  'isolated':bool(sys.flags.isolated), 'relocated_prefix':True}))
'''


def audit(runtime, site_packages, target):
    if platform.system() != 'Darwin':
        raise ValueError('native audit requires macOS')
    for root in (runtime, site_packages):
        validate_tree(root)
    report = {'schema_version': 1, 'target_macos': target,
              'host': {'macos': platform.mac_ver()[0], 'architecture': platform.machine()},
              'scope': 'relocated runtime and dependency smoke; not full Offline Kit startup',
              'native_files': [], 'blockers': [], 'limitations': [
                  'No minimum-OS device execution, signing, notarization or Gatekeeper assessment.',
                  'Static dependency inventory does not prove complete dyld resolution.',
                  'ASGI smoke does not start a listening server or the Offline Kit application.',
                  'Offline dependency availability is tested; network isolation is not enforced.']}
    with tempfile.TemporaryDirectory(prefix='offline-kit-runtime-audit-') as temporary:
        base = Path(temporary)
        bundled = base / 'Relocated App With Spaces.app/Contents/Resources/python'
        shutil.copytree(runtime, bundled, symlinks=True,
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        library_dirs = sorted((bundled / 'lib').glob('python3.*'))
        if len(library_dirs) != 1:
            raise ValueError('expected one Python standard library directory')
        destination = library_dirs[0] / 'site-packages'
        shutil.copytree(site_packages, destination, dirs_exist_ok=True, symlinks=True,
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        # Prevent .pth code/path additions from weakening the isolated probe.
        if list(destination.glob('*.pth')):
            raise ValueError('site-packages contains .pth files; review before auditing')
        validate_tree(bundled)
        before = digest_tree(bundled)
        report['bundle_files_sha256'] = before
        for path in sorted(bundled.rglob('*')):
            if not path.is_file() or path.is_symlink():
                continue
            with path.open('rb') as stream:
                if stream.read(4) not in MACH_MAGICS:
                    continue
            relative = path.relative_to(bundled).as_posix()
            commands = subprocess.run(['/usr/bin/otool', '-arch', 'arm64', '-l', str(path)],
                                      capture_output=True, text=True, timeout=30)
            arches = subprocess.run(['/usr/bin/lipo', '-archs', str(path)],
                                    capture_output=True, text=True, timeout=30)
            minimums, dependencies, rpaths = parse_load_commands(commands.stdout)
            problems = []
            if commands.returncode or arches.returncode or 'arm64' not in arches.stdout.split():
                problems.append('arm64 inspection failed')
            if not minimums:
                problems.append('minimum macOS unknown')
            if any(version(v) > version(target) for v in minimums):
                problems.append('minimum macOS exceeds target')
            if any(external_path(p) for p in dependencies + rpaths):
                problems.append('non-system absolute dependency or rpath')
            report['native_files'].append({'path':relative, 'architectures':arches.stdout.strip().split(),
                                          'minimum_macos':minimums, 'dependencies':dependencies,
                                          'rpaths':rpaths, 'problems':problems})
            report['blockers'].extend(relative + ': ' + p for p in problems)
        if not report['native_files']:
            report['blockers'].append('no Mach-O files found')
        (base / 'empty-home').mkdir()
        interpreter = bundled / 'bin/python3'
        env = {'PATH':'/usr/bin:/bin', 'HOME':str(base / 'empty-home'),
               'TMPDIR':str(base), 'LANG':'en_US.UTF-8'}
        try:
            result = subprocess.run([str(interpreter), '-I', '-B', '-c', SMOKE, str(bundled)],
                                    cwd=base / 'empty-home', env=env,
                                    capture_output=True, text=True, timeout=60)
            if result.returncode:
                # Avoid leaking traceback paths/usernames into distributable evidence.
                report['smoke'] = {'passed':False, 'exit_code':result.returncode}
                report['blockers'].append('relocated runtime smoke failed')
            else:
                report['smoke'] = {'passed':True, **json.loads(result.stdout)}
                if report['smoke']['external_native_images']:
                    report['blockers'].append('smoke loaded non-system native libraries outside bundle')
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
            report['smoke'] = {'passed':False, 'reason':'execution or output failure'}
            report['blockers'].append('relocated runtime smoke failed')
        report['bundle_unchanged'] = digest_tree(bundled) == before
        if not report['bundle_unchanged']:
            report['blockers'].append('runtime wrote into application resources')
    report['target_feasibility_passed'] = not report['blockers']
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--site-packages', type=Path, required=True)
    parser.add_argument('--target-macos', default='14.0')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    version(args.target_macos)
    result = audit(args.runtime.resolve(strict=True), args.site_packages.resolve(strict=True), args.target_macos)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'target_feasibility_passed':result['target_feasibility_passed'],
                      'native_files':len(result['native_files']),
                      'blockers':len(result['blockers']), 'smoke':result['smoke']}))
    return 0 if result['target_feasibility_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

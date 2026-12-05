#!/usr/bin/env python3
"""Exact-artifact, build-only restriction for GHSA-fc5q-39xc-vjpf."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ADVISORY = 'GHSA-fc5q-39xc-vjpf'
GUARD = "\n  if (typeof input === 'string' && /[()]/.test(input)) { throw new Error('OFFLINE_KIT_UNSUPPORTED_GLOB'); }"
SIGNATURES = ('const parse = (input, options) => {', 'parse.fastpaths = (input, options) => {')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def restricted(data):
    text = data.decode('utf-8')
    for signature in SIGNATURES:
        if text.count(signature) != 1:
            raise ValueError('Unexpected Picomatch parser structure')
        text = text.replace(signature, signature + GUARD)
    return text.encode('utf-8')


def files(directory):
    directory = Path(directory)
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('Missing or linked Picomatch directory')
    result = {}
    for parent, dirs, names in os.walk(directory, followlinks=False):
        for name in dirs + names:
            path = Path(parent) / name
            if path.is_symlink():
                raise ValueError('Linked Picomatch content')
            if name in names:
                if not path.is_file():
                    raise ValueError('Non-file Picomatch content')
                result[path.relative_to(directory).as_posix()] = sha(path.read_bytes())
    return result


def package(root, scope, spec):
    """Inventory every nested copy, including symlinked package directories."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Missing or linked dependency root')
    expected = spec['copies'][scope]
    if (root / 'node_modules').is_symlink():
        raise ValueError('Linked dependency root')
    found = []
    for parent, dirs, names in os.walk(root / 'node_modules', followlinks=False):
        for name in dirs + names:
            path = Path(parent) / name
            if name == 'picomatch':
                found.append(path.relative_to(root).as_posix())
            if path.is_symlink() and name in dirs:
                raise ValueError('Linked dependency directory')
        metadata = Path(parent) / 'package.json'
        if metadata.is_file() and not metadata.is_symlink():
            if json.loads(metadata.read_text()).get('name') == 'picomatch':
                relative = Path(parent).relative_to(root).as_posix()
                if relative not in found:
                    found.append(relative)
    if found != [expected['path']]:
        raise ValueError('Missing or unexpected Picomatch copies')
    path = root / expected['path']
    for ancestor in (path, *path.parents):
        if ancestor == root.parent:
            break
        if ancestor.is_symlink():
            raise ValueError('Linked Picomatch ancestor')
    return path, spec['versions'][expected['version']]


def enforce(root, scope, spec, *, apply=False):
    path, record = package(root, scope, spec)
    actual = files(path)
    if apply and actual == record['original_files']:
        parser = path / 'lib/parse.js'
        data = restricted(parser.read_bytes())
        if sha(data) != record['restricted_files']['lib/parse.js']:
            raise ValueError('Unexpected restriction output')
        fd, temporary = tempfile.mkstemp(dir=parser.parent)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
            os.chmod(temporary, parser.stat().st_mode & 0o777)
            os.replace(temporary, parser)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        actual = files(path)
    if actual != record['restricted_files']:
        raise ValueError('Unrestricted or tampered Picomatch package')
    return path


def probe(node, package_dir, root=ROOT):
    subprocess.run([str(node), str(root / 'tests/ui/check_picomatch_guard.cjs'), str(package_dir)],
                   check=True, timeout=15, capture_output=True, text=True)


def load_spec(root=ROOT):
    return json.loads((root / 'config/picomatch-mitigation.json').read_text())

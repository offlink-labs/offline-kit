#!/usr/bin/env python3
"""Fetch and unpack the reviewed npm CLI without executing a bootstrap npm."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import ssl
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
MAX_ARCHIVE = 20 * 1024 * 1024
MAX_EXPANDED = 100 * 1024 * 1024


def artifact_record(root):
    manifest = json.loads((root / 'config/provisioning.json').read_text())
    records = [a for a in manifest['artifacts'] if a.get('id') == 'npm-cli']
    if len(records) != 1:
        raise ValueError('Exactly one reviewed npm-cli artifact is required')
    record = records[0]
    version = record.get('version', '')
    digest = record.get('sha256_local', '')
    package = json.loads((root / 'frontend/package.json').read_text())
    if (not re.fullmatch(r'\d+\.\d+\.\d+', version)
            or not re.fullmatch(r'[0-9a-f]{64}', digest)
            or record.get('publisher_reviewed') is not True
            or package.get('packageManager') != f'npm@{version}'
            or record.get('source_url') != f'https://registry.npmjs.org/npm/-/npm-{version}.tgz'):
        raise ValueError('npm version, publisher URL, digest and frontend pin must agree')
    return record


def download(record):
    url = record['source_url']
    with urllib.request.urlopen(url, timeout=30, context=ssl.create_default_context()) as response:
        if response.geturl() != url:
            raise ValueError('Unexpected npm download redirect')
        data = response.read(MAX_ARCHIVE + 1)
    if len(data) > MAX_ARCHIVE:
        raise ValueError('npm archive exceeds download limit')
    return data


def qualified_data(root, record, *, online=False, archive=None):
    if __package__:
        from .qualify_npm import assemble
    else:
        from qualify_npm import assemble

    source = Path(archive) if archive else root / record['path']
    base = download(record) if online else source.read_bytes()
    if not online and hashlib.sha256(base).hexdigest() == record['qualified_sha256']:
        return base

    def read_component(pin):
        if online:
            return download({'source_url': pin['url']})
        return (source.parent / pin['url'].rsplit('/', 1)[1]).read_bytes()

    result = assemble(root, base, record, read_component)
    if hashlib.sha256(result).hexdigest() != record['qualified_sha256']:
        raise ValueError('Qualified npm toolchain digest mismatch')
    return result


def require_new_destination(destination):
    if os.path.lexists(destination):
        raise ValueError('npm destination already exists')
    if not destination.parent.is_dir():
        raise ValueError('npm destination parent must already exist')
    if any(p.is_symlink() for p in (destination.parent, *destination.parent.parents)):
        raise ValueError('npm destination parent contains a symbolic link')


def unpack(data, record, destination):
    destination = Path(os.path.abspath(destination))
    require_new_destination(destination)
    if len(data) > MAX_ARCHIVE or hashlib.sha256(data).hexdigest() != record['sha256_local']:
        raise ValueError('npm archive digest or size does not match reviewed metadata')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:*') as archive:
        members = archive.getmembers()
        if not members or len(members) > 10000 or sum(m.size for m in members) > MAX_EXPANDED:
            raise ValueError('npm archive exceeds extraction limits')
        names = set()
        for member in members:
            name = member.name.rstrip('/')
            parts = name.split('/')
            if (not name or parts[0] != 'package' or '\\' in name
                    or any(part in ('', '.', '..') for part in parts)
                    or any(ord(char) < 32 for char in name)
                    or name in names or not (member.isfile() or member.isdir())):
                raise ValueError('Unsafe, duplicate or linked entry in npm archive')
            names.add(name)
        if not {'package/package.json', 'package/bin/npm-cli.js'} <= names:
            raise ValueError('npm package metadata or CLI is missing')
        metadata = json.load(archive.extractfile('package/package.json'))
        if metadata.get('name') != 'npm' or metadata.get('version') != record['version']:
            raise ValueError('npm archive package identity differs from reviewed metadata')
        destination.mkdir(mode=0o700)
        try:
            for member in members:
                target = destination.joinpath(*PurePosixPath(member.name).parts)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.extractfile(member) as source, target.open('xb') as output:
                        shutil.copyfileobj(source, output)
                    target.chmod(0o755 if member.mode & 0o111 else 0o644)
        except Exception:
            shutil.rmtree(destination)
            raise
    return destination / 'package/bin/npm-cli.js'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args(argv)
    require_new_destination(Path(os.path.abspath(args.destination)))
    record = artifact_record(args.root)
    data = qualified_data(args.root, record, online=True)
    print(unpack(data, {**record, "sha256_local": record["qualified_sha256"]}, args.destination))


if __name__ == '__main__':
    main()

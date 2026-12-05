#!/usr/bin/env python3
"""Select the frontend-pinned Node/npm from verified staged archives."""
import hashlib
import fcntl
import inspect
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import stat
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import prepare_npm_ci  # noqa: E402


def artifact(root, manifest_name, artifact_id):
    manifest = json.loads((root / manifest_name).read_text())
    found = [entry for entry in manifest['artifacts'] if entry.get('id') == artifact_id]
    if len(found) != 1 or found[0].get('publisher_reviewed') is not True:
        raise ValueError(f'{artifact_id} is missing or not publisher-reviewed')
    item = found[0]
    if (not isinstance(item.get('version'), str) or
            not isinstance(item.get('sha256_local'), str) or
            len(item['sha256_local']) != 64):
        raise ValueError(f'{artifact_id} has incomplete pinned metadata')
    unresolved = root / item['path']
    path = unresolved.resolve()
    if not path.is_relative_to(root.resolve()) or unresolved.is_symlink() or not path.is_file():
        raise ValueError(f'{artifact_id} path is missing, linked or outside the checkout')
    return item, path


def node_archive_extract(archive_path, expected_hash, destination, top_name):
    data_hash = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    if data_hash != expected_hash:
        raise ValueError('Staged Node archive SHA-256 does not match provisioning metadata')
    with tarfile.open(archive_path, 'r:gz') as archive:
        members = archive.getmembers()
        if not members or len(members) > 20000 or sum(m.size for m in members) > 400_000_000:
            raise ValueError('Staged Node archive has invalid extraction limits')
        for member in members:
            path = PurePosixPath(member.name)
            if (path.is_absolute() or not path.parts or path.parts[0] != top_name or
                    any(part in ('', '.', '..') for part in path.parts) or
                    not (member.isfile() or member.isdir() or member.issym())):
                raise ValueError('Staged Node archive contains an unsafe entry')
            if member.issym():
                target = PurePosixPath(member.linkname)
                if target.is_absolute():
                    raise ValueError('Staged Node archive contains an absolute link')
                stack = list(path.parent.parts)
                for part in target.parts:
                    if part in ('', '.'):
                        continue
                    if part == '..':
                        if len(stack) <= 1:
                            raise ValueError('Staged Node archive link escapes its root')
                        stack.pop()
                    else:
                        stack.append(part)
                if not stack or stack[0] != top_name:
                    raise ValueError('Staged Node archive link escapes its root')
        if 'filter' in inspect.signature(archive.extractall).parameters:
            archive.extractall(destination, members=members, filter='fully_trusted')
        else:
            archive.extractall(destination, members=members)
    extracted = destination / top_name
    if not (extracted / 'bin/node').is_file():
        raise ValueError('Staged Node archive is missing bin/node')
    return extracted


def tree_hash(root):
    """Hash extracted files, executable bits and symlink targets deterministically."""
    records = []
    for current, directories, files in os.walk(root, followlinks=False):
        directories.sort()
        files.sort()
        for name in directories + files:
            path = Path(current) / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                records.append(['link', relative, os.readlink(path)])
            elif path.is_dir():
                records.append(['dir', relative])
            elif path.is_file():
                records.append(['file', relative, stat.S_IMODE(path.stat().st_mode),
                                hashlib.sha256(path.read_bytes()).hexdigest()])
            else:
                raise ValueError('Extracted tool cache contains a special file')
    encoded = json.dumps(records, separators=(',', ':'), ensure_ascii=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def tool_paths():
    if sys.platform != 'darwin' or platform.machine() != 'arm64':
        raise ValueError('The reviewed frontend tool archive currently supports macOS arm64 only')
    node_version = (ROOT / 'frontend/.node-version').read_text().strip()
    package = json.loads((ROOT / 'frontend/package.json').read_text())
    npm_version = package.get('packageManager', '').removeprefix('npm@')
    if not node_version or not npm_version or package.get('packageManager') != f'npm@{npm_version}':
        raise ValueError('Frontend Node/npm pins are missing or invalid')

    node, node_archive = artifact(ROOT, 'config/provisioning-m1.json', 'node-host')
    npm = prepare_npm_ci.artifact_record(ROOT)
    npm_archive = ROOT / npm['path']
    if node['version'] != node_version or npm['version'] != npm_version:
        raise ValueError('Frontend pins do not match reviewed staged tool metadata')
    cache_parent = ROOT / '.build-tools/ui-build'
    cache_parent.mkdir(parents=True, exist_ok=True)
    if any(path.is_symlink() for path in (cache_parent, *cache_parent.parents)):
        raise ValueError('Build tool cache path contains a symbolic link')
    cache_root = cache_parent / f'node-{node_version}-npm-{npm_version}'
    node_root = cache_root / 'node'
    npm_root = cache_root / 'npm'
    marker = cache_root / '.verified'
    if cache_root.is_symlink():
        raise ValueError('Versioned build tool cache is a symbolic link')
    expected_metadata = {
        'node_version': node_version, 'node_sha256': node['sha256_local'],
        'npm_version': npm_version, 'npm_sha256': npm['qualified_sha256'],
    }
    with (cache_parent / '.selector.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        valid_cache = False
        node_binary = node_root / 'bin/node'
        npm_cli = npm_root / 'bin/npm-cli.js'
        if (not marker.is_symlink() and not node_root.is_symlink() and not npm_root.is_symlink()
                and not node_binary.is_symlink() and not npm_cli.is_symlink()
                and marker.is_file() and node_binary.is_file() and npm_cli.is_file()):
            try:
                existing_marker = json.loads(marker.read_text())
                valid_cache = (
                    all(existing_marker.get(key) == value for key, value in expected_metadata.items()) and
                    existing_marker.get('node_tree_sha256') == tree_hash(node_root) and
                    existing_marker.get('npm_tree_sha256') == tree_hash(npm_root)
                )
            except (OSError, json.JSONDecodeError):
                valid_cache = False
        if not valid_cache:
            if cache_root.exists():
                shutil.rmtree(cache_root)
            cache_root.mkdir(parents=True)
            with tarfile.open(node_archive, 'r:gz') as archive:
                first = next((m for m in archive.getmembers() if m.name), None)
            if first is None:
                raise ValueError('Staged Node archive is empty')
            node_top = PurePosixPath(first.name).parts[0]
            temp_extract = cache_root / 'node-extract'
            temp_extract.mkdir()
            extracted_node = node_archive_extract(node_archive, node['sha256_local'], temp_extract, node_top)
            shutil.move(str(extracted_node), str(node_root))
            shutil.rmtree(temp_extract)

            npm_extract = cache_root / 'npm-extract'
            data = prepare_npm_ci.qualified_data(ROOT, npm, archive=npm_archive)
            prepare_npm_ci.unpack(data, {**npm, 'sha256_local': npm['qualified_sha256']}, npm_extract)
            shutil.move(str(npm_extract / 'package'), str(npm_root))
            shutil.rmtree(npm_extract)
            marker.write_text(json.dumps({
                **expected_metadata,
                'node_tree_sha256': tree_hash(node_root),
                'npm_tree_sha256': tree_hash(npm_root),
            }, sort_keys=True) + '\n')
        fcntl.flock(lock, fcntl.LOCK_UN)
    return node_root / 'bin/node', npm_root / 'bin/npm-cli.js'


def main(argv):
    if len(argv) < 2 or argv[1] not in ('node', 'npm'):
        print('Usage: ui_toolchain.py node|npm [args...]', file=sys.stderr)
        return 2
    try:
        node, npm = tool_paths()
    except (OSError, ValueError, KeyError, json.JSONDecodeError, tarfile.TarError) as exc:
        print(f'Cannot select reviewed staged frontend tools: {exc}', file=sys.stderr)
        return 1
    if argv[1] == 'node':
        os.execv(str(node), [str(node), *argv[2:]])
    os.execv(str(node), [str(node), str(npm), *argv[2:]])


if __name__ == '__main__':
    sys.exit(main(sys.argv))

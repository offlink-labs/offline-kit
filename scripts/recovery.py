#!/usr/bin/env python3
"""Explicit, verified backup of personal projects and small catalog metadata."""
import argparse
from contextlib import contextmanager
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import uuid


sys.path.insert(0, str(Path(__file__).resolve().parent))
from storage import StorageError, WorkspaceGuard

ROOT = Path(__file__).resolve().parent.parent
INCLUDED = ('config', 'projects', 'index/library-state.json',
            'metadata/product/identities.json', 'metadata/product/identities.previous.json')
SKIP_DIRS = {'.venv', 'venv', 'node_modules', '__pycache__', '.cache'}


class RecoveryError(RuntimeError):
    pass


class MountGuard(WorkspaceGuard):
    def _identity(self):
        try:
            return super()._identity()
        except StorageError as exc:
            raise RecoveryError(str(exc)) from exc

    def check(self):
        try:
            super().check()
        except StorageError as exc:
            raise RecoveryError(str(exc)) from exc


def _safe_relative(value):
    if not isinstance(value, str) or '\\' in value or any(ord(c) < 32 for c in value):
        raise RecoveryError('Backup path must be a relative POSIX string')
    path = Path(value)
    if path.is_absolute() or any(p in ('', '.', '..') for p in value.split('/')):
        raise RecoveryError(f'Unsafe backup path: {value}')
    return path


def _open_directory(path, create=False):
    """Pin a directory, allowing only macOS's standard /tmp and /var aliases."""
    # Do not resolve user-controlled symlinks before the descriptor walk: that
    # would turn a racing link into an apparently safe canonical path.
    canonical = Path(os.path.abspath(path))
    if sys.platform == 'darwin' and len(canonical.parts) > 1 and canonical.parts[1] in ('tmp', 'var'):
        canonical = Path('/private').joinpath(*canonical.parts[1:])
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in canonical.parts[1:]:
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


@contextmanager
def _open_file(root_fd, relative):
    parts = _safe_relative(str(relative)).parts
    fd = os.dup(root_fd)
    file_fd = None
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        if not stat.S_ISREG(os.fstat(file_fd).st_mode):
            raise RecoveryError('Backup input must be a regular file')
        yield file_fd
    finally:
        if file_fd is not None:
            os.close(file_fd)
        os.close(fd)


def _fingerprint(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            info.st_ctime_ns, info.st_mode)


def _check_directory(path, fd):
    current = os.stat(path, follow_symlinks=False)
    pinned = os.fstat(fd)
    if not stat.S_ISDIR(current.st_mode) or (current.st_dev, current.st_ino) != (pinned.st_dev, pinned.st_ino):
        raise RecoveryError('Backup or restore directory changed during operation')


@contextmanager
def _new_file(root_fd, relative):
    parts = _safe_relative(str(relative)).parts
    parent = os.dup(root_fd)
    fd = None
    try:
        for part in parts[:-1]:
            try:
                os.mkdir(part, 0o700, dir_fd=parent)
            except FileExistsError:
                pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = child
        fd = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=parent)
        yield fd
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)


def _copy_file(root_fd, relative, stage_fd, expected=None):
    with _open_file(root_fd, relative) as source, _new_file(stage_fd, relative) as destination:
        before = os.fstat(source)
        digest = hashlib.sha256()
        size = 0
        while block := os.read(source, 1024 * 1024):
            digest.update(block)
            size += len(block)
            remaining = memoryview(block)
            while remaining:
                remaining = remaining[os.write(destination, remaining):]
        if _fingerprint(before) != _fingerprint(os.fstat(source)) or size != before.st_size:
            raise RecoveryError('Source file changed while copying; retry with projects idle')
        entry = {'path': str(relative), 'size': size, 'sha256': digest.hexdigest(),
                 'mode': stat.S_IMODE(before.st_mode) & 0o777}
        if expected is not None:
            if size != expected['size'] or entry['sha256'] != expected['sha256']:
                raise RecoveryError(f'Restored checksum mismatch: {relative}')
            os.fchmod(destination, expected.get('mode', entry['mode']))
        os.fsync(destination)
        return entry


def _publish(parent_fd, stage_name, target_name):
    """Atomic directory publication that never replaces a racing destination."""
    library = ctypes.CDLL(None, use_errno=True)
    if sys.platform == 'darwin':
        rename = library.renameatx_np
        flag = 4  # RENAME_EXCL
    elif sys.platform.startswith('linux') and hasattr(library, 'renameat2'):
        rename = library.renameat2
        flag = 1  # RENAME_NOREPLACE
    else:
        raise RecoveryError('Exclusive snapshot publication is unsupported on this platform')
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(parent_fd, os.fsencode(stage_name), parent_fd, os.fsencode(target_name), flag):
        error = ctypes.get_errno()
        if error in (errno.EEXIST, errno.ENOTEMPTY):
            raise RecoveryError('Destination already exists; nothing was overwritten')
        raise OSError(error, os.strerror(error))


def _stage(parent_fd, prefix):
    name = prefix + uuid.uuid4().hex
    os.mkdir(name, 0o700, dir_fd=parent_fd)
    return name, os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)


def selected_files(root):
    root = Path(root)
    for name in INCLUDED:
        source = root / name
        if not source.exists() and not source.is_symlink():
            continue
        if source.is_symlink():
            raise RecoveryError(f'Refusing symlink in backup: {source}')
        if source.is_file():
            yield source.relative_to(root)
            continue
        if not source.is_dir():
            raise RecoveryError('Unsupported nonregular backup root')
        def walk_error(error):
            raise error
        for directory, dirs, files in os.walk(source, followlinks=False, onerror=walk_error):
            base = Path(directory)
            for dirname in list(dirs):
                if dirname in SKIP_DIRS:
                    dirs.remove(dirname)
                    continue
                child = base / dirname
                if child.is_symlink():
                    raise RecoveryError(f'Refusing symlink in backup: {child}')
            for filename in files:
                child = base / filename
                if child.is_symlink():
                    raise RecoveryError(f'Refusing symlink in backup: {child}')
                if not child.is_file():
                    raise RecoveryError('Unsupported nonregular file in backup')
                yield child.relative_to(root)


def plan(root):
    files = sorted(selected_files(root))
    return {'files': [path.as_posix() for path in files],
            'bytes': sum((Path(root) / path).stat().st_size for path in files)}


def create(root, output, guard=None):
    root, output = Path(root), Path(output)
    guard = guard or MountGuard(root)
    if output.exists() or output.is_symlink():
        raise RecoveryError('Backup destination already exists')
    if output.resolve().is_relative_to(root.resolve()):
        raise RecoveryError('Backup destination must be outside the workspace')
    if getattr(guard, 'require_mount', False) and output.resolve().is_relative_to(guard.mount.resolve(strict=True)):
        raise RecoveryError('Backup destination must be on a separate volume')
    parent_fd = _open_directory(output.parent, create=True)
    root_fd = None
    stage_fd = None
    stage_name = None
    try:
        root_fd = _open_directory(root)
        if getattr(guard, 'require_mount', False) and os.fstat(parent_fd).st_dev == os.fstat(root_fd).st_dev:
            raise RecoveryError('Backup destination must be on a separate volume')
        stage_name, stage_fd = _stage(parent_fd, '.offline-kit-backup-')
        entries = []
        for relative in sorted(selected_files(root)):
            guard.check()
            _check_directory(root, root_fd)
            _check_directory(output.parent, parent_fd)
            entries.append(_copy_file(root_fd, relative, stage_fd))
            guard.check()
        data = json.dumps({'schema_version': 1, 'entries': entries}, indent=2) + '\n'
        with _new_file(stage_fd, 'manifest.json') as fd:
            with os.fdopen(os.dup(fd), 'w') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        guard.check()
        _check_directory(root, root_fd)
        _check_directory(output.parent, parent_fd)
        _check_directory(output.parent / stage_name, stage_fd)
        _publish(parent_fd, stage_name, output.name)
        stage_name = None
        return len(entries)
    finally:
        if stage_fd is not None:
            os.close(stage_fd)
        if stage_name is not None:
            shutil.rmtree(stage_name, dir_fd=parent_fd, ignore_errors=True)
        if root_fd is not None:
            os.close(root_fd)
        os.close(parent_fd)


def _manifest_entries(source_fd):
    with _open_file(source_fd, 'manifest.json') as fd:
        if os.fstat(fd).st_size > 16 * 1024 * 1024:
            raise RecoveryError('Backup manifest is too large')
        with os.fdopen(os.dup(fd), 'r') as stream:
            data = json.load(stream)
    if not isinstance(data, dict) or data.get('schema_version') != 1 or not isinstance(data.get('entries'), list):
        raise RecoveryError('Unsupported backup manifest')
    seen = set()
    for entry in data['entries']:
        if not isinstance(entry, dict):
            raise RecoveryError('Backup entry must be an object')
        relative = _safe_relative(entry.get('path'))
        if relative.as_posix() in seen or not (relative.parts[0] in ('config', 'projects') or relative.as_posix() in INCLUDED[2:]):
            raise RecoveryError('Unexpected or duplicate backup path')
        seen.add(relative.as_posix())
        digest = entry.get('sha256')
        if (type(entry.get('size')) is not int or entry['size'] < 0 or
                not isinstance(digest, str) or len(digest) != 64 or
                any(c not in '0123456789abcdef' for c in digest) or
                ('mode' in entry and (type(entry['mode']) is not int or not 0 <= entry['mode'] <= 0o777))):
            raise RecoveryError('Invalid backup size, SHA-256 or file mode')
        with _open_file(source_fd, relative) as fd:
            before = os.fstat(fd)
            with os.fdopen(os.dup(fd), 'rb') as stream:
                actual = hashlib.file_digest(stream, 'sha256').hexdigest()
            if (_fingerprint(before) != _fingerprint(os.fstat(fd)) or
                    before.st_size != entry['size'] or actual != digest):
                raise RecoveryError(f'Backup checksum mismatch: {relative}')
    return data['entries']


def verify(source):
    fd = _open_directory(source)
    try:
        entries = _manifest_entries(fd)
        _check_directory(source, fd)
        return entries
    finally:
        os.close(fd)


def restore(source, target, guard=None):
    target = Path(target)
    if target.is_symlink() or (target.exists() and (not target.is_dir() or any(target.iterdir()))):
        raise RecoveryError('Restore target must be absent or empty')
    original = target.stat() if target.exists() else None
    guard = guard or MountGuard(target.parent)
    guard.check()
    parent_fd = _open_directory(target.parent)
    source_fd = None
    stage_fd = None
    stage_name = None
    try:
        source_fd = _open_directory(source)
        entries = _manifest_entries(source_fd)
        stage_name, stage_fd = _stage(parent_fd, '.offline-kit-restore-')
        for entry in entries:
            guard.check()
            _check_directory(source, source_fd)
            _check_directory(target.parent, parent_fd)
            relative = _safe_relative(entry['path'])
            _copy_file(source_fd, relative, stage_fd, expected=entry)
        guard.check()
        _check_directory(source, source_fd)
        _check_directory(target.parent, parent_fd)
        _check_directory(target.parent / stage_name, stage_fd)
        if original is not None:
            current = os.stat(target.name, dir_fd=parent_fd, follow_symlinks=False)
            if (current.st_dev, current.st_ino) != (original.st_dev, original.st_ino):
                raise RecoveryError('Restore target changed during operation')
            os.rmdir(target.name, dir_fd=parent_fd)  # Fails if it acquired content.
        _publish(parent_fd, stage_name, target.name)
        stage_name = None
        return len(entries)
    finally:
        if stage_fd is not None:
            os.close(stage_fd)
        if stage_name is not None:
            shutil.rmtree(stage_name, dir_fd=parent_fd, ignore_errors=True)
        if source_fd is not None:
            os.close(source_fd)
        os.close(parent_fd)


def main():
    parser = argparse.ArgumentParser(description='Plan, create, verify, or restore an offline personal-data backup')
    parser.add_argument('command', choices=('plan', 'create', 'verify', 'restore'))
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--backup', type=Path)
    parser.add_argument('--target', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'plan':
            print(json.dumps(plan(args.root), indent=2))
        elif args.command == 'create':
            if not args.backup: raise RecoveryError('--backup is required')
            print('Backed up', create(args.root, args.backup), 'file(s) to', args.backup)
        elif args.command == 'verify':
            if not args.backup: raise RecoveryError('--backup is required')
            print('Verified', len(verify(args.backup)), 'file(s)')
        else:
            if not args.backup or not args.target: raise RecoveryError('--backup and --target are required')
            print('Restored', restore(args.backup, args.target), 'file(s) to', args.target)
        return 0
    except (OSError, ValueError, KeyError, TypeError, RecoveryError, StorageError, json.JSONDecodeError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Explicit, verified metadata or selected workspace-data backup."""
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
from path_bootstrap import PathError, read_paths, writer_paths
from scripts.storage import StorageError, WorkspaceGuard, directory_identity, path_identity

ROOT = Path(__file__).resolve().parent.parent
MAX_MANIFEST_BYTES = 16 * 1024 * 1024
BACKUP_ROLES = ('config', 'projects', 'library_state', 'product_identities', 'previous_identities')
# Schema 1 uses these stable names, independent of any future physical layout.
INCLUDED = ('config', 'projects', 'index/library-state.json',
            'metadata/product/identities.json', 'metadata/product/identities.previous.json')
SKIP_DIRS = {'.venv', 'venv', 'node_modules', '__pycache__', '.cache'}

# Schema 2 records this closed scope. It does not include executable app code,
# host state, browser state or arbitrary files placed at the workspace root.
WORKSPACE_INCLUDED = (
    'config', 'projects', 'knowledge', 'models', 'datasets', 'maps', 'media',
    'repositories', 'installers/staged', 'index', 'metadata', 'kit.json',
    'setup-state.json', 'runtime/ui', 'runtime/onboarding/progress.json',
    'runtime/google-client.json', 'runtime/games/saves',
    'runtime/content/registry.json', 'runtime/content/index.json',
    'runtime/content/objects', 'runtime/content/receipts', 'runtime/content/plans',
)
WORKSPACE_FILES = frozenset(('kit.json', 'setup-state.json',
    'runtime/onboarding/progress.json', 'runtime/google-client.json',
    'runtime/content/registry.json', 'runtime/content/index.json'))
WORKSPACE_EXCLUDED = ('runtime/ui/diagnostics', 'maps/staging')
WORKSPACE_CONTROLS = ('runtime/ui and index SQLite -wal/-shm/-journal sidecars',
                      'runtime/games/saves/<game>/session.lock')
PRIVATE_RESTORE_WARNING = (
    'Workspace restore can bring back older private history, settings and credentials, '
    'including data deleted since this backup. Restore only to an empty folder; '
    'keep the current copy. Review the backup and pass --acknowledge-private-data to continue.'
)


def _scope(scope):
    if scope not in ('metadata', 'workspace'):
        raise RecoveryError('Choose metadata or workspace backup scope')


def _workspace_allowed(relative):
    value = relative.as_posix()
    if any(value == prefix or value.startswith(prefix + '/') for prefix in WORKSPACE_EXCLUDED):
        return False
    if any(part in SKIP_DIRS for part in relative.parts):
        return False
    if not any(value == prefix if prefix in WORKSPACE_FILES else value.startswith(prefix + '/')
               for prefix in WORKSPACE_INCLUDED):
        return False
    # Only application-owned control files are omitted. User source names such
    # as project.lock and research.tmp remain data.
    if value.startswith('runtime/games/saves/') and relative.name == 'session.lock':
        return False
    if value.startswith(('runtime/ui/', 'index/')) and relative.name.endswith(('-wal', '-shm', '-journal')):
        return False
    return True


def _workspace_ready(root):
    """Refuse unreplayed state rather than publish an incomplete recovery copy."""
    # Validate every ancestor before pathname-based selection, including roots
    # that will be omitted; copying still pins descriptors independently.
    device = root.stat().st_dev
    for prefix in (*WORKSPACE_INCLUDED, 'runtime/content/staging',
                   'runtime/content/operations', 'runtime/content/transfers'):
        current = root
        for part in Path(prefix).parts:
            current = current / part
            if current.is_symlink():
                raise RecoveryError('Linked workspace backup path')
            if not current.exists():
                break
            if current.stat().st_dev != device:
                raise RecoveryError('Backup selection crosses a filesystem')
    root_fd = _open_directory(root)
    try:
        for prefix in ('maps/staging',):
            directory = root / prefix
            if directory.is_symlink():
                raise RecoveryError('Unsafe pending workspace operation')
            if directory.exists() and any(directory.iterdir()):
                raise RecoveryError('Finish or recover pending workspace operations before backup')
        operations = root / 'runtime/content/operations'
        if operations.is_symlink():
            raise RecoveryError('Unsafe pending content operation')
        completed = set()
        if operations.exists():
            for path in operations.iterdir():
                with _open_file(root_fd, path.relative_to(root)) as fd:
                    if os.fstat(fd).st_size > 4 * 1024 * 1024:
                        raise RecoveryError('Content operation record is too large')
                    with os.fdopen(os.dup(fd), 'r') as stream:
                        record = json.load(stream)
                if not isinstance(record, dict) or record.get('state') != 'completed':
                    raise RecoveryError('Finish or recover pending content operations before backup')
                completed.add(path.name)
        staging = root / 'runtime/content/staging'
        if staging.exists():
            for child in staging.iterdir():
                # Completed installs retain disposable download copies. Their
                # verified objects, receipts and frozen plans are backed up.
                if child.is_symlink() or child.name + '.json' not in completed:
                    raise RecoveryError('Finish or recover pending content staging before backup')
        transfers = root / 'runtime/content/transfers'
        if transfers.is_symlink():
            raise RecoveryError('Unsafe pending content transfer')
        if transfers.exists() and any(path.name not in completed for path in transfers.iterdir()):
            raise RecoveryError('Finish or recover pending content transfers before backup')
    finally:
        os.close(root_fd)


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
    # Never create a missing external volume as a directory on the host.
    volume = None
    if create and len(canonical.parts) > 1 and canonical.parts[1].casefold() == 'volumes':
        if len(canonical.parts) < 3 or canonical.parts[1] != 'Volumes':
            raise RecoveryError('Backup volume is unavailable')
        mount = Path('/Volumes') / canonical.parts[2]
        if mount.is_symlink() or not mount.is_mount():
            raise RecoveryError('Backup volume is unavailable')
        volume = path_identity(mount)
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for depth, part in enumerate(canonical.parts[1:], 1):
            if create and (volume is None or depth > 2):
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            if volume is not None and depth == 2 and directory_identity(fd) != volume:
                raise RecoveryError('Backup volume changed')
        return fd
    except BaseException:
        os.close(fd)
        raise


@contextmanager
def _open_file(root_fd, relative):
    parts = _safe_relative(str(relative)).parts
    fd = os.dup(root_fd)
    file_fd = None
    device = os.fstat(root_fd).st_dev
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            if os.fstat(fd).st_dev != device:
                raise RecoveryError('Backup input crosses a filesystem')
        file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        info = os.fstat(file_fd)
        if info.st_dev != device or not stat.S_ISREG(info.st_mode):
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
    current = _open_directory(path)
    try:
        if directory_identity(current) != directory_identity(fd):
            raise RecoveryError('Backup or restore directory changed during operation')
    finally:
        os.close(current)


@contextmanager
def _new_file(root_fd, relative):
    parts = _safe_relative(str(relative)).parts
    device = os.fstat(root_fd).st_dev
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
            if os.fstat(parent).st_dev != device:
                raise RecoveryError('Staged destination crosses a filesystem')
        fd = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=parent)
        yield fd
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)


def _copy_file(root_fd, relative, stage_fd, expected=None, *, paths, fingerprint=None):
    with _open_file(root_fd, relative) as source, _new_file(stage_fd, relative) as destination:
        before = os.fstat(source)
        if fingerprint is not None and _fingerprint(before) != fingerprint:
            raise RecoveryError('Backup source changed after selection')
        digest = hashlib.sha256()
        size = 0
        while block := os.read(source, 1024 * 1024):
            paths.check()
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
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
    if os.fstat(fd).st_dev != os.fstat(parent_fd).st_dev:
        os.close(fd)
        raise RecoveryError('Staging directory crosses a filesystem')
    return name, fd


def _discard_stage(parent, parent_fd, name, stage_fd, paths=None):
    # Never delete another operation's directory if a name was reused.
    try:
        if paths is not None:
            paths.check()
        _check_directory(parent, parent_fd)
        _check_directory(parent / name, stage_fd)
    except (OSError, PathError, RecoveryError, StorageError):
        return
    shutil.rmtree(name, dir_fd=parent_fd, ignore_errors=True)


def selected_files(root, *, paths=None, scope="metadata"):
    paths = paths or read_paths(Path(os.path.abspath(root)))
    root = paths.resolve('workspace')
    _scope(scope)
    device = root.stat().st_dev
    if scope == 'workspace':
        _workspace_ready(root)
    sources = ([root / prefix for prefix in WORKSPACE_INCLUDED] if scope == 'workspace'
               else [paths.resolve(role) for role in BACKUP_ROLES])
    for source in sources:
        if not source.exists() and not source.is_symlink():
            continue
        if source.is_symlink():
            raise RecoveryError(f'Refusing symlink in backup: {source}')
        if source.is_file():
            if scope == 'workspace' and source.relative_to(root).as_posix() not in WORKSPACE_FILES:
                raise RecoveryError('Workspace backup directory was replaced by a file')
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
                if scope == 'workspace' and child.relative_to(root).as_posix() in WORKSPACE_EXCLUDED:
                    dirs.remove(dirname)
                    continue
                if child.is_symlink():
                    raise RecoveryError(f'Refusing symlink in backup: {child}')
                if child.stat().st_dev != device:
                    raise RecoveryError('Backup selection crosses a filesystem')
            for filename in files:
                child = base / filename
                if child.is_symlink():
                    raise RecoveryError(f'Refusing symlink in backup: {child}')
                if child.stat().st_dev != device:
                    raise RecoveryError('Backup selection crosses a filesystem')
                if not child.is_file():
                    raise RecoveryError('Unsupported nonregular file in backup')
                relative = child.relative_to(root)
                if scope == 'workspace':
                    if (relative.as_posix().startswith(('runtime/ui/', 'index/')) and
                            child.name.endswith(('-wal', '-shm', '-journal')) and child.stat().st_size):
                        raise RecoveryError('Close the app and checkpoint SQLite before workspace backup')
                    if not _workspace_allowed(relative):
                        continue
                yield relative


def plan(root, *, scope='metadata'):
    paths = read_paths(Path(os.path.abspath(root)))
    root = paths.resolve('workspace')
    files = sorted(selected_files(root, paths=paths, scope=scope))
    size = sum((root / path).stat().st_size for path in files)
    paths.check()
    result = {'files': [path.as_posix() for path in files], 'bytes': size}
    if scope == 'workspace':
        result.update(scope=scope, includes=list(WORKSPACE_INCLUDED),
                      excludes=list(WORKSPACE_EXCLUDED), excluded_controls=list(WORKSPACE_CONTROLS), private_data=True,
                      warning=PRIVATE_RESTORE_WARNING)
    return result


def _manifest(entries, scope):
    value = {'schema_version': 1, 'entries': entries}
    if scope == 'workspace':
        value.update(schema_version=2, scope=scope,
                     included=list(WORKSPACE_INCLUDED), excluded=list(WORKSPACE_EXCLUDED),
                     skipped_directories=sorted(SKIP_DIRS), excluded_controls=list(WORKSPACE_CONTROLS), private_data=True)
    return value


def _manifest_bytes(entries, scope):
    # Bound the serialized bytes, including escaped Unicode paths and the final
    # newline. The same encoding is used in preflight and in the published file.
    data = bytearray()
    for chunk in json.JSONEncoder(indent=2, ensure_ascii=True).iterencode(_manifest(entries, scope)):
        encoded = chunk.encode('utf-8')
        if len(data) + len(encoded) + 1 > MAX_MANIFEST_BYTES:
            raise RecoveryError('Backup manifest is too large')
        data.extend(encoded)
    data.extend(b'\n')
    return bytes(data)


def create(root, output, guard=None, *, scope="metadata"):
    _scope(scope)
    root, output = Path(os.path.abspath(root)), Path(output)
    guard = guard or MountGuard(root)
    paths = writer_paths(root, guard)
    root = paths.resolve('workspace')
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
        paths.check()
        _check_directory(root, root_fd)
        _check_directory(output.parent, parent_fd)
        selected = {path: _fingerprint((root / path).lstat())
                    for path in selected_files(root, paths=paths, scope=scope)}
        # SHA-256 hex strings have fixed width. Selected size/mode fingerprints
        # therefore predict the exact manifest size without copying file contents.
        _manifest_bytes([{'path': str(path), 'size': fingerprint[2], 'sha256': '0' * 64,
                          'mode': stat.S_IMODE(fingerprint[5]) & 0o777}
                         for path, fingerprint in sorted(selected.items())], scope)
        stage_name, stage_fd = _stage(parent_fd, '.offline-kit-backup-')
        entries = []
        for relative in sorted(selected):
            paths.check()
            _check_directory(root, root_fd)
            _check_directory(output.parent, parent_fd)
            _check_directory(output.parent / stage_name, stage_fd)
            entries.append(_copy_file(root_fd, relative, stage_fd, paths=paths, fingerprint=selected[relative]))
            paths.check()
        paths.check()
        _check_directory(output.parent, parent_fd)
        _check_directory(output.parent / stage_name, stage_fd)
        data = _manifest_bytes(entries, scope)
        with _new_file(stage_fd, 'manifest.json') as fd:
            with os.fdopen(os.dup(fd), 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        if (set(selected_files(root, paths=paths, scope=scope)) != set(selected) or
                any(_fingerprint((root / path).lstat()) != fingerprint for path, fingerprint in selected.items())):
            raise RecoveryError('Backup source changed before publication')
        paths.check()
        _check_directory(root, root_fd)
        _check_directory(output.parent, parent_fd)
        _check_directory(output.parent / stage_name, stage_fd)
        _publish(parent_fd, stage_name, output.name)
        stage_name = None
        return len(entries)
    finally:
        if stage_fd is not None:
            if stage_name is not None:
                _discard_stage(output.parent, parent_fd, stage_name, stage_fd)
            os.close(stage_fd)
        if root_fd is not None:
            os.close(root_fd)
        os.close(parent_fd)


def _manifest_entries(source_fd, *, with_manifest=False):
    with _open_file(source_fd, 'manifest.json') as fd:
        if os.fstat(fd).st_size > MAX_MANIFEST_BYTES:
            raise RecoveryError('Backup manifest is too large')
        with os.fdopen(os.dup(fd), 'rb') as stream:
            raw = stream.read(MAX_MANIFEST_BYTES + 1)
        if len(raw) > MAX_MANIFEST_BYTES:
            raise RecoveryError('Backup manifest is too large')
        data = json.loads(raw)
    if (not isinstance(data, dict) or type(data.get('schema_version')) is not int
            or data['schema_version'] not in (1, 2) or not isinstance(data.get('entries'), list)):
        raise RecoveryError('Unsupported backup manifest')
    workspace = data['schema_version'] == 2
    if workspace and (data.get('scope') != 'workspace' or data.get('included') != list(WORKSPACE_INCLUDED)
            or data.get('excluded') != list(WORKSPACE_EXCLUDED)
            or data.get('skipped_directories') != sorted(SKIP_DIRS)
            or data.get('excluded_controls') != list(WORKSPACE_CONTROLS) or data.get('private_data') is not True):
        raise RecoveryError('Unsupported workspace backup scope')
    seen = set()
    for entry in data['entries']:
        if not isinstance(entry, dict):
            raise RecoveryError('Backup entry must be an object')
        relative = _safe_relative(entry.get('path'))
        allowed = (_workspace_allowed(relative) if workspace else
                   relative.parts[0] in ('config', 'projects') or relative.as_posix() in INCLUDED[2:])
        if relative.as_posix() in seen or not allowed:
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
    return data if with_manifest else data['entries']


def verify(source):
    fd = _open_directory(source)
    try:
        entries = _manifest_entries(fd)
        _check_directory(source, fd)
        return entries
    finally:
        os.close(fd)


def restore(source, target, guard=None, *, acknowledge_private_data=False):
    target = Path(os.path.abspath(target))
    if target.is_symlink() or (target.exists() and (not target.is_dir() or any(target.iterdir()))):
        raise RecoveryError('Restore target must be absent or empty')
    original = target.stat() if target.exists() else None
    guard = guard or MountGuard(target.parent)
    # A legacy local rehearsal may supply a guard for the source fixture.
    # Always bind the writer to the actual destination parent as well.
    if getattr(guard, 'require_mount', None) is False and getattr(guard, 'root', target.parent) != target.parent:
        guard.check()
        guard = MountGuard(target.parent, require_mount=False)
    paths = writer_paths(target.parent, guard)
    parent_fd = _open_directory(paths.resolve('workspace'))
    source_fd = None
    stage_fd = None
    stage_name = None
    try:
        source_fd = _open_directory(source)
        manifest = _manifest_entries(source_fd, with_manifest=True)
        if manifest['schema_version'] == 2 and acknowledge_private_data is not True:
            raise RecoveryError(PRIVATE_RESTORE_WARNING)
        entries = manifest['entries']
        paths.check()
        _check_directory(target.parent, parent_fd)
        stage_name, stage_fd = _stage(parent_fd, '.offline-kit-restore-')
        for entry in entries:
            paths.check()
            _check_directory(target.parent / stage_name, stage_fd)
            _check_directory(source, source_fd)
            _check_directory(target.parent, parent_fd)
            relative = _safe_relative(entry['path'])
            _copy_file(source_fd, relative, stage_fd, expected=entry, paths=paths)
        if manifest['schema_version'] == 2 and any(entry['path'] == 'kit.json' for entry in entries):
            # Existing-kit selection expects this coordination file. Recreate an
            # empty lock; never restore a previous process's control state.
            with _new_file(stage_fd, '.setup.lock') as fd:
                os.fsync(fd)
        paths.check()
        _check_directory(source, source_fd)
        _check_directory(target.parent, parent_fd)
        _check_directory(target.parent / stage_name, stage_fd)
        if original is not None:
            current = os.stat(target.name, dir_fd=parent_fd, follow_symlinks=False)
            if (current.st_dev, current.st_ino) != (original.st_dev, original.st_ino):
                raise RecoveryError('Restore target changed during operation')
            os.rmdir(target.name, dir_fd=parent_fd)  # Fails if it acquired content.
            paths.check()
            _check_directory(target.parent / stage_name, stage_fd)
        _publish(parent_fd, stage_name, target.name)
        stage_name = None
        return len(entries)
    finally:
        if stage_fd is not None:
            if stage_name is not None:
                _discard_stage(target.parent, parent_fd, stage_name, stage_fd, paths)
            os.close(stage_fd)
        if source_fd is not None:
            os.close(source_fd)
        os.close(parent_fd)


def main():
    parser = argparse.ArgumentParser(description='Plan, create, verify, or restore an offline personal-data backup')
    parser.add_argument('command', choices=('plan', 'create', 'verify', 'restore'))
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--backup', type=Path)
    parser.add_argument('--target', type=Path)
    parser.add_argument('--scope', choices=('metadata', 'workspace'), default='metadata',
                        help='Workspace explicitly includes private history and credentials; stop the app first')
    parser.add_argument('--acknowledge-private-data', action='store_true',
                        help='Allow schema 2 restore to bring back older private data')
    args = parser.parse_args()
    try:
        if args.command == 'plan':
            print(json.dumps(plan(args.root, scope=args.scope), indent=2))
        elif args.command == 'create':
            if not args.backup: raise RecoveryError('--backup is required')
            if args.scope == 'workspace':
                print('Workspace backup includes private history and credentials. Stop the app first; protect the destination.')
            print('Backed up', create(args.root, args.backup, scope=args.scope), 'file(s) to', args.backup)
        elif args.command == 'verify':
            if not args.backup: raise RecoveryError('--backup is required')
            print('Verified', len(verify(args.backup)), 'file(s)')
        else:
            if not args.backup or not args.target: raise RecoveryError('--backup and --target are required')
            print('Restored', restore(args.backup, args.target, acknowledge_private_data=args.acknowledge_private_data), 'file(s) to', args.target)
        return 0
    except (OSError, ValueError, KeyError, TypeError, RecoveryError, StorageError, json.JSONDecodeError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

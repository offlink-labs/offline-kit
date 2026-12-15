"""Workspace-only DIR-HEALTH checks. Never inspect the containing drive or open a database."""
import os
from pathlib import Path
import stat

from scripts.storage import PinnedDirectory, StorageError, path_identity
from .path_roles import roles
from .paths import DESCRIPTOR, PENDING, _key
from .runtime_context import canonical_directory


WORKSPACE_HEALTH_VERSION = 1
_MAX_NAMES = 4096
_MAX_BYTES = 2**53 - 1
_INDEX, _DB = Path(roles('legacy')['catalog'].relative).parts
_FILES = (_DB, _DB + '-journal', _DB + '-wal', _DB + '-shm')
_GUIDANCE = {
    'workspace_changed': ('error', 'reopen_workspace'),
    'disconnected': ('error', 'retry'),
    'unsupported': ('info', 'retry'),
    'access_denied': ('error', 'recovery_guidance'),
    'interrupted_activation': ('error', 'recovery_guidance'),
    'catalog_missing': ('warning', 'catalog_guidance'),
    'catalog_unsafe': ('error', 'recovery_guidance'),
    'capacity_unknown': ('warning', 'retry'),
}


def _issue(code):
    severity, action = _GUIDANCE[code]
    return dict(code=code, severity=severity, action=action)


def blocked_result(code, connection='connected'):
    return dict(connection=connection, catalog='unavailable', coverage='unavailable',
                read_only=True, capacity=None, issues=[_issue(code)])


class _InspectionLimit(Exception):
    """The directory exceeds the supported metadata budget."""


def _names(fd, targets):
    """Look for reserved aliases without statting, retaining or descending into unrelated entries."""
    found = set()
    with os.scandir(fd) as entries:
        for count, entry in enumerate(entries, 1):
            if count > _MAX_NAMES:
                raise _InspectionLimit
            if _key(entry.name) in targets:
                found.add(entry.name)
    return found


def _catalog(fd, device, names):
    if not names:
        return 'missing', ()
    if names != {_INDEX}:
        return 'unsafe', ()
    info = os.stat(_INDEX, dir_fd=fd, follow_symlinks=False)
    if not stat.S_ISDIR(info.st_mode) or info.st_dev != device:
        return 'unsafe', ()
    index = os.open(_INDEX, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=fd)
    try:
        if not os.path.samestat(info, os.fstat(index)):
            return 'unsafe', ()
        entries = _names(index, _FILES)
        if not entries.issubset(_FILES):
            return 'unsafe', ()
        stamps = [info.st_ino]
        for name in sorted(entries):
            entry = os.stat(name, dir_fd=index, follow_symlinks=False)
            if not stat.S_ISREG(entry.st_mode) or entry.st_dev != device or entry.st_nlink != 1:
                return 'unsafe', ()
            stamps.append((name, entry.st_ino))
        if not os.path.samestat(info, os.stat(_INDEX, dir_fd=fd, follow_symlinks=False)):
            return 'unsafe', ()
        return ('available' if _DB in entries else 'missing'), stamps
    finally:
        os.close(index)


def _capacity(volume):
    if volume is None or type(volume.f_frsize) is not int:
        return None
    block = volume.f_frsize or volume.f_bsize
    if not all(type(n) is int for n in (block, volume.f_blocks, volume.f_bavail)) or block <= 0:
        return None
    total, free = block * volume.f_blocks, block * volume.f_bavail
    if 0 <= free <= total <= _MAX_BYTES and total:
        return dict(total_bytes=total, free_bytes=free)
    return None


def _observe(fd, device, scope):
    reserved = (PENDING, DESCRIPTOR, _INDEX)
    names = _names(fd, reserved)
    if any(_key(name) != _INDEX for name in names):
        return blocked_result('interrupted_activation')
    before = _catalog(fd, device, names) if scope == 'verify' else None
    try:
        volume = os.fstatvfs(fd)
    except OSError:
        volume = None
    # Use the same pinned observation for space and mount flags. A failed
    # observation cannot establish that the selected volume is writable.
    read_only = volume is None or bool(volume.f_flag & os.ST_RDONLY)
    capacity = _capacity(volume)
    names = _names(fd, reserved)
    if any(_key(name) != _INDEX for name in names):
        return blocked_result('interrupted_activation')
    current = _catalog(fd, device, names)
    # A cutover may have begun during the final index/sidecar checks.
    final = _names(fd, reserved)
    if any(_key(name) != _INDEX for name in final):
        return blocked_result('interrupted_activation')
    if final != names:
        return catalog_result('unsafe', capacity)
    catalog = 'unsafe' if before is not None and before != current else current[0]
    return catalog_result(catalog, capacity, read_only=read_only)


def catalog_result(catalog, capacity, *, read_only=False):
    """Project known catalog and capacity states onto the shared issue vocabulary."""
    issues = [] if catalog == 'available' else [_issue('catalog_' + catalog)]
    if capacity is None:
        issues.append(_issue('capacity_unknown'))
    return dict(connection='connected', catalog=catalog, capacity=capacity,
                coverage='partial' if issues else 'complete',
                read_only=read_only or catalog != 'available', issues=issues)


def inspect_workspace(root: Path, identity: tuple | None, scope: str) -> dict:
    """Observe one caller-bound v1 selection. Verification rechecks catalog and sidecar identities."""
    if scope not in ('status', 'verify'):
        raise ValueError('Unsupported workspace check')
    if identity is None:
        return blocked_result('disconnected', 'disconnected')
    try:
        selected = canonical_directory(root)
        with PinnedDirectory(selected, '.', expected_identity=identity) as pinned:
            try:
                result = _observe(pinned.fds[0], pinned.device, scope)
            except _InspectionLimit:
                result = blocked_result('unsupported')
            except OSError:
                result = blocked_result('access_denied')
            pinned.check()
            if path_identity(canonical_directory(root)) != identity:
                return blocked_result('workspace_changed', 'changed')
            return result
    except (StorageError, ValueError, NotADirectoryError):
        return blocked_result('workspace_changed', 'changed')
    except PermissionError:
        return blocked_result('access_denied')
    except OSError:
        return blocked_result('disconnected', 'disconnected')

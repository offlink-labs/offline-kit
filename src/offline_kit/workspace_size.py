"""Bounded, descriptor-relative workspace estimates. Only stat regular files."""
from contextlib import contextmanager
import os
from pathlib import Path
import stat
import time

from scripts.storage import PinnedDirectory, StorageError
from .path_roles import roles
from .paths import _key

# Stable category precedence also decides ownership of cross-category hard links.
GROUPS = (
    ('maps', ('maps',)),
    ('models', ('models',)),
    ('personal', ('projects',)),
    ('downloaded', ('objects', 'datasets')),
    ('system', ('cache', 'logs', 'index')),
)
EXCLUDED = frozenset(('backups', 'backup', 'worktrees', 'releases', 'testing', 'tests',
                      'transfer-backups', 'trials', 'sealed', 'archives', 'development'))
MAX_ENTRIES = 100_000
MAX_DEPTH = 32
MAX_SECONDS = 30
MAX_BYTES = 2**53 - 1


class Limit(Exception):
    pass


def _check_child(parent, name, expected):
    try:
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
    except OSError as exc:
        raise StorageError('Directory no longer available') from exc
    if not os.path.samestat(expected, current):
        raise StorageError('Directory changed')


@contextmanager
def directory(parent, name, device):
    info = os.stat(name, dir_fd=parent, follow_symlinks=False)
    if not stat.S_ISDIR(info.st_mode) or info.st_dev != device:
        raise NotADirectoryError
    fd = os.open(name, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        if not os.path.samestat(info, os.fstat(fd)):
            raise StorageError('Directory changed')
        yield fd
        _check_child(parent, name, info)
    finally:
        os.close(fd)


def measure(root, identity, mode):
    """Yield bounded progress batches, then a final (categories, partial) pair.

    The caller closes this generator on disconnect. No worker survives its close.
    """
    started = time.monotonic()
    seen = set()
    categories = {}
    count = logical = allocated = 0
    skipped = 0
    table = roles(mode)

    def check_branch(ancestors):
        # A progress yield may suspend the walk while a subtree is moved.
        # Check every open parent binding before resuming its iterator.
        try:
            target.check()
        except OSError as exc:
            raise StorageError('Measurement root changed') from exc
        for parent, name, expected in ancestors:
            _check_child(parent, name, expected)

    def walk(fd, ancestors, row):
        nonlocal count, logical, allocated, skipped
        if len(ancestors) > MAX_DEPTH:
            skipped += 1
            return
        with os.scandir(fd) as entries:
            for entry in entries:
                if count >= MAX_ENTRIES or time.monotonic() - started >= MAX_SECONDS:
                    raise Limit
                count += 1
                if count % 128 == 0:
                    check_branch(ancestors)
                    yield count
                    check_branch(ancestors)
                    if time.monotonic() - started >= MAX_SECONDS:
                        raise Limit
                name = entry.name
                key_name = _key(name)
                if (name.startswith('.') or key_name in EXCLUDED or
                        key_name.endswith(('.bak', '.backup')) or
                        key_name.startswith(('backup-', 'catalog.sqlite.bak', 'sealed-trial-', 'm1-trial-'))):
                    skipped += 1
                    continue
                try:
                    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    if info.st_dev != pinned.device:
                        skipped += 1
                    elif stat.S_ISDIR(info.st_mode):
                        with directory(fd, name, pinned.device) as child:
                            yield from walk(child, ancestors + ((fd, name, info),), row)
                    elif stat.S_ISREG(info.st_mode):
                        key = (info.st_dev, info.st_ino)
                        if key in seen:
                            continue
                        seen.add(key)
                        size = info.st_size
                        blocks = getattr(info, 'st_blocks', None)
                        if size < 0 or logical + size > MAX_BYTES:
                            raise Limit
                        logical += size
                        row['logical_bytes'] += size
                        if blocks is None or blocks < 0:
                            row['allocated_bytes'] = None
                        elif row['allocated_bytes'] is not None:
                            if allocated + blocks * 512 > MAX_BYTES:
                                raise Limit
                            allocated += blocks * 512
                            row['allocated_bytes'] += blocks * 512
                    else:
                        skipped += 1
                except OSError:
                    skipped += 1

    if identity is None:
        raise StorageError('No selected workspace')
    with PinnedDirectory(root, '.', expected_identity=identity) as pinned:
        for category, names in GROUPS:
            row = dict(allocated_bytes=0, logical_bytes=0)
            prior_skips = skipped
            for name in names:
                role = table[name]
                if role.authority != 'workspace' or not role.directory:
                    raise StorageError('Invalid measurement role')
                opened = False
                try:
                    with PinnedDirectory(root, Path(role.relative), expected_identity=identity) as target:
                        opened = True
                        yield from walk(target.fds[-1], (), row)
                        target.check()
                except FileNotFoundError:
                    # A missing optional root is empty. A disappearing open
                    # directory invalidates the estimate for this selection.
                    if opened:
                        raise StorageError('Measurement root changed') from None
                except OSError:
                    skipped += 1
                    continue
            # Do not describe an unreadable category as empty. Retain known
            # subtotals when a different entry in the same category was skipped.
            categories[category] = None if skipped > prior_skips and not row['logical_bytes'] else row
            pinned.check()
        if time.monotonic() - started >= MAX_SECONDS:
            raise Limit
        yield categories, bool(skipped)

"""Bounded, memory-only reads of an already pinned SQLite catalog.

Darwin's SQLite guarded open can hang when reopening /dev/fd/N. Deserialize a
pinned descriptor snapshot instead: never reopen the SSD pathname and never
copy library contents to host disk. First-use probes currently support catalogs
up to 64 MiB; larger catalogs fail read-only without changing setup or progress.
Callers must use a checkpointed, non-WAL catalog, as with immutable reads.
"""
from contextlib import contextmanager
import os
import sqlite3
import stat
import threading

from scripts.storage import StorageError

LIMIT_MESSAGE = 'The first-use guide supports catalogs up to 64 MiB. This catalog is larger; your library and saved progress were preserved.'


class SnapshotLimitError(StorageError):
    def __init__(self):
        super().__init__(LIMIT_MESSAGE)


MAX_SNAPSHOT_BYTES = 64 * 1024 * 1024
_lock = threading.RLock()
_cached_stamp = None
_cached_bytes = None


def _stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@contextmanager
def readonly_snapshot(fd):
    # One bounded byte snapshot per process. Serialize queries and refresh so
    # only one deserialized SQLite copy exists in addition to the cached bytes.
    global _cached_stamp, _cached_bytes
    with _lock:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise StorageError('Catalog snapshot requires a regular file')
        if before.st_size > MAX_SNAPSHOT_BYTES:
            raise SnapshotLimitError()
        stamp = _stamp(before)
        if _cached_stamp != stamp or _cached_bytes is None:
            _cached_stamp = None
            _cached_bytes = None
            payload = os.pread(fd, before.st_size, 0)
            if len(payload) != before.st_size or _stamp(os.fstat(fd)) != stamp:
                raise StorageError('Catalog changed while being checked; retry')
            _cached_bytes = payload
            _cached_stamp = stamp
        connection = sqlite3.connect(':memory:')
        try:
            connection.deserialize(_cached_bytes)
            connection.execute('PRAGMA query_only=ON')
            connection.execute('PRAGMA temp_store=MEMORY')
            yield connection
        finally:
            connection.close()

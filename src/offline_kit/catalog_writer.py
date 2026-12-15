"""SQLite catalog writer shared by indexing and repository jobs."""
from contextlib import ExitStack
import os
import re
import sqlite3
import stat

from scripts.storage import StorageError
from .paths import PathError


def _check_sidecars(directory, name, *, exclusive=False):
    for suffix in ('-journal', '-wal', '-shm'):
        try:
            info = directory.stat(name + suffix)
        except FileNotFoundError:
            continue
        if exclusive or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_dev != directory.device:
            raise StorageError('Unsafe catalog sidecar')


class _Catalog(sqlite3.Connection):
    """Keep the original directory pinned through SQLite commit and close."""

    invalid = False

    def check(self):
        if not self.directory.fds:
            raise sqlite3.ProgrammingError('Cannot operate on a closed database.')
        if self.invalid:
            raise StorageError('Catalog session ended')
        try:
            self.directory.check()
            current = self.directory.stat(self.filename)
            if not os.path.samestat(self.original, current) or current.st_nlink != 1:
                raise StorageError('Catalog file changed')
            _check_sidecars(self.directory, self.filename)
        except (PathError, OSError, StorageError) as exc:
            self.invalid = True
            raise StorageError('Catalog workspace changed') from exc

    def execute(self, sql, parameters=(), /):
        self.check()
        return super().execute(sql, parameters)

    def executemany(self, sql, parameters, /):
        self.check()
        return super().executemany(sql, parameters)

    def executescript(self, sql_script, /):
        self.check()
        return super().executescript(sql_script)

    def commit(self):
        self.check()
        super().commit()

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            try:
                self.check()
            except BaseException:
                self.rollback()
                raise
        return super().__exit__(exc_type, exc, tb)

    def close(self):
        if self.pins is None:
            return
        pins, self.pins = self.pins, None
        try:
            with pins:
                try:
                    if self.restore_journal and not self.invalid:
                        self.rollback()
                        self.execute('PRAGMA journal_mode=DELETE')
                finally:
                    super().close()
        except (PathError, OSError) as exc:
            raise StorageError('Catalog workspace changed') from exc


def open_catalog(paths, name='catalog.sqlite', *, backup_of=None):
    """Open the selected catalog, or reserve a new sibling migration backup."""
    exclusive = backup_of is not None
    allowed = r'catalog[.]before-receipts-[0-9]+[.]sqlite' if exclusive else r'catalog[.]sqlite'
    if not re.fullmatch(allowed, name):
        raise StorageError('Invalid catalog filename')
    # Create through the descriptor first. SQLite must never create a database
    # in a replacement directory between validation and its path-based open.
    with ExitStack() as pins:
        directory = pins.enter_context(paths.pin('index', create=True))
        db = paths.resolve('index', name) if exclusive else paths.resolve('catalog')
        for suffix in ('-journal', '-wal', '-shm'):
            paths.resolve('index', name + suffix)
        _check_sidecars(directory, name, exclusive=exclusive)
        if exclusive:
            backup_of.check()
            if not os.path.samestat(os.fstat(directory.fds[-1]), os.fstat(backup_of.directory.fds[-1])):
                raise StorageError('Backup directory changed')
        directory.check()
        if exclusive or not directory.exists(name):
            fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                         0o600, dir_fd=directory.fds[-1])
            os.close(fd)
        original = directory.stat(name)
        if not stat.S_ISREG(original.st_mode) or original.st_nlink != 1 or original.st_dev != directory.device:
            raise StorageError('Catalog path is unsafe')
        directory.check()
        _check_sidecars(directory, name, exclusive=exclusive)
        con = sqlite3.connect(db.as_uri() + '?mode=rw', uri=True, factory=_Catalog)
        con.restore_journal = False
        con.pins = pins.pop_all()
        con.directory, con.original, con.filename = directory, original, name
        try:
            con.check()
            con.execute('PRAGMA busy_timeout=5000')
            # Truncating the open journal on rollback avoids deleting a same-name
            # journal in a replacement directory. Do not change a WAL database.
            if con.execute('PRAGMA journal_mode').fetchone()[0] == 'delete':
                con.restore_journal = con.execute('PRAGMA journal_mode=TRUNCATE').fetchone()[0] == 'truncate'
            return con
        except BaseException:
            con.close()
            raise

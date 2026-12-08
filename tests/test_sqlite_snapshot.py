"""Pinned read snapshots avoid Darwin SQLite /dev/fd guarded-open stalls."""
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit import sqlite_snapshot as snapshots
from scripts.storage import StorageError


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        # Other integration tests may have populated the process-wide read cache.
        with snapshots._lock:
            snapshots._cached_bytes = None
            snapshots._cached_stamp = None
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'catalog.sqlite'
        with sqlite3.connect(self.path) as con:
            con.execute('CREATE TABLE example(value)')
            con.execute('INSERT INTO example VALUES(1)')
        self.fd = os.open(self.path, os.O_RDONLY)
        self.addCleanup(os.close, self.fd)

    def tearDown(self):
        with snapshots._lock:
            snapshots._cached_bytes = None
            snapshots._cached_stamp = None

    def test_private_readonly_snapshot_cached_and_invalidated(self):
        connect = sqlite3.connect
        seen = []
        def checked(database, **kwargs):
            self.assertEqual(database, ':memory:')
            seen.append(database)
            return connect(database, **kwargs)
        with patch.object(snapshots.sqlite3, 'connect', side_effect=checked):
            with snapshots.readonly_snapshot(self.fd) as con:
                self.assertEqual(con.execute('SELECT * FROM example').fetchall(), [(1,)])
                with self.assertRaises(sqlite3.OperationalError):
                    con.execute('DELETE FROM example')
            with patch.object(snapshots.os, 'pread', side_effect=AssertionError('Unchanged status must not recopy')):
                with snapshots.readonly_snapshot(self.fd) as con:
                    self.assertEqual(con.execute('SELECT * FROM example').fetchone(), (1,))
        with connect(self.path) as con:
            con.execute('INSERT INTO example VALUES(2)')
        with snapshots.readonly_snapshot(self.fd) as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM example').fetchone(), (2,))
        self.assertEqual(seen[0], seen[1])
        self.assertEqual(seen[0], ':memory:')

    def test_pinned_file_survives_path_replacement(self):
        self.path.rename(self.path.with_suffix('.original'))
        self.path.write_text('replacement must never be opened')
        with snapshots.readonly_snapshot(self.fd) as con:
            self.assertEqual(con.execute('SELECT * FROM example').fetchone(), (1,))
        self.assertEqual(self.path.read_text(), 'replacement must never be opened')

    def test_source_change_during_copy_refused(self):
        pread = os.pread
        def changed(fd, count, offset):
            data = pread(fd, count, offset)
            info = self.path.stat()
            os.utime(self.path, ns=(info.st_atime_ns, info.st_mtime_ns + 1000000000))
            return data
        with patch.object(snapshots.os, 'pread', side_effect=changed):
            with self.assertRaises(StorageError):
                with snapshots.readonly_snapshot(self.fd):
                    self.fail('Changed source must not be used')
        self.assertTrue(snapshots._cached_bytes is None, 'Unexpected retained snapshot')

    def test_oversize_catalog_refused_before_read_without_mutation(self):
        before = self.path.read_bytes()
        with patch.object(snapshots, 'MAX_SNAPSHOT_BYTES', 1):
            with patch.object(snapshots.os, 'pread', side_effect=AssertionError('Oversize must not be read')):
                with self.assertRaisesRegex(StorageError, '64 MiB'):
                    with snapshots.readonly_snapshot(self.fd):
                        self.fail('Oversize catalog must not be read')
        self.assertEqual(self.path.read_bytes(), before)
        self.assertTrue(snapshots._cached_bytes is None, 'Unexpected retained snapshot')

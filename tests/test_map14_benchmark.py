import hashlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from benchmark_map14 import inspect, LAYERS, LIMIT


class BaselineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'maps').mkdir()
        self.file = self.root/'maps/sample.gpkg'
        db = sqlite3.connect(self.file)
        db.execute('CREATE TABLE gpkg_geometry_columns(table_name,column_name,srs_id)')
        for table in LAYERS:
            db.execute("INSERT INTO gpkg_geometry_columns VALUES (?,'geom',4326)", (table,))
            db.execute(f'CREATE TABLE {table}(fid INTEGER PRIMARY KEY, geom BLOB)')
            db.execute(f'CREATE VIRTUAL TABLE rtree_{table}_geom USING rtree(id,minx,maxx,miny,maxy)')
            for i in range(1, LIMIT + 5):
                db.execute(f'INSERT INTO {table} VALUES (?,?)', (i, b'GPfixture'))
                db.execute(f'INSERT INTO rtree_{table}_geom VALUES (?,0,1,0,1)', (i,))
        db.commit()
        db.close()

    def read(self):
        return inspect(self.root, 'maps/sample.gpkg', hashlib.sha256(self.file.read_bytes()).hexdigest(), (.5,.5))

    def test_bounded_indexed_probe(self):
        before = self.file.stat()
        self.assertEqual(self.read()['indexed_samples']['lines']['sample_count'], LIMIT)
        self.assertEqual(before.st_mtime_ns, self.file.stat().st_mtime_ns)

    def test_bad_indexes(self):
        for statement, error in [
            ('DELETE FROM rtree_points_geom_rowid', 'corrupt'),
            ('DROP TABLE rtree_points_geom', 'missing'),
        ]:
            with self.subTest(statement=statement):
                db = sqlite3.connect(self.file)
                db.execute(statement)
                db.commit()
                db.close()
                with self.assertRaisesRegex(ValueError, error):
                    self.read()

    def test_disconnected_index(self):
        db = sqlite3.connect(self.file)
        db.execute('DELETE FROM lines')
        db.commit()
        db.close()
        with self.assertRaisesRegex(ValueError, 'orphaned'):
            self.read()

    def test_unsafe_path_and_wrong_hash(self):
        with self.assertRaisesRegex(ValueError, 'unsafe'):
            inspect(self.root, 'maps/../file', '')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            inspect(self.root, 'maps/sample.gpkg', '0'*64)
        (self.root/'maps/link').symlink_to(self.file)
        with self.assertRaises(OSError):
            inspect(self.root, 'maps/link', '')

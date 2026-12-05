"""Verified search cache must track SSD file and mount identity."""
import hashlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi import HTTPException
from offline_kit.map_search import VerifiedIndex
from offline_kit.web import _item_file, _root_identity


class VerifiedIndexTests(unittest.TestCase):
    def test_reuse_invalidation_and_restoration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            relative = 'maps/packages/places-index/fixture/one/places.sqlite'
            path = root / relative
            path.parent.mkdir(parents=True)
            conn = sqlite3.connect(path)
            conn.execute('CREATE TABLE places(id TEXT PRIMARY KEY, region, name, category, lon, lat)')
            conn.execute('CREATE VIRTUAL TABLE names USING fts5(id UNINDEXED, name)')
            conn.execute("INSERT INTO places VALUES ('1','fixture','Lisboa','city',-9.13,38.71)")
            conn.commit(); conn.close()
            original = path.read_bytes()
            item = {'path': relative, 'region': 'fixture', 'bytes': len(original),
                    'sha256': hashlib.sha256(original).hexdigest()}
            index = VerifiedIndex(root, _root_identity(root), _item_file, item, 'missing')
            with index.lock:
                first = index.checked_connection()
                self.assertIs(first, index.checked_connection())
                self.assertEqual(first.execute('SELECT name FROM places').fetchone()[0], 'Lisboa')
            path.write_bytes(b'X' * len(original))
            with index.lock, self.assertRaises(HTTPException) as changed:
                index.checked_connection()
            self.assertEqual(changed.exception.status_code, 409)
            path.unlink()
            with index.lock, self.assertRaises(HTTPException) as missing:
                index.checked_connection()
            self.assertEqual(missing.exception.status_code, 503)
            path.write_bytes(original)
            with index.lock:
                self.assertEqual(index.checked_connection().execute('SELECT count(*) FROM places').fetchone()[0], 1)
            index.identity = (index.identity[0], -1)
            with index.lock, self.assertRaises(HTTPException) as mount:
                index.checked_connection()
            self.assertEqual(mount.exception.status_code, 503)
            index.close()


if __name__ == '__main__':
    unittest.main()

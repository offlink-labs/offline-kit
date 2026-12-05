"""Regional index builder preserves reviewed source and address scope."""
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from scripts.build_places_index import build, sha256
from offline_kit.map_search import _fts_expression


def gpkg_point(lon, lat):
    return b'GP\x00\x01' + struct.pack('<I', 4326) + struct.pack('<BIdd', 1, 1, lon, lat)


class PlacesBuilderTests(unittest.TestCase):
    def test_named_and_address_points_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root / 'source.gpkg', root / 'places.sqlite'
            conn = sqlite3.connect(source)
            conn.execute('CREATE TABLE points(fid INTEGER PRIMARY KEY,osm_id TEXT,name TEXT,address TEXT,place TEXT,highway TEXT,other_tags TEXT,geom BLOB)')
            conn.execute('INSERT INTO points VALUES (?,?,?,?,?,?,?,?)',
                         (1, '100', 'Praça da Sé', None, 'square', None,
                          '"addr:housenumber"=>"75","addr:street"=>"Rua do Comércio"', gpkg_point(-9.13, 38.71)))
            conn.execute('INSERT INTO points VALUES (?,?,?,?,?,?,?,?)',
                         (2, '101', None, None, None, None,
                          '"addr:housenumber"=>"1A","addr:street"=>"Rua João Barreira"', gpkg_point(-9.14, 38.72)))
            conn.commit(); conn.close()
            with self.assertRaises(ValueError):
                build(source, output, 'pt-lisbon', '0' * 64, 'https://example.invalid',
                      '2026-11-07', 'f' * 64, 'fixture')
            self.assertFalse(output.exists())
            meta = build(source, output, 'pt-lisbon', sha256(source), 'https://example.invalid',
                         '2026-11-07', 'f' * 64, 'fixture')
            self.assertEqual(meta['record_count'], 3)
            self.assertEqual(meta['address_point_count'], 2)
            conn = sqlite3.connect(output)
            self.assertEqual(conn.execute("SELECT count(*) FROM places WHERE category='address point'").fetchone()[0], 2)
            self.assertEqual(conn.execute("SELECT p.name FROM names n JOIN places p ON p.id=n.id WHERE names MATCH 'Joao' LIMIT 1").fetchone()[0], 'Rua João Barreira 1A')
            address_query = _fts_expression(['Rua', 'João', 'Barreira', '1'], exact_numbers=True)
            self.assertEqual(conn.execute('SELECT count(*) FROM names WHERE names MATCH ?', (address_query,)).fetchone()[0], 0)
            conn.execute("INSERT INTO names VALUES ('other', 'Rua Maria Augusta Bordalo Pinheiro 10')")
            conn.execute("INSERT INTO names VALUES ('right', 'Rua Augusta 10')")
            query = _fts_expression(['Rua', 'Augusta', '10'], exact_numbers=True)
            self.assertEqual(conn.execute('SELECT id FROM names WHERE names MATCH ?', (query,)).fetchall(),
                             [('right',)])
            conn.close()


    def test_place_classes_and_alias_rows_have_one_canonical_feature(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'places.gpkg', Path(tmp) / 'index.sqlite'
            with sqlite3.connect(source) as db:
                db.execute('CREATE TABLE points(fid INTEGER PRIMARY KEY,osm_id TEXT,name TEXT,address TEXT,place TEXT,highway TEXT,other_tags TEXT,geom BLOB)')
                db.executemany('INSERT INTO points VALUES (?,?,?,?,?,?,?,?)', [
                    (1, '10', 'Cidade', None, 'neighbourhood', None, None, gpkg_point(-9.1, 38.7)),
                    (2, '11', 'Cidade', None, 'city', None, None, gpkg_point(-9.1, 38.8)),
                    (3, '12', 'Praça Nova', None, 'square', None,
                     '"alt_name"=>"Rossio;  ROSSIO ; Praça do Rossio; Praça Nova ;;","addr:street"=>"Rua A","addr:housenumber"=>"1"',
                     gpkg_point(-9.1, 38.9)),
                ])
            meta = build(source, output, 'fixture', sha256(source), 'https://example.invalid',
                         '2026-11-07', 'f' * 64, 'v4', place_types_and_aliases=True)
            self.assertEqual((meta['schema_version'], meta['record_count'], meta['alias_count']), (3, 4, 2))
            with sqlite3.connect(output) as db:
                self.assertEqual(db.execute("SELECT category FROM places WHERE name='Cidade' ORDER BY id").fetchall(),
                                 [('neighbourhood',), ('city',)])
                self.assertEqual(db.execute("SELECT n.name, p.name FROM names n JOIN places p ON p.id=n.id WHERE names MATCH 'Rossio' ORDER BY n.name").fetchall(),
                                 [('Praça do Rossio', 'Praça Nova'), ('Rossio', 'Praça Nova')])


if __name__ == '__main__':
    unittest.main()

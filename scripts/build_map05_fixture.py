"""Build the two bundled synthetic Atlanta editions using only SQLite FTS5."""
import hashlib
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

DEST = Path(__file__).resolve().parents[1] / 'config/maps/fixtures'
REGION = 'atlanta-demo'
# id, kind, display name, locality, longitude, latitude, aliases
BASE = [
    ('a1', 'address', '12 Example Lane', 'North District', -84.40, 33.76, ['12 Example Ln']),
    ('a2', 'address', '12 Example Lane', 'South District', -84.39, 33.72, ['12 Example Ln']),
    ('p1', 'poi', 'Example Library', 'North District', -84.40, 33.75, ['Biblioteca Ejemplo']),
]
NEW = ('p2', 'poi', 'Example Garden', 'East District', -84.35, 33.78, ['Jardin Exemple'])


def build(destination):
    catalog = {'id': REGION, 'name': 'Atlanta demo', 'coverage': 'Synthetic Atlanta addresses and POIs only',
               'bounds': [-84.5, 33.7, -84.3, 33.8], 'snapshot': '2026-11-21',
               'attribution': 'OFFLINE-KIT synthetic fixture', 'license': 'Project-authored fixture for internal evaluation',
               'schema_version': 1, 'editions': []}
    for edition, rows in [('v1', BASE), ('v2', [*BASE, NEW])]:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fixture.sqlite'
            with sqlite3.connect(path) as db:
                db.executescript("""
                    CREATE TABLE places(id TEXT PRIMARY KEY, kind TEXT, name TEXT, region TEXT, category TEXT,
                        admin1 TEXT, lon REAL, lat REAL, rank INTEGER);
                    CREATE TABLE aliases(place_id TEXT, name TEXT);
                    CREATE VIRTUAL TABLE names USING fts5(id UNINDEXED, name, alias,
                        tokenize='unicode61 remove_diacritics 2');
                """)
                for key, kind, name, district, lon, lat, aliases in rows:
                    pid = f'{REGION}:{key}'
                    db.execute('INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?)',
                               (pid, kind, name, REGION, kind, district, lon, lat, 0))
                    db.executemany('INSERT INTO aliases VALUES (?,?)', [(pid, a) for a in aliases])
                    db.execute('INSERT INTO names VALUES (?,?,?)', (pid, name, ' '.join([*aliases, district])))
            db.close()
            data = path.read_bytes()
            (destination / f'{REGION}-{edition}.mapindex').write_bytes(data)
            catalog['editions'].append(dict(edition=edition, bytes=len(data), record_count=len(rows),
                                            sha256=hashlib.sha256(data).hexdigest()))
    items = []
    for edition in catalog['editions']:
        items.append({**edition, 'id': REGION, 'region': REGION, 'type': 'places-index',
                      'schema_version': 3, 'name': catalog['name'] + ' (fixture)',
                      'source_snapshot_date': catalog['snapshot'], 'attribution': catalog['attribution'],
                      'license': catalog['license'], 'coverage': catalog['coverage'],
                      'bounds': catalog['bounds'], 'content_classes': ['address', 'poi'],
                      'bundled_fixture': True, 'build_recipe': 'scripts/build_map05_fixture.py',
                      'path': f"maps/packages/places-index/{REGION}/{edition['edition']}/places.sqlite"})
    manifest = destination.parents[1] / 'map-places.json'
    existing = json.loads(manifest.read_text()) if manifest.exists() else {}
    for key, generated in [('packages', items[:1]), ('updates', items[1:])]:
        existing[key] = generated + [item for item in existing.get(key, []) if item.get('region') != REGION]
    manifest.write_text(json.dumps(existing, indent=2) + '\n')


if __name__ == '__main__':
    build(DEST)

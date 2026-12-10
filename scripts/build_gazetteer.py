"""Build the pinned MAP-05 Natural Earth gazetteer. Requires GeoPandas for build only."""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

import geopandas as gpd

SOURCES = {
    'places': ('https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_populated_places_simple.zip', '2963ee08f7743f13f37d5243acd77a2f7a510e26a36c7e04b920f1b381f2b251', '5.1.2'),
    'countries': ('https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_0_countries.zip', 'ce1ac7036499a0edd641fbc093cd209a98f96a49d2eca8480aaacad35138a7f6', '5.1.1'),
}


def build(places_zip: Path, countries_zip: Path, output: Path):
    for key, path in (('places', places_zip), ('countries', countries_zip)):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != SOURCES[key][1]:
            raise ValueError(f'{key} source SHA-256 mismatch')
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(output)
    try:
        conn.executescript('''CREATE TABLE places(id TEXT PRIMARY KEY, kind TEXT NOT NULL,
          name TEXT NOT NULL, alias TEXT NOT NULL, country TEXT NOT NULL, admin1 TEXT NOT NULL,
          lon REAL NOT NULL, lat REAL NOT NULL, rank INTEGER NOT NULL);
          CREATE TABLE aliases(place_id TEXT NOT NULL, name TEXT NOT NULL, lang TEXT NOT NULL,
            PRIMARY KEY(place_id,name,lang));
          CREATE VIRTUAL TABLE names USING fts5(id UNINDEXED, name, alias, tokenize='unicode61 remove_diacritics 2');''')
        countries = gpd.read_file('zip://' + str(countries_zip)).fillna('')
        for _, row in countries.iterrows():
            name = str(row.get('NAME_EN') or row['NAME']).strip()
            aliases = [(str(row.get(k) or '').strip(), k[5:].lower() if k.startswith('NAME_') and len(k) == 7 else 'und')
                       for k in ('NAME', 'NAME_LONG', 'NAME_ALT', 'FORMAL_EN', 'ABBREV', 'ISO_A2', 'ISO_A3',
                                 'NAME_AR', 'NAME_BN', 'NAME_DE', 'NAME_ES', 'NAME_FA', 'NAME_FR', 'NAME_EL',
                                 'NAME_HE', 'NAME_HI', 'NAME_HU', 'NAME_ID', 'NAME_IT', 'NAME_JA', 'NAME_KO',
                                 'NAME_NL', 'NAME_PL', 'NAME_PT', 'NAME_RU', 'NAME_SV', 'NAME_TR', 'NAME_UK',
                                 'NAME_UR', 'NAME_VI', 'NAME_ZH')]
            alias = ' '.join(dict.fromkeys(a for a, _ in aliases if a and a != name))
            lon, lat = float(row['LABEL_X']), float(row['LABEL_Y'])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError('Invalid country label coordinate')
            pid = 'country:' + str(row['ADM0_A3'])
            conn.execute('INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?)', (pid, 'country', name, alias, name, '', lon, lat, 0))
            conn.execute('INSERT INTO names VALUES (?,?,?)', (pid, name, alias))
            conn.executemany('INSERT OR IGNORE INTO aliases VALUES (?,?,?)',
                             ((pid, a, lang) for a, lang in aliases if a and a != name))
        places = gpd.read_file('zip://' + str(places_zip)).fillna('')
        for _, row in places.iterrows():
            name = str(row['name']).strip()
            if not name:
                continue
            aliases = [str(row.get(k) or '').strip() for k in ('nameascii', 'namepar', 'namealt', 'meganame')]
            alias = ' '.join(dict.fromkeys(a for a in aliases if a and a != name))
            lon, lat = float(row['longitude']), float(row['latitude'])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError('Invalid city coordinate')
            pid = 'city:' + str(row['ne_id'])
            country, admin1 = str(row.get('adm0name') or ''), str(row.get('adm1name') or '')
            rank = int(row.get('scalerank') or 10)
            conn.execute('INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?)', (pid, 'city', name, alias, country, admin1, lon, lat, rank))
            conn.execute('INSERT INTO names VALUES (?,?,?)', (pid, name, alias))
            conn.executemany('INSERT OR IGNORE INTO aliases VALUES (?,?,?)',
                             ((pid, a, 'und') for a in aliases if a and a != name))
        conn.commit()
        if conn.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('SQLite integrity check failed')
        count = conn.execute('SELECT count(*) FROM places').fetchone()[0]
    finally:
        conn.close()
    return {'edition': 'natural-earth-5.1.2-5.1.1', 'schema_version': 1,
            'path': 'maps/packages/gazetteer/natural-earth-5.1.2-5.1.1/places.sqlite',
            'bytes': output.stat().st_size, 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
            'record_count': count, 'source_urls': [SOURCES['places'][0], SOURCES['countries'][0]],
            'source_sha256': {key: value[1] for key, value in SOURCES.items()},
            'license': 'Natural Earth public domain', 'attribution': 'Natural Earth',
            'coverage': 'Selected countries and populated places worldwide; not complete address or POI coverage'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--places-zip', type=Path, required=True)
    parser.add_argument('--countries-zip', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    manifest = build(args.places_zip, args.countries_zip, args.output)
    args.manifest.write_text(json.dumps(manifest, indent=2) + '\n')

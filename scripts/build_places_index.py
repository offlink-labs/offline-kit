"""Build a local MAP-05 named-place index from a reviewed M4 GeoPackage."""
import argparse
import csv
import hashlib
import json
import re
import sqlite3
import struct
import subprocess
import tempfile
from pathlib import Path


def point(blob):
    if not blob or blob[:2] != b'GP' or blob[2] != 0:
        return None
    flags = blob[3]
    if flags & 0x10:
        return None
    envelope = (0, 32, 48, 48, 64, 80, 96, 96)[(flags >> 1) & 7]
    offset = 8 + envelope
    if len(blob) < offset + 21:
        return None
    endian = '<' if blob[offset] == 1 else '>' if blob[offset] == 0 else None
    if endian is None or struct.unpack_from(endian + 'I', blob, offset + 1)[0] != 1:
        return None
    lon, lat = struct.unpack_from(endian + 'dd', blob, offset + 5)
    return (lon, lat) if -180 <= lon <= 180 and -90 <= lat <= 90 else None


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def osm_tag(tags, key):
    if not isinstance(tags, str):
        return ''
    match = re.search(r'"' + re.escape(key) + r'"=>"((?:\\.|[^"\\])*)"', tags)
    return match.group(1).replace(r'\"', '"').replace(r'\\', '\\').strip() if match else ''


def add_names(dst, identifier, name, alias_tags=None):
    dst.execute('INSERT INTO names VALUES (?,?)', (identifier, name))
    seen = {name.casefold()}
    for value in osm_tag(alias_tags, 'alt_name').split(';'):
        alias = value.strip()
        if alias and len(alias) <= 200 and alias.casefold() not in seen:
            dst.execute('INSERT INTO names VALUES (?,?)', (identifier, alias))
            seen.add(alias.casefold())


PLACE_TYPES = {'city', 'town', 'village', 'hamlet', 'suburb', 'neighbourhood', 'quarter',
               'locality', 'square'}


def add_polygons(source, dst, region, ogr2ogr, place_types_and_aliases):
    # Compute an interior point even for concave polygons and buildings with holes.
    sql = """SELECT osm_id, osm_way_id, name, amenity, tourism, shop, other_tags,
             ST_X(ST_PointOnSurface(geom)) AS lon, ST_Y(ST_PointOnSurface(geom)) AS lat
             FROM multipolygons WHERE
             (name IS NOT NULL AND (amenity IS NOT NULL OR tourism IS NOT NULL OR shop IS NOT NULL))
             OR (other_tags LIKE '%addr:street%' AND other_tags LIKE '%addr:housenumber%')
             ORDER BY fid"""
    counts = {'polygon_address_count': 0, 'polygon_poi_count': 0}
    with tempfile.TemporaryFile(mode='w+', encoding='utf-8', newline='') as rows:
        subprocess.run([str(ogr2ogr), '-f', 'CSV', '/vsistdout/', str(source),
                        '-dialect', 'SQLite', '-sql', sql], stdout=rows, check=True)
        rows.seek(0)
        for row in csv.DictReader(rows):
            osm_type, osm_id = ('relation', row['osm_id']) if row['osm_id'] else ('way', row['osm_way_id'])
            if not osm_id.isdigit():
                raise ValueError('Missing polygon OSM identity')
            lon, lat = float(row['lon']), float(row['lat'])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError('Invalid polygon location')
            records = []
            street = osm_tag(row['other_tags'], 'addr:street')
            number = osm_tag(row['other_tags'], 'addr:housenumber')
            if street and number and len(street) <= 160 and len(number) <= 24:
                records.append(('address', f'{street} {number}', 'address'))
            name = row['name'].strip()
            category = row['amenity'] or row['tourism'] or row['shop']
            if category and 0 < len(name) <= 200:
                records.append(('poi', name, category))
            for kind, label, category in records:
                identifier = f'{region}:{osm_type}:{osm_id}:{kind}'
                dst.execute('INSERT INTO places VALUES (?,?,?,?,?,?)',
                            (identifier, region, label, category, lon, lat))
                add_names(dst, identifier, label, row['other_tags'] if kind == 'poi' and place_types_and_aliases else None)
                counts[f'polygon_{kind}_count'] += 1
    return counts


def build(source, output, region, expected_hash, source_url, source_snapshot_date, raw_sha256, edition, *,
          polygon_ogr2ogr=None, place_types_and_aliases=False):
    if sha256(source) != expected_hash:
        raise ValueError('GeoPackage SHA-256 does not match the reviewed M4 registry')
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f'file:{source}?mode=ro&immutable=1', uri=True)
    dst = sqlite3.connect(output)
    try:
        dst.executescript('''CREATE TABLE places(id TEXT PRIMARY KEY, region TEXT NOT NULL,
          name TEXT NOT NULL, category TEXT NOT NULL, lon REAL NOT NULL, lat REAL NOT NULL);
          CREATE VIRTUAL TABLE names USING fts5(id UNINDEXED,name,tokenize='unicode61 remove_diacritics 2');''')
        total = 0
        addresses = 0
        for fid, osm_id, name, address, place, highway, other_tags, geom in src.execute(
                'SELECT fid,osm_id,name,address,place,highway,other_tags,geom FROM points WHERE name IS NOT NULL'):
            name = name.strip() if isinstance(name, str) else ''
            coords = point(geom)
            if not name or not coords or len(name) > 200:
                continue
            category = 'place' if place else 'transport' if highway else 'named point'
            if place_types_and_aliases and place in PLACE_TYPES:
                category = place
            identifier = f'{region}:point:{osm_id or fid}'
            inserted = dst.execute('INSERT OR IGNORE INTO places VALUES (?,?,?,?,?,?)',
                                   (identifier, region, name, category, *coords))
            if inserted.rowcount == 0:
                continue
            add_names(dst, identifier, name, other_tags if place_types_and_aliases else None)
            total += 1
        for fid, osm_id, tags, geom in src.execute("""SELECT fid,osm_id,other_tags,geom FROM points
                WHERE other_tags LIKE '%addr:housenumber%' AND other_tags LIKE '%addr:street%'"""):
            street = osm_tag(tags, 'addr:street')
            number = osm_tag(tags, 'addr:housenumber')
            coords = point(geom)
            if not street or not number or not coords or len(street) > 160 or len(number) > 24:
                continue
            name = f'{street} {number}'
            identifier = f'{region}:address:{osm_id or fid}'
            inserted = dst.execute('INSERT OR IGNORE INTO places VALUES (?,?,?,?,?,?)',
                                   (identifier, region, name, 'address point', *coords))
            if inserted.rowcount == 0:
                continue
            dst.execute('INSERT INTO names VALUES (?,?)', (identifier, name))
            total += 1
            addresses += 1
        polygon_counts = {}
        if polygon_ogr2ogr:
            polygon_counts = add_polygons(source, dst, region, polygon_ogr2ogr, place_types_and_aliases)
            total += sum(polygon_counts.values())
        aliases = {}
        if place_types_and_aliases:
            aliases['alias_count'] = dst.execute('SELECT count(*) FROM names').fetchone()[0] - total
        dst.commit()
        if dst.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Index integrity check failed')
    finally:
        src.close()
        dst.close()
    return {'id': region + '-named-points', 'type': 'places-index', 'edition': edition,
            'schema_version': 3 if place_types_and_aliases else 2, 'region': region,
            'content_classes': ['named point', 'address point'] + (['polygon address', 'named polygon POI'] if polygon_counts else []),
            **polygon_counts, **aliases,
            'address_point_count': addresses,
            'record_count': total, 'bytes': output.stat().st_size, 'sha256': sha256(output),
            'source_url': source_url, 'source_snapshot_date': source_snapshot_date,
            'raw_sha256': raw_sha256, 'derived_geopackage_sha256': expected_hash,
            'license': 'ODbL 1.0', 'attribution': '© OpenStreetMap contributors',
            'coverage': ('Selected Lisbon OSM points, polygon addresses and named amenity, tourism and shop polygons'
                         if polygon_counts else 'Named and street-numbered OSM point features in the M4 extract; address coverage is incomplete')}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for name in ('source', 'output', 'region', 'expected-hash', 'source-url',
                 'source-snapshot-date', 'raw-sha256', 'edition', 'manifest'):
        p.add_argument('--' + name, required=True)
    p.add_argument('--polygon-ogr2ogr', help='Local GDAL executable for polygon editions')
    p.add_argument('--place-types-and-aliases', action='store_true',
                   help='Keep settlement classes and index OSM alt_name labels for named features')
    a = p.parse_args()
    meta = build(Path(a.source), Path(a.output), a.region, a.expected_hash,
                 a.source_url, a.source_snapshot_date, a.raw_sha256, a.edition, polygon_ogr2ogr=a.polygon_ogr2ogr,
                 place_types_and_aliases=a.place_types_and_aliases)
    Path(a.manifest).write_text(json.dumps(meta, indent=2) + '\n')

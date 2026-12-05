#!/usr/bin/env python3
"""Cross-check MAP-05 expected IDs against pinned Natural Earth and M4 source rows."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import unicodedata
import zipfile

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / 'docs/evidence/maps/map05/accuracy-candidate.json'
GAZETTEER = REPO / 'config/map-gazetteer.json'
PLACES = REPO / 'config/map-places.json'


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def fold(value):
    return ''.join(char for char in unicodedata.normalize('NFKD', value.casefold())
                   if not unicodedata.combining(char))


def dbf_records(archive):
    with zipfile.ZipFile(archive) as source:
        name = next(name for name in source.namelist() if name.endswith('.dbf'))
        raw = source.read(name)
    count = struct.unpack_from('<I', raw, 4)[0]
    header_length, record_length = struct.unpack_from('<HH', raw, 8)
    fields = []
    for offset in range(32, header_length - 1, 32):
        field = raw[offset:offset + 32]
        fields.append((field[:11].split(b'\0', 1)[0].decode('ascii'), field[16]))
    if header_length + count * record_length > len(raw):
        raise ValueError('Truncated Natural Earth DBF')
    for index in range(count):
        record = raw[header_length + index * record_length:header_length + (index + 1) * record_length]
        if record[0] == 0x2a:
            continue
        position = 1
        result = {}
        for field_name, length in fields:
            result[field_name] = record[position:position + length].decode('utf-8', 'replace').strip(' \x00')
            position += length
        yield result


def review(root, gpkg):
    fixture = json.loads(FIXTURE.read_text())
    gazetteer = json.loads(GAZETTEER.read_text())
    regional = next(item for item in json.loads(PLACES.read_text())['packages']
                    if item['region'] == 'pt-lisbon-addresses')
    raw_dir = root / 'maps/raw/map05'
    place_zip = raw_dir / 'ne_10m_populated_places_simple.zip'
    country_zip = raw_dir / 'ne_10m_admin_0_countries.zip'
    sources = {'places': place_zip, 'countries': country_zip, 'gpkg': gpkg,
               'gazetteer_index': root / gazetteer['path'], 'regional_index': root / regional['path']}
    expected = {'places': gazetteer['source_sha256']['places'],
                'countries': gazetteer['source_sha256']['countries'],
                'gpkg': regional['derived_geopackage_sha256'],
                'gazetteer_index': gazetteer['sha256'], 'regional_index': regional['sha256']}
    checksums = {key: {'sha256': sha256(path), 'matches_manifest': sha256(path) == expected[key],
                       'bytes': path.stat().st_size} for key, path in sources.items()}
    if not all(item['matches_manifest'] for item in checksums.values()):
        raise ValueError('A source or index checksum does not match its pinned manifest')
    countries = {row['ADM0_A3']: row for row in dbf_records(country_zip)}
    cities = {row['ne_id']: row for row in dbf_records(place_zip)}
    source_db = sqlite3.connect(f'file:{gpkg}?mode=ro', uri=True)
    checks = []
    try:
        for item in fixture['global']:
            for expected_id in item['ids']:
                kind, key = expected_id.split(':', 1)
                row = (countries if kind == 'country' else cities).get(key)
                fields = ('NAME', 'NAME_EN', 'NAME_ES', 'NAME_DE', 'NAME_FR', 'NAME_JA',
                          'NAME_IT', 'NAME_NL', 'NAME_PT', 'NAME_LONG', 'NAME_ALT') if kind == 'country' else (
                          'name', 'nameascii', 'namepar', 'namealt', 'meganame')
                matched = bool(row and any(fold(item['q']) == fold(row.get(field, '')) for field in fields))
                checks.append({'scope': 'global', 'query': item['q'], 'id': expected_id,
                               'source_row_present': row is not None, 'query_in_source_names': matched})
        for item in fixture['regional']:
            for expected_id in item['ids']:
                kind, osm_id = expected_id.rsplit(':', 2)[-2:]
                row = source_db.execute('SELECT name,other_tags FROM points WHERE osm_id=?', (osm_id,)).fetchone()
                matched = False
                if row:
                    if kind == 'point':
                        matched = fold(item['q']) == fold(row[0] or '')
                    else:
                        matched = all(fold(part) in fold(row[1] or '') for part in item['q'].rsplit(' ', 1))
                checks.append({'scope': 'regional', 'query': item['q'], 'id': expected_id,
                               'source_row_present': row is not None, 'query_in_source_names': matched})
    finally:
        source_db.close()
    return {'kind': 'MAP-05 source cross-check', 'fixture_sha256': sha256(FIXTURE),
            'checksums': checksums, 'positive_id_checks': checks,
            'positive_ids_source_matched': sum(item['query_in_source_names'] for item in checks),
            'positive_ids_total': len(checks),
            'negative_cases': [item['q'] for scope in ('global', 'regional') for item in fixture[scope]
                               if not item['ids']],
            'limitations': ['Source ZIP and GeoPackage checksums are local integrity evidence, not publisher authentication.',
                            'Negative cases assert absence from these selected indexes, not the whole source world.',
                            'This mechanical cross-check is separate from human fixture review and target-M1 accuracy.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--gpkg', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink() or not args.output.parent.is_dir():
        parser.error('--output must be a new file in an existing directory')
    report = review(args.root, args.gpkg)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'positive_ids_source_matched': report['positive_ids_source_matched'],
                      'positive_ids_total': report['positive_ids_total']}))
    return 0 if report['positive_ids_source_matched'] == report['positive_ids_total'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

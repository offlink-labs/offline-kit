"""Verify the four Lisbon polygon cases through a disposable install/update cycle."""
import argparse
import csv
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'src'))
from offline_kit.web import create_app


def evaluate(root, base_file, update_file, source, ogr2ogr):
    region = 'pt-lisbon-addresses'
    catalog = json.loads((REPO / 'config/map-places.json').read_text())
    base = next(i for i in catalog['packages'] if i['region'] == region)
    update = next(i for i in catalog['updates'] if i['region'] == region and i['edition'] == 'm4-2026-11-11-v3')
    endpoint = '/api/maps/search/regions/' + region
    report = {'edition': update['edition'], 'sha256': update['sha256'], 'cases': []}
    origin = 'http://127.0.0.1'
    password = secrets.token_urlsafe(24)

    def open_client():
        return TestClient(create_app(root, login_password=password), base_url=origin,
                          auth=('kit', password))

    def change_index(client, action, body):
        session = client.get('/api/session')
        session.raise_for_status()
        response = client.post(endpoint + '/' + action, json=body, headers={
            'Origin': origin, 'X-CSRF-Token': session.json()['csrf_token'],
        })
        response.raise_for_status()

    with open_client() as client:
        for action, item, index in [('install', base, base_file), ('update', update, update_file)]:
            target = root / item['path'].replace('/packages/', '/imports/')
            target.parent.mkdir(parents=True)
            shutil.copyfile(index, target)
            change_index(client, action, {
                'edition': item['edition'], 'sha256': item['sha256'], 'consent': True})
    with open_client() as client:
        fixture = REPO / 'docs/evidence/maps/map05/lisbon-next-edition.json'
        for case in json.loads(fixture.read_text())['cases']:
            response = client.get(endpoint, params={'q': case['query']})
            response.raise_for_status()
            payload = response.json()
            kind = 'address' if case['class'] == 'address' else 'poi'
            expected = f"{region}:{case['osm_type']}:{case['osm_id']}:{kind}"
            for rank, hit in enumerate(payload['results'], 1):
                if hit['id'] == expected:
                    break
            else:
                raise ValueError(f'Missing result {expected}')
            if (payload['edition'] != update['edition'] or hit['kind'] != case['class']
                    or hit['name'] != case['query'] or rank > 10):
                raise ValueError(f'Unexpected result for {expected}')
            sql = (f"SELECT ST_Intersects(geom,AsGPB(MakePoint({hit['lon']},{hit['lat']},4326))) AS inside "
                   f"FROM multipolygons WHERE osm_id='{int(case['osm_id'])}'")
            rows = subprocess.check_output([ogr2ogr, '-f', 'CSV', '/vsistdout/', source,
                                            '-dialect', 'SQLite', '-sql', sql], text=True)
            if list(csv.DictReader(rows.splitlines())) != [{'inside': '1'}]:
                raise ValueError(f'Coordinate outside polygon {expected}')
            report['cases'].append({'query': case['query'], 'rank': rank, 'result': hit, 'on_source_polygon': True})
        change_index(client, 'rollback', {'consent': True})
        if client.get(endpoint, params={'q': 'Lisboa'}).json()['edition'] != base['edition']:
            raise ValueError('Rollback did not restore the base edition')
        report['restored_edition'] = base['edition']
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('base', 'update', 'source', 'ogr2ogr'):
        parser.add_argument('--' + option, required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(evaluate(Path(tmp), args.base, args.update, args.source, args.ogr2ogr),
                         indent=2, ensure_ascii=False))

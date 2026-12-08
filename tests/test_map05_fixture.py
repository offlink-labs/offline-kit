"""Exercise the catalog shipped with Maps through the normal web API."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.web import create_app


class FixtureLifecycle(unittest.TestCase):
    def test_regional_address_and_poi_lifecycle(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            client = TestClient(create_app(root, login_password='fixture-only'), base_url='http://localhost', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})
            prefix = '/api/maps/search/regions'
            index = client.get(prefix).json()['indexes'][0]
            url = prefix + '/' + index['region']
            query = lambda text: client.get(url, params={'q': text})
            def write(action, **body):
                token = client.get('/api/session').json()['csrf_token']
                return client.post(url+'/'+action, json=body,
                                   headers={'Origin': 'http://localhost', 'X-CSRF-Token': token})

            def change(action, **body):
                return write(action, **{'consent': True, **body})

            self.assertEqual(index['state'], 'missing')
            self.assertEqual(query('Library').status_code, 503)
            for action in ('install', 'migrate', 'remove', 'rollback', 'update'):
                with self.subTest(action=action):
                    body = {'consent': True, 'sha256': index['sha256']}
                    self.assertEqual(client.post(url+'/'+action, json=body).status_code, 403)
                    self.assertEqual(client.post(url+'/'+action, json=body, headers={
                        'Origin': 'http://localhost', 'X-CSRF-Token': 'incorrect'
                    }).status_code, 403)
            self.assertEqual(write('install', sha256=index['sha256']).status_code, 400)
            self.assertEqual(change('install', sha256=index['sha256']).status_code, 200)
            addresses = query('12 Example Lane').json()['results']
            self.assertEqual({(r['kind'],r['admin1']) for r in addresses},
                             {('address','North District'), ('address','South District')})
            self.assertEqual(query('Biblioteca Ejemplo').json()['results'][0]['match'], 'alias')
            self.assertFalse(query('Garden').json()['results'])
            update = index['reviewed_updates'][0]
            self.assertEqual(change('update',edition='v2',sha256='0'*64).status_code, 400)
            self.assertEqual(query('Library').json()['edition'], 'v1')
            self.assertEqual(change('update', edition='v2', sha256=update['sha256']).status_code, 200)
            client.close()
            client = TestClient(create_app(root, login_password='fixture-only'), base_url='http://localhost', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})
            garden = query('Garden').json()
            self.assertEqual((garden['edition'], garden['results'][0]['kind']), ('v2','poi'))
            self.assertEqual(change('remove').status_code, 200)
            self.assertEqual(query('Library').status_code, 503)
            self.assertFalse(list(root.rglob('places.sqlite')))
            self.assertEqual(change('install',sha256=index['sha256']).status_code, 200)
            self.assertEqual(query('Library').json()['edition'],'v1')
            client.close()


class FixtureCatalogIntegration(unittest.TestCase):
    def test_rebuild_preserves_other_regions(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
        from build_map05_fixture import build
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / 'config/maps/fixtures'
            destination.mkdir(parents=True)
            manifest = Path(temp) / 'config/map-places.json'
            base = {'region': 'pt-lisbon-addresses', 'edition': 'v2', 'sha256': 'retained-base'}
            update = {'region': 'pt-lisbon-addresses', 'edition': 'v4', 'sha256': 'retained-update'}
            manifest.write_text(json.dumps({'packages': [base], 'updates': [update]}))
            build(destination)
            build(destination)
            actual = json.loads(manifest.read_text())
            self.assertIn(base, actual['packages'])
            self.assertIn(update, actual['updates'])
            self.assertEqual(len(actual['packages']), 2)
            self.assertEqual(len(actual['updates']), 2)

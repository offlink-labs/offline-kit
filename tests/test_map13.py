"""Offline catalog, provider queue and persistent transfer contract."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'scripts'), str(ROOT / 'tests')]
from test_map_downloads import catalog, Opener, DIGEST
from discover_map_packs import discover
from offline_kit.map_source_catalog import validate_catalog, artifacts_for_location, search_locations, CatalogError
from offline_kit.maps.downloads import MapDownloads, HTTPException


def fixture():
    data = catalog()
    place, item = data['locations'][0], data['artifacts'][0]
    item.update(installer_profile='pmtiles-v3-region', bytes=1200, max_bytes=1200)
    data['providers'].append(dict(data['providers'][0], id='alternate', name='Alternate'))
    for n in range(1, 50):
        key = f'area-{n}'
        data['locations'].append(dict(place, id=key, name=f'Fixture {n}', kind='country' if n == 1 else 'region'))
        data['artifacts'].append(dict(item, id=f'map-{n}', location_id=key,
                                      provider_id='alternate', name=f'Fixture {n} pack',
                                      source_url=f'https://example.test/{n}.pmtiles',
                                      max_bytes=1000000000, bytes=n*1000000))
    place.update(parent_id='area-2', aliases=['Testville'])
    data['locations'][2].update(parent_id='area-1')
    data['artifacts'][3].update(overlap_ids=['test-place'], enabled=False, installer_profile=None, format='osm.pbf')
    data['artifacts'][4].update(overlap_ids=['test-place'], enabled=False)
    return data


class RegionalPacks(unittest.TestCase):
    def test_hierarchy_overlap_providers_and_disabled_entries(self):
        with patch('socket.socket', side_effect=AssertionError('offline')):
            data = validate_catalog(fixture())
            self.assertEqual(len(data['artifacts']), 50)
            key = search_locations('TESTVILLE', catalog=data)[0]['id']
            rows = artifacts_for_location(key, catalog=data)
            self.assertEqual([r['coverage_match'] for r in rows], ['direct','parent','parent','overlap','overlap'])
            self.assertEqual(len({r['provider_id'] for r in rows}), 2)
            self.assertEqual(len(artifacts_for_location(key, catalog=data, downloadable_only=True)), 3)
            self.assertEqual(artifacts_for_location('missing', catalog=data), [])
            data['artifacts'][1]['coverage'] = {'type':'Polygon','coordinates':[[[5,5],[6,5],[6,6],[5,5]]]}
            self.assertNotIn('map-1', [r['id'] for r in artifacts_for_location(key, catalog=data)])

    def test_reject_cycles_and_unknown_overlaps(self):
        data = fixture()
        data['locations'][1]['parent_id'] = 'test-place'
        with self.assertRaisesRegex(CatalogError, 'cycle'):
            validate_catalog(data)
        data = fixture()
        data['artifacts'][0]['overlap_ids'] = ['unknown']
        with self.assertRaisesRegex(CatalogError, 'overlap'):
            validate_catalog(data)

    def test_local_discovery_never_promotes(self):
        with tempfile.TemporaryDirectory() as tmp, patch('socket.socket', side_effect=AssertionError('offline')):
            path = Path(tmp)/'index.json'
            entry = dict(id='abc', name='Fixture', enabled=True, urls={'pbf':'https://example.test/raw.pbf'})
            path.write_text(json.dumps(dict(type='FeatureCollection',features=[dict(properties=entry)])))
            other = Path(tmp)/'other.json'
            row = dict(id='xyz', name='Test', edition='v1', source_url='https://example.test/xyz', format='pmtiles')
            other.write_text(json.dumps(dict(provider_id='alternate', entries=[row])))
            results = discover([path, other, path])['pending']
            self.assertEqual(len(results), 2)
            self.assertTrue(all(not r['enabled'] and r['status']=='pending' for r in results))
            self.assertTrue(results[1]['requires_conversion'])
            row['source_url'] = 'file:///unsupported'
            other.write_text(json.dumps(dict(provider_id='alternate', entries=[row])))
            with self.assertRaises(ValueError):
                discover([other])

    def test_shared_job_restart_and_edition_change(self):
        gate = threading.Event()
        class Delayed(Opener):
            def open(self, request, timeout):
                gate.wait(3)
                return super().open(request, timeout)
        with tempfile.TemporaryDirectory() as tmp:
            opener = Delayed()
            manager = MapDownloads(tmp, catalog, opener=opener)
            first = manager.start('test-map', True)
            try:
                self.assertEqual(manager.start('test-map', True)['job_id'], first['job_id'])
                self.assertEqual(manager.list_jobs()[0]['sha256'], DIGEST)
                with self.assertRaises(HTTPException):
                    manager.start('test-map', True, edition='stale', sha256=DIGEST)
            finally:
                gate.set()
            for _ in range(300):
                if manager.status(first['job_id'])['state']=='downloaded':
                    break
                threading.Event().wait(.01)
            recovered = MapDownloads(tmp, catalog, opener=opener).list_local_downloads()['downloads'][0]
            self.assertFalse(recovered['installable'])  # Legacy download-only v4 fixture.
            self.assertEqual(recovered['sha256'], DIGEST)
            updated = MapDownloads(tmp, lambda:catalog(sha='a'*64), opener=opener)
            self.assertFalse(updated.list_local_downloads()['downloads'][0]['installable'])
            self.assertEqual(len(opener.urls), 1)

    def test_legacy_raw_pack_contract(self):
        data = json.loads((ROOT/'config/library-packs.json').read_text())
        ids = {'maps-us-georgia','maps-us-new-york-city','maps-uk-london','maps-es-valencia','maps-pt-lisbon','maps-portugal'}
        self.assertTrue(ids <= {p['id'] for p in data['packs']})
        self.assertEqual(ids, {s['pack'] for s in data['sources'] if s['format']=='osm.pbf'
                               and s['destination'].startswith('maps/raw/') and s['pack'] in ids})

    def test_restart_install_and_offline_archive_via_real_routes(self):
        import hashlib
        import os
        import time
        from contextlib import contextmanager
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from offline_kit.maps.downloads import register_map_downloads
        from offline_kit.map_packages import register_region_packages

        from map13_tile import archive
        payload = archive()
        data = fixture()
        item = data['artifacts'][0]
        item.update(bytes=len(payload), max_bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())
        data = validate_catalog(data)
        item = data["artifacts"][0]

        class LocalProvider(Opener):
            def open(self, request, timeout):
                response = super().open(request, timeout)
                response.headers = {'Content-Length':str(len(payload))}
                return response

        @contextmanager
        def open_file(root, identity, relative, kind):
            path = root/relative
            with path.open('rb') as stream:
                yield stream.fileno(), path, os.fstat(stream.fileno())

        def wait(client, prefix, job):
            self.assertEqual(job.status_code, 202, job.text)
            for _ in range(200):
                status = client.get(prefix+job.json()['job_id']).json()
                if status['state'] in ('downloaded','installed','failed','cancelled'):
                    return status['state']
                time.sleep(.01)
            self.fail('Job timeout')

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'maps').mkdir()
            provider = LocalProvider(payload)

            def restart():
                app = FastAPI()
                register_map_downloads(app, root, lambda:data, require_write=lambda _:None, opener=provider)
                register_region_packages(app, root, identity=(1,1), open_file=open_file,
                                         require_write=lambda _:None, map_source_catalog_loader=lambda:data)
                return TestClient(app)

            client = restart()
            params = dict(artifact_id=item['id'], consent=True, sha256=item['sha256'], edition=item['edition'])
            self.assertEqual(client.post('/api/maps/downloads', json=dict(params,edition='old')).status_code,409)
            job = client.post('/api/maps/downloads',json=params)
            self.assertEqual(wait(client,'/api/maps/downloads/jobs/',job),'downloaded')
            client = restart()
            self.assertEqual(client.get('/api/maps/downloads/jobs').json()['jobs'],[])
            local = client.get('/api/maps/downloads/local').json()['downloads'][0]
            self.assertTrue(local['installable'])
            item['license'] = 'Changed since download'
            self.assertFalse(client.get('/api/maps/downloads/local').json()['downloads'][0]['installable'])
            item['license'] = local['license']
            endpoint = f"/api/maps/downloads/{local['id']}/{local['edition']}/install"
            job = client.post(endpoint,json=dict(consent=True,sha256=local['sha256']))
            self.assertEqual(wait(client,'/api/maps/regions/jobs/',job),'installed')
            client = restart()
            self.assertEqual(client.get('/api/maps/regions').json()['packages'][0]['verification_state'],'verified')
            result = client.get('/api/maps/regions/test-map/region.pmtiles',headers={'Range':'bytes=0-7'})
            self.assertEqual(result.status_code,206)
            self.assertEqual(result.content,b'PMTiles\x03')
            self.assertEqual(len(provider.urls),1)

"""MAP-02 lifecycle tests use synthetic archives and a disposable content root."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from unittest import mock
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.map_packages import RegionPackages, register_region_packages


def entry(data, edition='2026-11-test'):
    return {'id':'atlanta-demo','name':'Atlanta metro (synthetic fixture)','edition':edition,
            'source_url':'https://example.invalid/atlanta.pmtiles','source_snapshot_date':'fixture-only',
            'bounds':[-85.2,33.4,-83.8,34.4],'min_zoom':6,'max_zoom':12,'bytes':len(data),
            'sha256':hashlib.sha256(data).hexdigest(),'license':'Fixture only; not for redistribution',
            'attribution':'Synthetic test data','build_recipe':'Generated in unit test; no geodata'}


class RegionPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = b'PMTiles\x03fixture-region'
        self.global_dir = self.root / 'maps/packages/global-overview'
        self.global_dir.mkdir(parents=True)
        self.global_data = b'PMTiles\x03global-map-unchanged'
        (self.global_dir / 'world.pmtiles').write_bytes(self.global_data)
        self.catalog = [entry(self.data)]
        self.manager = self.manager_for(self.data)

    def tearDown(self):
        self.temp.cleanup()

    def manager_for(self, payload):
        def fetch(_url, output, _expected):
            Path(output).write_bytes(payload)
        return RegionPackages(self.root, self.catalog, fetch=fetch)

    class SimulatedCrash(BaseException):
        pass

    def test_preview_is_truthful_and_read_only(self):
        result = self.manager.listing()
        package = result['packages'][0]
        self.assertEqual(package['bounds'], self.catalog[0]['bounds'])
        self.assertGreater(package['disk_required_bytes'], package['bytes'])
        self.assertEqual(package['license'], 'Fixture only; not for redistribution')
        self.assertTrue(result['global_overview_independent'])
        self.assertFalse((self.root / 'maps/packages/regions').exists())

    def test_consent_checksum_activation_and_removal_preserve_global(self):
        with self.assertRaises(Exception):
            self.manager.install('atlanta-demo', False)
        result = self.manager.install('atlanta-demo', True)
        self.assertEqual(result['verified_sha256'], hashlib.sha256(self.data).hexdigest())
        listing = self.manager.listing()['packages'][0]
        self.assertTrue(listing['installed'])
        installed_path = self.root / 'maps/packages/regions/atlanta-demo/2026-11-test/region.pmtiles'
        self.assertEqual(installed_path.read_bytes(), self.data)
        saved = self.root / 'maps/saved-user-data/pins.json'
        saved.parent.mkdir(parents=True)
        saved.write_text('{"pins":["keep"]}')
        self.assertTrue(self.manager.remove('atlanta-demo', True)['removed'])
        self.assertFalse(installed_path.parent.exists())
        self.assertEqual((self.global_dir / 'world.pmtiles').read_bytes(), self.global_data)
        self.assertEqual(saved.read_text(), '{"pins":["keep"]}')

    def test_checksum_failure_does_not_activate_or_leave_partial(self):
        manager = self.manager_for(b'PMTiles\x03wrong-region')
        with self.assertRaises(Exception):
            manager.install('atlanta-demo', True)
        self.assertFalse(self.manager.listing()['packages'][0]['installed'])
        self.assertEqual(list((self.root / 'maps/staging').iterdir()), [])

    def test_interrupted_transfer_cleans_partial_staging_file(self):
        def interrupted(_url, output, _expected):
            Path(output).write_bytes(b'PMTiles\x03partial')
            raise OSError('simulated interrupted transfer')
        manager = RegionPackages(self.root, self.catalog, fetch=interrupted)
        with self.assertRaises(Exception):
            manager.install('atlanta-demo', True)
        self.assertEqual(list((self.root / 'maps/staging').iterdir()), [])
        self.assertFalse((self.root / 'maps/packages/regions/registry.json').exists())

    def test_low_disk_fails_before_transfer_or_activation(self):
        usage = mock.Mock(total=100, used=99, free=1)
        fetch = mock.Mock()
        manager = RegionPackages(self.root, self.catalog, fetch=fetch)
        with mock.patch('offline_kit.map_packages.shutil.disk_usage', return_value=usage):
            with self.assertRaises(Exception):
                manager.install('atlanta-demo', True)
        fetch.assert_not_called()
        self.assertFalse((self.root / 'maps/packages/regions/registry.json').exists())
        self.assertEqual(list((self.root / 'maps/staging').iterdir()), [])

    def test_duplicate_catalog_ids_are_rejected_as_ambiguous(self):
        manager = RegionPackages(self.root, [self.catalog[0], dict(self.catalog[0], name='Ambiguous')])
        self.assertEqual(manager.listing()['packages'], [])

    def test_malformed_catalog_types_are_not_coerced(self):
        invalid = [
            dict(self.catalog[0], min_zoom='6'),
            dict(self.catalog[0], bounds='-85.2,33.4,-83.8,34.4'),
            dict(self.catalog[0], source_url='https:///missing-host'),
            dict(self.catalog[0], sha256=123),
        ]
        self.assertEqual(RegionPackages(self.root, invalid).listing()['packages'], [])

    def test_stale_predictable_stage_symlink_is_never_followed(self):
        staging = self.root / 'maps/staging'
        staging.mkdir(parents=True)
        outside = self.root.parent / (self.root.name + '-outside')
        outside.write_bytes(b'preserve')
        link = staging / 'atlanta-demo-2026-11-test.part'
        link.symlink_to(outside)
        try:
            self.manager.install('atlanta-demo', True)
            self.assertEqual(outside.read_bytes(), b'preserve')
            self.assertTrue(link.is_symlink())
        finally:
            outside.unlink(missing_ok=True)

    def test_default_fetch_refuses_symlink_staging_target(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *_args): return None
            def geturl(self): return 'https://example.invalid/package.pmtiles'
            def read(self, _size): return b'PMTiles\x03payload'
        outside = self.root.parent / (self.root.name + '-fetch-outside')
        outside.write_bytes(b'preserve')
        stage = self.root / 'stage.part'
        stage.symlink_to(outside)
        try:
            with mock.patch('offline_kit.map_packages.open_https', return_value=Response()):
                with self.assertRaises(OSError):
                    RegionPackages._fetch('https://example.invalid/package.pmtiles', stage, 16)
            self.assertEqual(outside.read_bytes(), b'preserve')
        finally:
            outside.unlink(missing_ok=True)
            stage.unlink(missing_ok=True)

    def test_registry_manifest_size_must_be_valid(self):
        packages = self.root / 'maps/packages/regions'
        packages.mkdir(parents=True)
        (packages / 'registry.json').write_text(json.dumps({
            'atlanta-demo': {'edition': '2026-11-test', 'manifest': {'bytes': 'bad'}}
        }))
        with self.assertRaises(Exception):
            self.manager.listing()

    def test_recovery_adopts_verified_package_after_install_crash(self):
        with mock.patch.object(self.manager, '_atomic_json', side_effect=self.SimulatedCrash):
            with self.assertRaises(self.SimulatedCrash):
                self.manager.install('atlanta-demo', True)
        recovered = self.manager.listing()['packages'][0]
        self.assertTrue(recovered['installed'])
        self.assertEqual(recovered['verification_state'], 'verified')

    def test_recovery_restores_package_after_removal_crash_before_registry(self):
        self.manager.install('atlanta-demo', True)
        with mock.patch.object(self.manager, '_atomic_json', side_effect=self.SimulatedCrash):
            with self.assertRaises(self.SimulatedCrash):
                self.manager.remove('atlanta-demo', True)
        recovered = self.manager.listing()['packages'][0]
        self.assertTrue(recovered['installed'])
        self.assertEqual(recovered['verification_state'], 'verified')

    def test_recovery_finishes_removal_after_registry_crash(self):
        self.manager.install('atlanta-demo', True)
        with mock.patch('offline_kit.map_packages.shutil.rmtree', side_effect=self.SimulatedCrash):
            with self.assertRaises(self.SimulatedCrash):
                self.manager.remove('atlanta-demo', True)
        recovered = self.manager.listing()['packages'][0]
        self.assertFalse(recovered['installed'])
        self.assertEqual(list((self.root / 'maps/staging').iterdir()), [])

    def test_recovery_completes_update_after_registry_swap_crash(self):
        self.manager.install('atlanta-demo', True)
        old_edition = self.catalog[0]['edition']
        new_data = b'PMTiles\x03replacement-edition'
        self.catalog = [entry(new_data, '2026-12-test')]
        manager = self.manager_for(new_data)
        with mock.patch.object(manager, '_atomic_json', side_effect=self.SimulatedCrash):
            with self.assertRaises(self.SimulatedCrash):
                manager.install('atlanta-demo', True)
        recovered = manager.listing()['packages'][0]
        self.assertEqual(recovered['installed_edition'], '2026-12-test')
        self.assertEqual(recovered['verification_state'], 'verified')
        self.assertFalse((self.root / 'maps/packages/regions/atlanta-demo' / old_edition).exists())

    def test_recovery_cleans_stale_partial_transfer_for_known_catalog_entry(self):
        staging = self.root / 'maps/staging'
        staging.mkdir(parents=True)
        stale = staging / 'atlanta-demo-2026-11-test-deadbeef.part'
        stale.write_bytes(b'partial')
        self.manager.listing()
        self.assertFalse(stale.exists())

    def test_modified_installed_archive_is_reported_corrupted(self):
        self.manager.install('atlanta-demo', True)
        target = self.root / 'maps/packages/regions/atlanta-demo/2026-11-test/region.pmtiles'
        target.write_bytes(b'PMTiles\x03tampered')
        item = self.manager.listing()['packages'][0]
        self.assertTrue(item['installed'])
        self.assertEqual(item['verification_state'], 'corrupted')

    def test_update_is_atomic_and_old_edition_survives_bad_candidate(self):
        self.manager.install('atlanta-demo', True)
        old = self.catalog[0]
        newer_data = b'PMTiles\x03newer-region-data'
        self.catalog = [entry(newer_data, '2026-12-test')]
        bad = self.manager_for(b'PMTiles\x03corrupt')
        with self.assertRaises(Exception):
            bad.install('atlanta-demo', True)
        registry = json.loads((self.root / 'maps/packages/regions/registry.json').read_text())
        self.assertEqual(registry['atlanta-demo']['edition'], old['edition'])
        self.assertTrue((self.root / 'maps/packages/regions/atlanta-demo' / old['edition'] / 'region.pmtiles').exists())
        self.manager = self.manager_for(newer_data)
        self.manager.install('atlanta-demo', True)
        registry = json.loads((self.root / 'maps/packages/regions/registry.json').read_text())
        self.assertEqual(registry['atlanta-demo']['edition'], '2026-12-test')
        self.assertFalse((self.root / 'maps/packages/regions/atlanta-demo' / old['edition']).exists())

    def test_invalid_catalog_and_unsafe_paths_fail_closed(self):
        self.assertEqual(RegionPackages(self.root, [{'id':'../../x'}]).listing()['packages'], [])
        region_root = self.root / 'maps/packages/regions'
        region_root.parent.mkdir(parents=True, exist_ok=True)
        region_root.symlink_to(self.root)
        with self.assertRaises(Exception):
            self.manager.install('atlanta-demo', True)

    def test_tampered_registry_cannot_escape_package_directory(self):
        packages = self.root / 'maps/packages/regions'
        packages.mkdir(parents=True)
        outside = self.root / 'maps/packages/keep-this'
        outside.mkdir()
        (outside / 'sentinel').write_text('preserve')
        (packages / 'registry.json').write_text(json.dumps({
            'atlanta-demo': {'edition': '..', 'manifest': {'bytes': 8}}
        }))
        with self.assertRaises(Exception):
            self.manager.install('atlanta-demo', True)
        self.assertEqual((outside / 'sentinel').read_text(), 'preserve')

    def test_invalid_registry_shape_fails_closed(self):
        packages = self.root / 'maps/packages/regions'
        packages.mkdir(parents=True)
        (packages / 'registry.json').write_text('[]')
        with self.assertRaises(Exception):
            self.manager.listing()

    def test_http_routes_require_consent_and_report_verified_lifecycle(self):
        catalog_path = self.root / 'catalog.json'
        catalog_path.write_text(json.dumps({'schema_version':1,'packages':self.catalog}))
        app = FastAPI()
        register_region_packages(app, self.root, catalog_path=catalog_path,
                                 fetch=lambda _url, output, _size: Path(output).write_bytes(self.data),
                                 require_write=lambda _request: None)
        client = TestClient(app)
        preview = client.get('/api/maps/regions')
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.json()['packages'][0]['bounds'], self.catalog[0]['bounds'])
        self.assertEqual(client.post('/api/maps/regions/atlanta-demo/install', json={}).status_code, 400)
        started = client.post('/api/maps/regions/atlanta-demo/install', json={'consent':True})
        self.assertEqual(started.status_code, 202)
        job_id = started.json()['job_id']
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            job = client.get(f'/api/maps/regions/jobs/{job_id}').json()
            if job['state'] in {'installed','failed','cancelled'}: break
            time.sleep(0.01)
        self.assertEqual(job['state'], 'installed')
        self.assertEqual(client.get('/api/maps/regions').json()['packages'][0]['verification_state'], 'verified')
        removed = client.post('/api/maps/regions/atlanta-demo/remove', json={'consent':True})
        self.assertEqual(removed.status_code, 200)
        self.assertTrue(removed.json()['removed'])

    def test_verified_region_archive_supports_bounded_range_reads(self):
        catalog_path = self.root / 'catalog.json'
        catalog_path.write_text(json.dumps({'schema_version':1,'packages':self.catalog}))

        @contextmanager
        def open_file(_root, _identity, relative, _kind):
            path = self.root / relative
            fd = os.open(path, os.O_RDONLY)
            try:
                yield fd, path, os.fstat(fd)
            finally:
                os.close(fd)

        app = FastAPI()
        register_region_packages(app, self.root, catalog_path=catalog_path,
                                 fetch=lambda _url, output, _size: Path(output).write_bytes(self.data),
                                 identity=(1, 1), open_file=open_file,
                                 require_write=lambda _request: None)
        client = TestClient(app)
        self.assertEqual(client.get('/api/maps/regions/atlanta-demo/region.pmtiles').status_code, 404)
        self.assertEqual(client.post('/api/maps/regions/atlanta-demo/install',
                                     json={'consent':True}).status_code, 202)
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            listing = client.get('/api/maps/regions').json()
            if listing['packages'][0]['installed']:
                break
            time.sleep(0.01)
        response = client.get('/api/maps/regions/atlanta-demo/region.pmtiles',
                              headers={'Range':'bytes=0-7'})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.content, b'PMTiles\x03')
        self.assertEqual(response.headers['content-range'], f'bytes 0-7/{len(self.data)}')
        self.assertEqual(client.get('/api/maps/regions/unknown/region.pmtiles').status_code, 404)

    def test_http_transfer_job_can_be_cancelled_and_cleans_staging(self):
        entered = threading.Event()
        release = threading.Event()
        def slow_fetch(_url, output, _size):
            entered.set()
            release.wait(2)
            Path(output).write_bytes(self.data)
        catalog_path = self.root / 'catalog.json'
        catalog_path.write_text(json.dumps({'schema_version':1,'packages':self.catalog}))
        app = FastAPI()
        register_region_packages(app, self.root, catalog_path=catalog_path, fetch=slow_fetch,
                                 require_write=lambda _request: None)
        client = TestClient(app)
        started = client.post('/api/maps/regions/atlanta-demo/install', json={'consent':True})
        self.assertEqual(started.status_code, 202)
        job_id = started.json()['job_id']
        self.assertTrue(entered.wait(1))
        self.assertEqual(client.post(f'/api/maps/regions/jobs/{job_id}/cancel').status_code, 200)
        release.set()
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            job = client.get(f'/api/maps/regions/jobs/{job_id}').json()
            if job['state'] in {'installed','failed','cancelled'}: break
            time.sleep(0.01)
        self.assertEqual(job['state'], 'cancelled')
        self.assertEqual(list((self.root / 'maps/staging').iterdir()), [])

    def test_default_fetch_reports_progress_and_honors_cancel(self):
        class Response:
            def __init__(self): self.chunks = iter([b'PMTiles\x03', b'payload', b''])
            def __enter__(self): return self
            def __exit__(self, *_args): return None
            def geturl(self): return 'https://example.invalid/package.pmtiles'
            def read(self, _size): return next(self.chunks)
        stage = self.root / 'progress.part'
        stage.write_bytes(b'')
        updates = []
        with mock.patch('offline_kit.map_packages.open_https', return_value=Response()):
            RegionPackages._fetch('https://example.invalid/package.pmtiles', stage, 15,
                                  lambda done,total: updates.append((done,total)))
        self.assertEqual(updates[-1], (15,15))
        self.assertEqual(stage.read_bytes(), b'PMTiles\x03payload')


if __name__ == '__main__':
    unittest.main()

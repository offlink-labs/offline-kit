"""MAP-03 explicit import scans are read-only and fail closed on unsafe data."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from unittest.mock import patch
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.map_imports import scan_imports
from offline_kit.map_packages import register_region_packages


WRITE_HEADERS = {'X-CSRF-Token': 'map-fixture'}


def require_write(request):
    if request.headers.get('x-csrf-token') != WRITE_HEADERS['X-CSRF-Token']:
        raise HTTPException(403, 'Write confirmation required')


def manifest(data, package_id='user-atlas', edition='2026-11'):
    return {'id': package_id, 'name': 'User atlas', 'edition': edition,
            'source_snapshot_date': '2026-11-17', 'bounds': [-85.2, 33.4, -83.8, 34.4],
            'min_zoom': 5, 'max_zoom': 12, 'bytes': len(data),
            'sha256': hashlib.sha256(data).hexdigest(), 'license': 'ODbL',
            'attribution': '© OpenStreetMap contributors', 'build_recipe': 'Local import'}


class MapImportScanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.archive = b'PMTiles\x03fixture-user-package'
        self.import_dir = self.root / 'maps/imports/user-atlas/2026-11'
        self.import_dir.mkdir(parents=True)
        (self.import_dir / 'manifest.json').write_text(json.dumps(manifest(self.archive)))
        (self.import_dir / 'region.pmtiles').write_bytes(self.archive)

    def tearDown(self):
        self.temp.cleanup()

    def test_valid_scan_verifies_metadata_and_preserves_source_and_m4(self):
        raw = self.root / 'maps/raw/legacy.osm.pbf'
        derived = self.root / 'maps/derived/legacy.gpkg'
        raw.parent.mkdir(parents=True)
        derived.parent.mkdir(parents=True)
        raw.write_bytes(b'raw-preserved')
        derived.write_bytes(b'derived-preserved')
        before_manifest = (self.import_dir / 'manifest.json').read_bytes()
        before_archive = (self.import_dir / 'region.pmtiles').read_bytes()

        result = scan_imports(self.root)

        self.assertEqual(result['scanned_count'], 1)
        self.assertEqual(result['bytes_scanned'], len(self.archive))
        item = result['imports'][0]
        self.assertEqual(item['state'], 'valid')
        self.assertEqual(item['metadata']['sha256'], hashlib.sha256(self.archive).hexdigest())
        self.assertEqual((self.import_dir / 'manifest.json').read_bytes(), before_manifest)
        self.assertEqual((self.import_dir / 'region.pmtiles').read_bytes(), before_archive)
        self.assertEqual(raw.read_bytes(), b'raw-preserved')
        self.assertEqual(derived.read_bytes(), b'derived-preserved')
        self.assertFalse((self.root / 'maps/packages/regions').exists())

    def test_missing_import_root_is_read_only(self):
        other = Path(self.temp.name) / 'empty-root'
        other.mkdir()
        self.assertEqual(scan_imports(other)['imports'], [])
        self.assertFalse((other / 'maps').exists())

    def test_manifest_path_mismatch_hash_header_and_bounds_fail_closed(self):
        cases = [
            (dict(manifest(self.archive), id='../../outside'), 'ID'),
            (dict(manifest(self.archive), sha256='0' * 64), 'SHA-256'),
            (dict(manifest(self.archive), bounds=[5, 4, 3, 2]), 'bounds'),
        ]
        for changed, expected in cases:
            with self.subTest(expected=expected):
                (self.import_dir / 'manifest.json').write_text(json.dumps(changed))
                result = scan_imports(self.root)['imports'][0]
                self.assertEqual(result['state'], 'rejected')
                self.assertTrue(any(expected.lower() in error.lower() for error in result['errors']))
        (self.import_dir / 'manifest.json').write_text(json.dumps(manifest(self.archive)))
        (self.import_dir / 'region.pmtiles').write_bytes(b'bad-header')
        result = scan_imports(self.root)['imports'][0]
        self.assertEqual(result['state'], 'rejected')
        self.assertTrue(any('PMTiles v3 header' in error for error in result['errors']))

    def test_symlink_import_directories_and_archive_are_never_followed(self):
        outside = Path(self.temp.name) / 'outside'
        outside.mkdir()
        (outside / 'region.pmtiles').write_bytes(self.archive)
        (outside / 'manifest.json').write_text(json.dumps(manifest(self.archive)))
        link = self.root / 'maps/imports/symlink'
        link.symlink_to(outside, target_is_directory=True)
        result = scan_imports(self.root)
        self.assertTrue(any(item['state'] == 'rejected' for item in result['imports']))
        link.unlink()
        archive = self.import_dir / 'region.pmtiles'
        archive.unlink()
        archive.symlink_to(outside / 'region.pmtiles')
        result = scan_imports(self.root)['imports'][0]
        self.assertEqual(result['state'], 'rejected')
        self.assertTrue(any('could not be verified' in error for error in result['errors']))

    def test_reserved_and_duplicate_ids_report_conflicts(self):
        self.assertEqual(scan_imports(self.root, reserved_ids={'user-atlas'})['imports'][0]['state'], 'conflict')
        second = self.root / 'maps/imports/user-atlas/2026-12'
        second.mkdir()
        alt = b'PMTiles\x03second-edition'
        (second / 'manifest.json').write_text(json.dumps(manifest(alt, edition='2026-12')))
        (second / 'region.pmtiles').write_bytes(alt)
        result = scan_imports(self.root)
        self.assertEqual([item['state'] for item in result['imports']], ['conflict', 'conflict'])

    def test_scan_byte_budget_prevents_hashing_oversized_actual_file(self):
        with patch('offline_kit.map_imports.MAX_SCAN_BYTES', 8):
            result = scan_imports(self.root)
        self.assertEqual(result['bytes_scanned'], 0)
        self.assertTrue(result['truncated'])
        self.assertTrue(any('byte budget' in error.lower()
                            for error in result['imports'][0]['errors']))

    def test_scan_opens_manifest_and_archive_with_nonblocking_flags(self):
        with patch('offline_kit.map_imports.os.open', wraps=os.open) as opened:
            result = scan_imports(self.root)
        self.assertEqual(result['imports'][0]['state'], 'valid')
        files = {call.args[0]: call.args[1] for call in opened.call_args_list
                 if call.args[0] in {'manifest.json', 'region.pmtiles'}}
        self.assertEqual(set(files), {'manifest.json', 'region.pmtiles'})
        for flags in files.values():
            self.assertTrue(flags & os.O_NONBLOCK)

    def test_scan_rejects_nonregular_manifest_and_archive(self):
        for name in ('manifest.json', 'region.pmtiles'):
            with self.subTest(name=name):
                path = self.import_dir / name
                original = path.read_bytes()
                path.unlink()
                path.mkdir()
                try:
                    result = scan_imports(self.root)['imports'][0]
                    self.assertEqual(result['state'], 'rejected')
                    self.assertTrue(any('not a regular file' in error for error in result['errors']))
                finally:
                    path.rmdir()
                    path.write_bytes(original)

    def test_scan_endpoint_is_explicit_and_returns_no_install_registry(self):
        catalog = self.root / 'catalog.json'
        catalog.write_text('{"packages":[]}')
        app = FastAPI()
        register_region_packages(app, self.root, catalog_path=catalog, require_write=require_write)
        with TestClient(app, headers=WRITE_HEADERS) as client:
            response = client.post('/api/maps/imports/scan')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['imports'][0]['state'], 'valid')
        self.assertFalse((self.root / 'maps/packages/regions').exists())

    def test_map_mutations_require_write_confirmation(self):
        catalog = self.root / 'catalog.json'
        catalog.write_text('{"packages":[]}')
        app = FastAPI()
        register_region_packages(app, self.root, catalog_path=catalog, require_write=require_write)
        actions = {
            '/api/maps/imports/scan': None,
            '/api/maps/imports/user-atlas/2026-11/install': {'consent': True},
            '/api/maps/regions/user-atlas/install': {'consent': True},
            '/api/maps/regions/user-atlas/remove': {'consent': True},
            '/api/maps/regions/jobs/unknown/cancel': None,
            '/api/maps/downloads/user-atlas/2026-11/install': {'consent': True},
        }
        with TestClient(app) as client:
            for path, body in actions.items():
                for headers in ({}, {'X-CSRF-Token': 'incorrect'}):
                    with self.subTest(path=path, headers=headers):
                        self.assertEqual(client.post(path, json=body, headers=headers).status_code, 403)
        self.assertFalse((self.root / 'maps/packages/regions').exists())

    def test_scan_rejects_parallel_work_and_releases_slot_when_done(self):
        catalog = self.root / 'catalog.json'
        catalog.write_text('{"packages":[]}')
        app = FastAPI()
        register_region_packages(app, self.root, catalog_path=catalog, require_write=require_write)
        entered, release = threading.Event(), threading.Event()

        def delayed_scan(*args, **kwargs):
            entered.set()
            if not release.wait(5):
                raise TimeoutError('Test did not release the map import scan')
            return scan_imports(*args, **kwargs)

        with patch('offline_kit.map_imports.scan_imports', side_effect=delayed_scan), \
                ThreadPoolExecutor() as pool:
            client = TestClient(app, headers=WRITE_HEADERS)
            running = pool.submit(client.post, '/api/maps/imports/scan')
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(client.post('/api/maps/imports/scan').status_code, 409)
            finally:
                release.set()
            self.assertEqual(running.result(timeout=5).status_code, 200)
        self.assertEqual(client.post('/api/maps/imports/scan').status_code, 200)

    def test_import_install_uses_registry_range_route_and_remove_preserves_source(self):
        catalog = self.root / 'catalog.json'
        catalog.write_text('{"packages":[]}')
        app = FastAPI()

        @contextmanager
        def open_file(root, _identity, relative, _kind):
            path = root.joinpath(*relative.split('/'))
            fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
            try:
                yield fd, path, os.fstat(fd)
            finally:
                os.close(fd)

        register_region_packages(app, self.root, catalog_path=catalog, require_write=require_write,
                                 identity=(1, 2), open_file=open_file)
        source = (self.import_dir / 'region.pmtiles').read_bytes()
        with TestClient(app, headers=WRITE_HEADERS) as client:
            denied = client.post('/api/maps/imports/user-atlas/2026-11/install', json={
                'consent': False, 'sha256': hashlib.sha256(source).hexdigest()})
            self.assertEqual(denied.status_code, 400)
            installed = client.post('/api/maps/imports/user-atlas/2026-11/install', json={
                'consent': True, 'sha256': hashlib.sha256(source).hexdigest()})
            self.assertEqual(installed.status_code, 202)
            job = installed.json()
            for _ in range(100):
                job = client.get(f"/api/maps/regions/jobs/{job['job_id']}").json()
                if job['state'] not in {'queued', 'copying', 'verifying', 'activating'}:
                    break
                time.sleep(0.01)
            self.assertEqual(job['state'], 'installed', job)
            package = client.get('/api/maps/regions').json()['packages'][0]
            self.assertEqual(package['origin'], 'user-import')
            self.assertEqual(package['verification_state'], 'verified')
            ranged = client.get('/api/maps/regions/user-atlas/region.pmtiles',
                                headers={'Range': 'bytes=0-7'})
            self.assertEqual(ranged.status_code, 206)
            self.assertEqual(ranged.content, source[:8])
            removed = client.post('/api/maps/regions/user-atlas/remove', json={'consent': True})
            self.assertEqual(removed.status_code, 200)
            self.assertTrue(removed.json()['removed'])
            self.assertEqual((self.import_dir / 'region.pmtiles').read_bytes(), source)
            self.assertEqual(client.get('/api/maps/regions/user-atlas/region.pmtiles').status_code, 404)

    def test_import_install_rejects_changed_preview_hash_and_changed_archive(self):
        catalog = self.root / 'catalog.json'
        catalog.write_text('{"packages":[]}')
        app = FastAPI()
        register_region_packages(app, self.root, catalog_path=catalog, require_write=require_write)
        original_hash = hashlib.sha256(self.archive).hexdigest()
        with TestClient(app, headers=WRITE_HEADERS) as client:
            mismatch = client.post('/api/maps/imports/user-atlas/2026-11/install', json={
                'consent': True, 'sha256': '0' * 64})
            self.assertEqual(mismatch.status_code, 409)
            (self.import_dir / 'region.pmtiles').write_bytes(b'PMTiles\x03changed-after-preview')
            accepted = client.post('/api/maps/imports/user-atlas/2026-11/install', json={
                'consent': True, 'sha256': original_hash})
            self.assertEqual(accepted.status_code, 202)
            job = accepted.json()
            for _ in range(100):
                job = client.get(f"/api/maps/regions/jobs/{job['job_id']}").json()
                if job['state'] not in {'queued', 'copying', 'verifying', 'activating'}:
                    break
                time.sleep(0.01)
            self.assertEqual(job['state'], 'failed')
            self.assertFalse((self.root / 'maps/packages/regions/registry.json').exists())

    def test_import_install_rejects_ambiguous_id_with_multiple_editions(self):
        second = self.root / 'maps/imports/user-atlas/2026-12'
        second.mkdir()
        second_archive = b'PMTiles\x03second-edition'
        (second / 'manifest.json').write_text(json.dumps(manifest(second_archive, edition='2026-12')))
        (second / 'region.pmtiles').write_bytes(second_archive)
        catalog = self.root / 'catalog.json'
        catalog.write_text('{"packages":[]}')
        app = FastAPI()
        register_region_packages(app, self.root, catalog_path=catalog, require_write=require_write)
        with TestClient(app, headers=WRITE_HEADERS) as client:
            response = client.post('/api/maps/imports/user-atlas/2026-11/install', json={
                'consent': True, 'sha256': hashlib.sha256(self.archive).hexdigest()})
        self.assertEqual(response.status_code, 409)
        self.assertFalse((self.root / 'maps/packages/regions').exists())

    def test_import_install_recovers_fully_promoted_package_after_registry_failure(self):
        catalog = self.root / 'catalog.json'
        catalog.write_text('{"packages":[]}')
        app = FastAPI()
        manager = register_region_packages(app, self.root, catalog_path=catalog, require_write=require_write)
        original_atomic_json = manager._atomic_json
        manager._atomic_json = lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError('simulated registry failure'))
        expected_hash = hashlib.sha256(self.archive).hexdigest()
        with TestClient(app, headers=WRITE_HEADERS) as client:
            first = client.post('/api/maps/imports/user-atlas/2026-11/install', json={
                'consent': True, 'sha256': expected_hash}).json()
            for _ in range(100):
                failed = client.get(f"/api/maps/regions/jobs/{first['job_id']}").json()
                if failed['state'] not in {'queued', 'copying', 'verifying', 'activating'}:
                    break
                time.sleep(0.01)
            self.assertEqual(failed['state'], 'failed')
            promoted = self.root / 'maps/packages/regions/user-atlas/2026-11'
            self.assertTrue((promoted / 'region.pmtiles').is_file())
            self.assertFalse((self.root / 'maps/packages/regions/registry.json').exists())
            manager._atomic_json = original_atomic_json
            second = client.post('/api/maps/imports/user-atlas/2026-11/install', json={
                'consent': True, 'sha256': expected_hash}).json()
            for _ in range(100):
                recovered = client.get(f"/api/maps/regions/jobs/{second['job_id']}").json()
                if recovered['state'] not in {'queued', 'copying', 'verifying', 'activating'}:
                    break
                time.sleep(0.01)
            self.assertEqual(recovered['state'], 'installed', recovered)
            self.assertTrue(client.get('/api/maps/regions').json()['packages'][0]['installed'])


if __name__ == '__main__':
    unittest.main()

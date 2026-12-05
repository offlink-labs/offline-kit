import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from fastapi import HTTPException
from offline_kit.maps.downloads import MapDownloads, _download, _artifact, CHUNK_SIZE


DATA = b'fake verified PMTiles bytes'
DIGEST = hashlib.sha256(DATA).hexdigest()


def catalog(enabled=True, sha=DIGEST):
    return {
        'schema_version': 1, 'catalog_id': 'test-catalog', 'catalog_revision': 'test', 'published_at': None,
        'locations': [{'id': 'test-place', 'name': 'Test Place', 'kind': 'city', 'aliases': [],
                      'coverage': {'type': 'Polygon', 'coordinates': [[[0,0],[1,0],[1,1],[0,1],[0,0]]]}}],
        'providers': [{'id': 'test-provider', 'name': 'Test provider', 'source_page': 'https://maps.example.test/',
                       'status': 'reviewed', 'reviewed_at': '2026-11-25T00:00:00Z'}],
        'artifacts': [{'id': 'test-map', 'location_id': 'test-place', 'provider_id': 'test-provider',
                       'name': 'Test PMTiles', 'source_url': 'https://maps.example.test/test.pmtiles',
                       'source_page': 'https://maps.example.test/', 'edition': '2026-11-25',
                       'source_snapshot_date': '2026-11-25', 'license': 'ODbL 1.0',
                       'attribution': '© OpenStreetMap contributors', 'format': 'pmtiles',
                       'bytes': len(DATA), 'max_bytes': len(DATA), 'sha256': sha,
                       'integrity_basis': 'publisher_sha256',
                       'coverage': {'type': 'Polygon', 'coordinates': [[[0,0],[1,0],[1,1],[0,1],[0,0]]]},
                       'installer_profile': 'pmtiles-v4', 'capabilities': ['streets'],
                       'verification': {'status': 'verified', 'evidence': 'Synthetic unit fixture',
                                        'verified_at': '2026-11-25T00:00:00Z'}, 'enabled': enabled}]
    }


class Response(io.BytesIO):
    headers = {'Content-Length': str(len(DATA))}
    def __enter__(self): return self
    def __exit__(self, *args): self.close()


class Opener:
    def __init__(self, data=DATA): self.data=data; self.urls=[]
    def open(self, request, timeout):
        self.urls.append(request.full_url)
        return Response(self.data)


class MapDownloadTests(unittest.TestCase):
    def test_inventory_excludes_internal_metadata_and_preserves_map_datasets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = set()
            metadata = []
            for folder in ('maps/raw', 'maps/derived', 'maps/imports',
                           'maps/packages/regions', 'knowledge/maps'):
                directory = root / folder
                directory.mkdir(parents=True)
                for name in ('registry.json', 'REGISTRY.JSON', 'manifest.json', 'download-receipt.json'):
                    path = directory / name
                    path.write_text('{}')
                    metadata.append(path)
                for name in ('city.gpkg', 'city.osm.pbf', 'city.geojson', 'city.json', 'city.pmtiles'):
                    (directory / name).write_text('{}')
                    expected.add(f'{folder}/{name}')
            inventory = MapDownloads(tmp, catalog).list_local_map_files()
            self.assertEqual({item['path'] for item in inventory['files']}, expected)
            self.assertFalse(inventory['truncated'])
            self.assertTrue(all(path.read_text() == '{}' for path in metadata))

    def test_shortbread_zip_is_saved_with_original_zip_extension_in_one_megabyte_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = catalog()
            artifact = source['artifacts'][0]
            artifact.update(format='pmtiles-shortbread-zip', installer_profile='pmtiles-v3-shortbread-zip',
                            source_url='https://maps.example.test/test.pmtiles.zip')
            opener = Opener()
            manager = MapDownloads(tmp, lambda: source, opener=opener)
            started = manager.start('test-map', True)
            for _ in range(200):
                result = manager.status(started['job_id'])
                if result['state'] in {'downloaded', 'failed', 'cancelled'}: break
                threading.Event().wait(.005)
            relative='knowledge/maps/test-map/2026-11-25/test-map-2026-11-25.zip'
            self.assertEqual(result['state'], 'downloaded', result)
            self.assertEqual((Path(tmp)/relative).read_bytes(), DATA)
            self.assertEqual(CHUNK_SIZE, 1024 * 1024)

    def test_download_streams_original_to_knowledge_maps_and_writes_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            opener=Opener(); manager=MapDownloads(tmp, catalog, opener=opener)
            started=manager.start('test-map', True)
            for _ in range(200):
                result=manager.status(started['job_id'])
                if result['state'] in {'downloaded','failed','cancelled'}: break
                threading.Event().wait(.005)
            self.assertEqual(result['state'], 'downloaded', result)
            relative='knowledge/maps/test-map/2026-11-25/test-map-2026-11-25.pmtiles'
            self.assertEqual((Path(tmp)/relative).read_bytes(), DATA)
            receipt=json.loads((Path(tmp)/'knowledge/maps/test-map/2026-11-25/download-receipt.json').read_text())
            self.assertEqual(receipt['path'], relative)
            self.assertEqual(receipt['sha256'], DIGEST)
            self.assertEqual(opener.urls, ['https://maps.example.test/test.pmtiles'])
            self.assertEqual(list((Path(tmp)/'knowledge/maps/test-map/2026-11-25').glob('*.part')), [])

    def test_bad_digest_leaves_no_downloaded_file_or_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager=MapDownloads(tmp, lambda:catalog(sha='0'*64), opener=Opener())
            started=manager.start('test-map', True)
            for _ in range(200):
                result=manager.status(started['job_id'])
                if result['state'] in {'downloaded','failed','cancelled'}: break
                threading.Event().wait(.005)
            self.assertEqual(result['state'], 'failed')
            folder=Path(tmp)/'knowledge/maps/test-map/2026-11-25'
            self.assertEqual(list(folder.iterdir()), [])

    def test_unknown_or_unverified_catalog_artifact_is_rejected(self):
        with self.assertRaises(HTTPException): _artifact(catalog(enabled=False), 'test-map')
        with self.assertRaises(HTTPException): _artifact(catalog(), 'unknown')

    def test_download_requires_explicit_consent(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(HTTPException): MapDownloads(tmp, catalog).start('test-map', False)

    def test_symlink_in_map_destination_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            (Path(tmp)/'knowledge').mkdir()
            (Path(tmp)/'knowledge/maps').symlink_to(outside, target_is_directory=True)
            with self.assertRaises(OSError):
                _download(tmp, catalog()['artifacts'][0], len(DATA), len(DATA), DIGEST, '.pmtiles',
                          threading.Event(), lambda *_:None, Opener())
            self.assertEqual(list(Path(outside).iterdir()), [])


if __name__ == '__main__': unittest.main()

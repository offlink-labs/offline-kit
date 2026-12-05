"""Shortbread ZIP imports stay bounded, verified and renderer-aware."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.map_imports import scan_imports
from offline_kit.map_packages import RegionPackages, _stage_downloaded_pmtiles_import


class ShortbreadImportTests(unittest.TestCase):
    def test_download_archive_extracts_scans_installs_and_lists_shortbread(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'maps').mkdir()
            artifact_id, edition = 'test-shortbread', '2026-11-23'
            member = 'test-shortbread/malta.pmtiles'
            payload = bytearray(b'fixture-data' * 100)
            payload[:8] = b'PMTiles\x03'
            payload[100], payload[101] = 0, 14
            payload = bytes(payload)
            digest, md5 = hashlib.sha256(payload).hexdigest(), hashlib.md5(payload).hexdigest()
            download = root / 'knowledge/maps' / artifact_id / edition
            download.mkdir(parents=True)
            archive_path = download / f'{artifact_id}-{edition}.zip'
            with zipfile.ZipFile(archive_path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr('test-shortbread/', '')
                archive.writestr(member, payload)
                archive.writestr('test-shortbread/CHECKSUM.txt', f'{md5}  malta.pmtiles\n')
            archive_bytes = archive_path.read_bytes()
            artifact = {
                'id': artifact_id, 'edition': edition, 'name': 'Test Shortbread',
                'provider_id': 'fixture-provider', 'source_url': 'https://example.test/map.zip',
                'source_page': 'https://example.test/maps', 'source_snapshot_date': edition,
                'format': 'pmtiles-shortbread-zip', 'bytes': len(archive_bytes),
                'sha256': hashlib.sha256(archive_bytes).hexdigest(),
                'integrity_basis': 'reviewed_manifest_sha256', 'license': 'Fixture only',
                'attribution': 'Synthetic fixture', 'installer_profile': 'pmtiles-v3-shortbread-zip',
                'archive_member': member, 'inner_bytes': len(payload),
                'inner_sha256': digest, 'inner_md5': md5, 'renderer_profile': 'shortbread',
                'coverage': {'type': 'Polygon', 'coordinates': [[[14, 35], [15, 35], [15, 37], [14, 37], [14, 35]]]},
            }
            relative = f'knowledge/maps/{artifact_id}/{edition}/{archive_path.name}'
            receipt = {key: artifact[key] for key in (
                'edition', 'name', 'provider_id', 'source_url', 'source_page',
                'source_snapshot_date', 'format', 'bytes', 'sha256', 'integrity_basis',
                'license', 'attribution')}
            receipt.update({'schema_version': 1, 'artifact_id': artifact_id,
                            'state': 'downloaded', 'path': relative})
            (download / 'download-receipt.json').write_text(json.dumps(receipt))

            _stage_downloaded_pmtiles_import(root, artifact, {'id': 'fixture-provider'})
            _stage_downloaded_pmtiles_import(root, artifact, {'id': 'fixture-provider'})
            scan = scan_imports(root)
            self.assertEqual(scan['imports'][0]['state'], 'valid')
            self.assertEqual(scan['imports'][0]['metadata']['renderer_profile'], 'shortbread')
            installed = RegionPackages(root, []).install_import(
                artifact_id, edition, True, digest)
            self.assertTrue(installed['installed'])
            package_listing = RegionPackages(root, []).listing()['packages']
            package = next(item for item in package_listing if item['id'] == artifact_id)
            self.assertEqual(package['renderer_profile'], 'shortbread')
            self.assertEqual(package['verification_state'], 'verified')


if __name__ == '__main__':
    unittest.main()

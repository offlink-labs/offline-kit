"""Disk and identity enforcement for local regional pack jobs."""
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tests')]
from test_map_downloads import catalog, DATA, DIGEST, Opener
from offline_kit.maps.downloads import MapDownloads, _download, HTTPException
from offline_kit.maps.preview import HEADROOM
from offline_kit.map_packages import _stage_downloaded_pmtiles_import


class MapAdmissionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.opener = Opener()
        self.data = catalog()
        self.item = self.data['artifacts'][0]
        self.item.update(installer_profile='pmtiles-v3-region', bytes=1200, max_bytes=1200)
        self.manager = MapDownloads(self.root, lambda: self.data, opener=self.opener)

    def start(self):
        return self.manager.start('test-map', True, edition=self.item['edition'], sha256=DIGEST)

    def test_full_peak_and_recheck_after_queue(self):
        required = HEADROOM + 2400
        with patch('shutil.disk_usage', return_value=SimpleNamespace(free=required-1)):
            with self.assertRaises(HTTPException) as exc:
                self.start()
            self.assertEqual(exc.exception.status_code, 507)
        self.assertEqual(self.manager.list_jobs(), [])
        with patch('shutil.disk_usage', side_effect=[SimpleNamespace(free=required),
                                                     SimpleNamespace(free=required-1)]):
            job = self.start()
            for _ in range(200):
                result = self.manager.status(job['job_id'])
                if result['state'] == 'failed':
                    break
                threading.Event().wait(.005)
        self.assertEqual(result['state'], 'failed')
        self.assertIn('Insufficient space', result['error'])
        self.assertEqual(self.opener.urls, [])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_missing_capacity_blocks_jobs(self):
        with patch('shutil.disk_usage', side_effect=OSError):
            with self.assertRaises(HTTPException) as exc:
                self.start()
            self.assertEqual(exc.exception.status_code, 503)
        self.assertFalse(self.opener.urls)

    def test_install_preflight_preserves_files_and_rejects_unbounded_zip(self):
        for archive, required in ((False, HEADROOM+1200), (True, HEADROOM+3200)):
            if archive:
                self.item.update(format='pmtiles-shortbread-zip', installer_profile='pmtiles-v3-shortbread-zip',
                                 inner_bytes=1600, inner_sha256='a'*64, inner_md5='b'*32,
                                 renderer_profile='shortbread', archive_member='fixture/map.pmtiles')
            with patch('shutil.disk_usage', return_value=SimpleNamespace(free=required-1)):
                with self.assertRaises(HTTPException) as exc:
                    _stage_downloaded_pmtiles_import(self.root, self.item, self.data['providers'][0])
                self.assertEqual(exc.exception.status_code, 507)
        del self.item['inner_bytes']
        with self.assertRaises(HTTPException) as exc:
            self.start()
        self.assertEqual(exc.exception.status_code, 409)
        with self.assertRaises(HTTPException) as exc:
            _stage_downloaded_pmtiles_import(self.root, self.item, self.data['providers'][0])
        self.assertEqual(exc.exception.status_code, 409)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_receipt_collision_before_and_during_transfer(self):
        target = self.root/'knowledge/maps/test-map/2026-11-25'
        target.mkdir(parents=True)
        receipt = target/'download-receipt.json'

        def transfer(progress):
            return _download(self.root, catalog()['artifacts'][0], len(DATA), len(DATA),
                             DIGEST, '.pmtiles', threading.Event(), progress, self.opener)

        receipt.write_text('prior edition')
        with self.assertRaises(HTTPException) as exc:
            transfer(lambda *_: None)
        self.assertEqual(exc.exception.status_code, 409)
        self.assertEqual(self.opener.urls, [])
        self.assertEqual(receipt.read_text(), 'prior edition')
        receipt.unlink()
        with self.assertRaises(FileExistsError):
            transfer(lambda *_: receipt.write_text('concurrent edition'))
        self.assertEqual(receipt.read_text(), 'concurrent edition')
        self.assertEqual(list(target.iterdir()), [receipt])

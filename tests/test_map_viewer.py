"""MAP-01 range, integrity and isolation checks against disposable content."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
try:
    from fastapi.testclient import TestClient
    from offline_kit.web import create_app
except ImportError:
    TestClient = None


@unittest.skipIf(TestClient is None, 'optional web dependencies unavailable')
class MapViewerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.folder = self.root / 'maps/packages/global-overview'
        self.folder.mkdir(parents=True)
        self.data = b'PMTiles\x03' + bytes(range(256)) * 100
        self.path = self.folder / 'world.pmtiles'
        self.path.write_bytes(self.data)
        config = {'name':'Fixture','edition':'test','max_zoom':5,'source_url':'https://example.invalid',
                  'attribution':'Fixture only','assets':{'world.pmtiles':{
                      'bytes':len(self.data),'sha256':hashlib.sha256(self.data).hexdigest()}}}
        original = Path.read_text
        def read(path, *args, **kwargs):
            return json.dumps(config) if path.name == 'map-viewer.json' else original(path, *args, **kwargs)
        with patch.object(Path, 'read_text', read):
            self.client = TestClient(create_app(self.root, login_password='fixture-only'), base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        self.url = '/api/maps/assets/world.pmtiles'

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def test_ranges_and_validators(self):
        self.assertTrue(self.client.get('/api/maps/status').json()['ready'])
        for value,start,end in [('bytes=0-126',0,127),('bytes=800-999',800,1000),('bytes=-12',len(self.data)-12,len(self.data))]:
            response = self.client.get(self.url, headers={'Range':value})
            self.assertEqual(response.status_code,206)
            self.assertEqual(response.content,self.data[start:end])
            self.assertEqual(response.headers['content-range'],f'bytes {start}-{end-1}/{len(self.data)}')
        head=self.client.head(self.url)
        self.assertEqual(int(head.headers['content-length']),len(self.data))
        self.assertEqual(head.content,b'')
        self.assertEqual(self.client.get(self.url,headers={'If-None-Match':head.headers['etag']}).status_code,304)
        fallback=self.client.get(self.url,headers={'Range':'bytes=0-4','If-Range':'"old"'})
        self.assertEqual(fallback.status_code,200)
        self.assertEqual(fallback.content,self.data)

    def test_bad_ranges_and_unlisted_paths(self):
        for value in ['bytes=999999-','bytes=8-2','bytes=0-1,3-4','bytes=-0','bytes=-','bytes=fish','bytes='+('9'*100)+'-']:
            self.assertEqual(self.client.get(self.url,headers={'Range':value}).status_code,416,value)
        for _ in range(12):
            self.assertEqual(self.client.get(self.url,headers={'Range':'bytes=0-7'}).status_code,206)
        for path in ['not-listed','fonts/../../config/ai.json','%2e%2e/config/ai.json']:
            self.assertEqual(self.client.get('/api/maps/assets/'+path).status_code,404)

    def test_change_after_verification_rejected(self):
        self.assertTrue(self.client.get('/api/maps/status').json()['ready'])
        self.path.write_bytes(b'X'*len(self.data))
        self.assertFalse(self.client.get('/api/maps/status').json()['ready'])
        self.assertEqual(self.client.get(self.url,headers={'Range':'bytes=0-7'}).status_code,409)

    def test_missing_corrupt_and_symlink(self):
        self.path.unlink()
        self.assertFalse(self.client.get('/api/maps/status').json()['ready'])
        outside=self.root/'outside';outside.write_bytes(self.data)
        self.path.symlink_to(outside)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.path.unlink();self.path.write_bytes(b'partial')
        self.assertEqual(self.client.get(self.url).status_code,409)

    def test_remounted_root_rejected(self):
        self.assertTrue(self.client.get('/api/maps/status').json()['ready'])
        moved=self.root.with_name(self.root.name+'-detached')
        self.root.rename(moved)
        self.root.mkdir()
        try:
            # Browser authentication fails closed when its SSD-backed key is gone.
            response = self.client.get('/api/maps/status')
            self.assertEqual(response.status_code, 503)
            self.assertIn('sign-in storage', response.json()['detail'])
            self.assertEqual(self.client.get(self.url).status_code,503)
            # Isolate the map handler from that earlier authentication failure:
            # the pinned root identity must still reject the replacement tree.
            with patch('offline_kit.web.BrowserSessions.key', return_value=b'k' * 32):
                response = self.client.get('/api/maps/status')
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.json()['ready'])
                self.assertEqual(self.client.get(self.url).status_code, 503)
        finally:
            self.root.rmdir();moved.rename(self.root)

    def test_parent_symlink_rejected(self):
        original=self.folder.with_name('original');self.folder.rename(original)
        self.folder.symlink_to(original,target_is_directory=True)
        self.assertEqual(self.client.get(self.url).status_code,404)

"""Failure/recovery checks against the same fixture used for manual M1 review."""
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parent / 'ui'))
try:
    from fastapi.testclient import TestClient
    from recovery_fixture import recovery_fixture
except ImportError:
    TestClient = None


@unittest.skipIf(TestClient is None, 'optional web dependencies unavailable')
class RecoveryFixtureTests(unittest.TestCase):
    def setUp(self):
        self.context = recovery_fixture()
        self.fixture = self.context.__enter__()
        self.addCleanup(self.context.__exit__, None, None, None)
        self.client = self.enterContext(TestClient(self.fixture.app, base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='}))
        self.headers = {'Origin': 'http://127.0.0.1',
                        'X-CSRF-Token': self.client.get('/api/session').json()['csrf_token']}

    def chat(self):
        return self.client.post('/api/chat', json={'prompt': 'recovery cabinet'}, headers=self.headers)

    def assert_restored(self):
        self.fixture.set_mode('ready')
        self.assertEqual(self.client.get('/api/health').json()['status'], 'ready')
        self.assertEqual(self.client.get('/api/search?q=recovery').json()['items'][0]['id'], 1)
        self.assertEqual(self.chat().status_code, 200)
        self.assertEqual(hashlib.sha256((self.fixture.root / self.fixture.source).read_bytes()).hexdigest(),
                         self.fixture.source_digest)

    def test_missing_model_is_distinct_from_missing_service_and_restores(self):
        self.fixture.set_mode('missing-model')
        state = self.client.get('/api/runtime').json()
        self.assertTrue(state['service_available'])
        self.assertFalse(state['model_available'])
        self.assertEqual(state['models'], [])
        self.assertEqual(self.chat().status_code, 503)
        self.assertEqual(self.fixture.answers, 0)
        self.assertEqual(self.client.get('/api/search?q=recovery').status_code, 200)
        self.assert_restored()

    def test_catalog_absence_fails_reads_and_preserves_source_and_history(self):
        cid = self.chat().json()['conversation_id']
        before = self.fixture.db.read_bytes()
        self.fixture.set_mode('missing-catalog')
        self.assertEqual(self.client.get('/api/health').json()['status'], 'catalog_missing')
        self.assertEqual(self.client.get('/api/runtime').json()['catalog_status'], 'missing')
        for path in ('/api/catalog', '/api/search?q=recovery', '/api/items/1/preview'):
            result = self.client.get(path)
            self.assertEqual(result.status_code, 503, path)
            self.assertEqual(result.headers['cache-control'], 'no-store')
        self.assertEqual(self.chat().status_code, 503)
        self.assertFalse(self.fixture.db.exists())
        self.assertEqual(self.client.get(f'/api/conversations/{cid}').status_code, 200)
        self.assert_restored()
        self.assertEqual(self.fixture.db.read_bytes(), before)

    def test_root_absence_fails_closed_and_restores_original_identity(self):
        original = self.fixture.root.stat()
        cid = self.chat().json()['conversation_id']
        self.fixture.set_mode('missing-ssd')
        response = self.client.get('/api/health')
        self.assertEqual(response.status_code, 503)
        self.assertIn('Local sign-in storage is unavailable', response.json()['detail'])
        self.assertNotIn('set-cookie', response.headers)
        for path in ('/api/runtime', '/api/settings', '/api/catalog', '/api/search?q=recovery',
                     '/api/items/1/preview', '/api/conversations', '/api/packs'):
            result = self.client.get(path)
            self.assertEqual(result.status_code, 503, path)
            self.assertEqual(result.headers['cache-control'], 'no-store')
        self.assertEqual(self.chat().status_code, 503)
        self.assertEqual(self.client.put('/api/settings', json={'display_name': 'blocked'},
                                        headers=self.headers).status_code, 503)
        self.assertEqual(self.client.delete('/api/memory', headers=self.headers).status_code, 503)
        self.assertFalse(self.fixture.root.exists())
        self.assert_restored()
        restored = self.fixture.root.stat()
        self.assertEqual((original.st_dev, original.st_ino), (restored.st_dev, restored.st_ino))
        self.assertEqual(self.client.get(f'/api/conversations/{cid}').status_code, 200)

    def test_mode_switches_restore_previous_fault_and_cleanup_hidden_root(self):
        with recovery_fixture() as fixture:
            parent = fixture.root.parent
            fixture.set_mode('missing-catalog')
            fixture.set_mode('missing-ssd')
            self.assertTrue((fixture.hidden_root / 'index/catalog.sqlite').is_file())
            fixture.set_mode('missing-model')
            self.assertTrue(fixture.db.is_file())
            with self.assertRaises(ValueError):
                fixture.set_mode('/Volumes/OFFLINE-KIT')
            fixture.set_mode('missing-ssd')
        self.assertFalse(parent.exists())


if __name__ == '__main__':
    unittest.main()

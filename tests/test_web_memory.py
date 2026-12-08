"""M6 chat and memory routes against a disposable SSD."""
import sys
import os
import json
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
try:
    from fastapi.testclient import TestClient
    from offline_kit.web import create_app
except ImportError:
    TestClient = None


@unittest.skipIf(TestClient is None, 'optional web dependencies unavailable')
class WebMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'kit'
        self.root.mkdir()
        self.client = TestClient(create_app(self.root, login_password='fixture-only',
            answer_responder=lambda prompt, model: ('local answer', ['knowledge/source.txt'])),
            base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        token = self.client.get('/api/session').json()['csrf_token']
        self.headers = {'Origin': 'http://127.0.0.1', 'X-CSRF-Token': token}

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def test_chat_retention_and_source_preservation(self):
        source = self.root / 'knowledge/source.txt'
        source.parent.mkdir()
        source.write_text('source remains')
        self.assertEqual(self.client.post('/api/chat', json={'prompt': 'hello'}).status_code, 403)
        response = self.client.post('/api/chat', json={'prompt': 'hello'}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        cid = response.json()['conversation_id']
        self.assertTrue(cid)
        self.assertEqual(len(self.client.get('/api/conversations').json()['items']), 1)
        self.assertEqual(len(self.client.get(f'/api/conversations/{cid}').json()['messages']), 2)
        self.assertEqual(self.client.delete('/api/memory', headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get('/api/conversations').json()['items'], [])
        self.assertEqual(source.read_text(), 'source remains')

    def test_private_reads_and_writes_require_current_launch_login(self):
        saved = self.client.post('/api/chat', json={'prompt': 'private fixture'}, headers=self.headers)
        cid = saved.json()['conversation_id']
        with TestClient(self.client.app, base_url='http://127.0.0.1') as separate:
            for path in ('/', '/api/session', '/api/conversations', f'/api/conversations/{cid}'):
                result = separate.get(path)
                self.assertEqual(result.status_code, 401)
                self.assertIn('Basic', result.headers['www-authenticate'])
                self.assertNotIn('private fixture', result.text)
            self.assertEqual(separate.delete('/api/memory', headers=self.headers).status_code, 401)
        with tempfile.TemporaryFile(mode='w+') as private_output:
            restarted_app = create_app(self.root, login_output_fd=os.dup(private_output.fileno()))
            with TestClient(restarted_app, base_url='http://127.0.0.1') as restarted:
                stale = self.client.headers['Authorization']
                self.assertEqual(restarted.get('/api/session', headers={'Authorization': stale}).status_code, 401)
                private_output.seek(0)
                restarted.auth = ('kit', private_output.read().strip())
                self.assertEqual(restarted.get(f'/api/conversations/{cid}').status_code, 200)
        self.assertEqual(self.client.get(f'/api/conversations/{cid}').status_code, 200)

    def test_session_only_and_settings_validation(self):
        self.assertEqual(self.client.get('/api/settings').json()['retention_days'], 90)
        self.assertEqual(self.client.put('/api/settings', json={'retention_days': 0}, headers=self.headers).status_code, 400)
        response = self.client.put('/api/settings', json={'auto_save': False}, headers=self.headers)
        self.assertFalse(response.json()['auto_save'])
        result = self.client.post('/api/chat', json={'prompt': 'hello'}, headers=self.headers).json()
        self.assertFalse(result['saved'])
        self.assertIsNone(result['conversation_id'])
        self.assertEqual(self.client.get('/api/conversations').json()['items'], [])
        self.assertTrue(self.client.post('/api/settings/reset', headers=self.headers).json()['auto_save'])

    def test_health_reports_actual_local_model_probe_and_storage(self):
        config = self.root / 'config'
        config.mkdir()
        (config / 'ai.json').write_text(json.dumps({'rag': {
            'ollama_host': '127.0.0.1:11435', 'default_model': 'fixture:1b'}}))
        client = TestClient(create_app(self.root, login_password='fixture-only', answer_responder=lambda *_: ('ok', []),
                                       model_probe=lambda model: model == 'fixture:1b'),
                            base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        try:
            status = client.get('/api/health').json()
            self.assertEqual(status['status'], 'catalog_missing')
            # A missing catalog must be reported before model readiness.
            (self.root / 'index').mkdir()
            import sqlite3
            sqlite3.connect(self.root / 'index/catalog.sqlite').close()
            status = client.get('/api/health').json()
            self.assertEqual(status['model'], 'fixture:1b')
            self.assertTrue(status['model_available'])
            self.assertGreater(status['free_bytes'], 0)
        finally:
            client.close()
        from scripts import index
        (self.root / 'knowledge').mkdir(exist_ok=True)
        (self.root / 'knowledge/fixture.txt').write_text('Synthetic readiness fixture')
        index.scan(root=self.root)
        missing_model = TestClient(create_app(self.root, login_password='fixture-only', model_probe=lambda _: False),
                                   base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        try:
            status = missing_model.get('/api/health').json()
            self.assertEqual(status['status'], 'ready')
            self.assertEqual(status['model'], 'fixture:1b')
            self.assertFalse(status['model_available'])
        finally:
            missing_model.close()


if __name__ == '__main__':
    unittest.main()

"""Local report projection, authorization and retention on synthetic workspaces."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.diagnostics import support_report
from offline_kit.runtime_context import packaged_route_allowed
try:
    from fastapi.testclient import TestClient
    from offline_kit.web import create_app
except ImportError:
    TestClient = None


class ProjectionTests(unittest.TestCase):
    def test_projection_excludes_private_health_fields_and_disabled_is_not_failure(self):
        raw = {'model': 'private/model', 'path': '/private/file', 'token': 'secret',
               'catalog_status': 'private message', 'free_bytes': 'secret@example.test'}
        result = support_report(raw, {'status': 'available', 'events': []}, packaged=True)
        text = json.dumps(result)
        for value in raw.values():
            self.assertNotIn(value, text)
        self.assertEqual(result['components']['model_service'], 'not_enabled')
        self.assertIsNone(result['workspace']['free_gb'])
        self.assertTrue(packaged_route_allowed('POST', '/api/diagnostics/report'))
        self.assertTrue(packaged_route_allowed('DELETE', '/api/diagnostics'))
        self.assertFalse(packaged_route_allowed('POST', '/api/diagnostics/upload'))


@unittest.skipIf(TestClient is None, 'optional web dependencies unavailable')
class ReportAPITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.app = create_app(self.root, login_password='fixture-only', model_list_probe=lambda: ['private/model'])
        self.client = TestClient(self.app, base_url='http://127.0.0.1',
                                 headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.headers = {'Origin': 'http://127.0.0.1',
                        'X-CSRF-Token': self.client.get('/api/session').json()['csrf_token']}

    def report(self):
        return self.client.post('/api/diagnostics/report', headers=self.headers)

    def test_partial_report_missing_catalog_no_network_and_no_private_content(self):
        with patch('socket.create_connection', side_effect=AssertionError('No external access')):
            response = self.report()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(response.json()['components']['catalog'], 'catalog_missing')
        self.assertEqual(response.json()['diagnostics']['events'][0]['code'], 'backend_started')
        for value in (str(self.root), 'private/model', 'fixture-only', self.headers['X-CSRF-Token']):
            self.assertNotIn(value, response.text)

    def test_requires_authentication_origin_and_csrf(self):
        for method, path in [('post','/api/diagnostics/report'),('delete','/api/diagnostics')]:
            request = getattr(self.client, method)
            self.assertEqual(request(path).status_code, 403)
            self.assertEqual(request(path, headers={**self.headers,'Origin':'https://example.invalid'}).status_code, 403)
            self.assertEqual(request(path, headers={**self.headers,'Authorization':'Basic invalid'}).status_code, 401)

    def test_retention_change_and_clear_preserve_other_data(self):
        store = self.app.state.diagnostics
        store.clear()
        store.now = lambda: datetime.now(timezone.utc) - timedelta(days=3)
        store.record('index_completed', duration_ms=42)
        store.now = lambda: datetime.now(timezone.utc)
        self.assertEqual(len(self.report().json()['diagnostics']['events']), 1)
        self.client.put('/api/settings', headers=self.headers, json={'retention_days':1})
        self.assertEqual(self.report().json()['diagnostics']['events'], [])
        source = self.root / 'private.txt'
        source.write_text('private content')
        store.record('index_failed')
        self.client.delete('/api/memory', headers=self.headers)
        self.assertTrue(self.report().json()['diagnostics']['events'])
        self.assertEqual(self.client.delete('/api/diagnostics', headers=self.headers).status_code, 200)
        self.assertEqual(self.report().json()['diagnostics']['events'], [])
        self.assertEqual(source.read_text(), 'private content')

    def test_unavailable_store_does_not_break_report_or_settings(self):
        with patch.object(self.app.state.diagnostics, '_directory', side_effect=OSError('secret path')):
            response = self.report()
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['diagnostics']['status'], 'unavailable')
            self.assertNotIn('secret path', response.text)
            self.assertEqual(self.client.delete('/api/diagnostics', headers=self.headers).status_code, 503)
            self.assertEqual(self.client.get('/api/settings').status_code, 200)

    def test_index_completion_has_safe_event_before_it_is_published(self):
        app = create_app(self.root, login_password='fixture-only', model_list_probe=lambda: [],
                         job_runner=lambda *_: True)
        with TestClient(app, base_url='http://127.0.0.1', headers=self.client.headers) as client:
            headers = {**self.headers, 'X-CSRF-Token':client.get('/api/session').json()['csrf_token']}
            response = client.post('/api/jobs/index', headers=headers, json={'confirm':True})
            self.assertEqual(response.status_code, 202)
            for _ in range(100):
                job = client.get('/api/jobs/' + response.json()['id']).json()
                if job['state'] == 'completed':
                    break
                time.sleep(.01)
            self.assertEqual(job['state'], 'completed')
            # Confirm the job persisted the event before the report reads diagnostics.
            stored = json.loads((self.root / 'runtime/ui/diagnostics/events.json').read_text())
            event = next(row for row in stored if row['code'] == 'index_completed')
            report = client.post('/api/diagnostics/report', headers=headers)
            self.assertEqual(report.status_code, 200)
            events = report.json()['diagnostics']['events']
            self.assertIn(event, events)
            self.assertGreaterEqual(event['duration_ms'], 0)
            self.assertNotIn(response.json()['id'], json.dumps(events))


if __name__ == '__main__':
    unittest.main()

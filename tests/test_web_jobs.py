"""M6 job API checks against a disposable SSD root; no network or downloads."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
try:
    from fastapi.testclient import TestClient
    from offline_kit.web import create_app
except ImportError:
    TestClient = None


@unittest.skipIf(TestClient is None, 'optional web dependencies missing')
class WebJobTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'kit'
        (self.root / 'config').mkdir(parents=True)
        (self.root / 'index').mkdir()
        self.root.joinpath('config/library-packs.json').write_text(json.dumps({
            'schema_version': 2,
            'packs': [{'id': 'small', 'description': 'Synthetic small pack'}],
            'sources': [{'id': 'fixture', 'pack': 'small', 'connector': 'direct_https',
                'source_url': 'https://example.invalid/fixture.txt',
                'destination': 'knowledge/fixture.txt', 'format': 'txt',
                'max_bytes': 1000, 'estimated_bytes': 500, 'refresh_days': 30,
                'license': 'CC0'}]}))
        self.started = threading.Event()
        self.release = threading.Event()
        self.calls = []
        self.runner_fails = False
        self.runner_raises = False
        def runner(kind, args, cancel, progress):
            self.calls.append((kind, args))
            self.started.set()
            self.release.wait(2)
            if cancel.is_set():
                return False
            if self.runner_raises:
                raise RuntimeError('synthetic job failure')
            if self.runner_fails:
                return False
            progress(1)
            return True
        self.client = TestClient(create_app(self.root, login_password='fixture-only', job_runner=runner), base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        self.headers = {'origin': 'http://127.0.0.1',
                        'x-csrf-token': self.client.get('/api/session').json()['csrf_token']}

    def tearDown(self):
        self.release.set()
        self.client.close()
        self.tmp.cleanup()

    def wait_state(self, job_id, expected):
        for _ in range(50):
            result = self.client.get(f'/api/jobs/{job_id}').json()
            if result['state'] == expected:
                return result
            time.sleep(.01)
        self.fail(f'job did not reach {expected}')

    def test_packs_are_read_only_and_show_provenance(self):
        response = self.client.get('/api/packs')
        self.assertEqual(response.status_code, 200)
        pack = response.json()['packs'][0]
        self.assertEqual(pack['max_bytes'], 1000)
        self.assertEqual(pack['assets'][0]['license'], 'CC0')
        self.assertEqual(pack['assets'][0]['status'], 'PLANNED')
        self.assertFalse((self.root / 'index/library-state.json').exists())
        self.assertEqual(self.calls, [])

    def test_packs_show_recorded_download_details(self):
        self.root.joinpath('index/library-state.json').write_text(json.dumps({'assets': {
            'fixture': {'download_status': 'VERIFIED', 'bytes': 321,
                        'retrieved_at': 1794538843.0}}}))
        asset = self.client.get('/api/packs').json()['packs'][0]['assets'][0]
        self.assertEqual(asset['destination'], 'knowledge/fixture.txt')
        self.assertEqual(asset['downloaded_bytes'], 321)
        self.assertEqual(asset['downloaded_at'], 1794538843.0)

    def test_download_requires_csrf_origin_confirmation_and_budget(self):
        route = '/api/jobs/download'
        body = {'pack': 'small', 'confirm': True}
        self.assertEqual(self.client.post(route, json=body).status_code, 403)
        self.assertEqual(self.client.post(route, json=body,
            headers={**self.headers, 'origin': 'https://evil.invalid'}).status_code, 403)
        self.assertEqual(self.client.post(route, json={'pack': 'small'}, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post(route, json={**body, 'max_bytes': 999}, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.post(route, json={'pack': 'other', 'confirm': True}, headers=self.headers).status_code, 400)
        self.assertEqual(self.calls, [])
        response = self.client.post(route, json=body, headers=self.headers)
        self.assertEqual(response.status_code, 202)
        self.assertTrue(self.started.wait(1))
        self.assertEqual(self.client.post(route, json=body, headers=self.headers).status_code, 409)
        self.release.set()
        result = self.wait_state(response.json()['id'], 'completed')
        self.assertEqual(result['progress'], 100)
        self.assertEqual(self.calls[0][1]['max_bytes'], 1000)

    def test_cancel_and_mount_change(self):
        self.assertEqual(self.client.post('/api/jobs/index', json={}, headers=self.headers).status_code, 400)
        self.assertEqual(self.calls, [])
        response = self.client.post('/api/jobs/index', json={'confirm': True}, headers=self.headers)
        self.assertEqual(response.status_code, 202)
        self.assertTrue(self.started.wait(1))
        job_id = response.json()['id']
        self.assertEqual(self.client.post(f'/api/jobs/{job_id}/cancel').status_code, 403)
        self.assertEqual(self.client.post(f'/api/jobs/{job_id}/cancel', headers=self.headers).status_code, 200)
        self.release.set()
        result = self.wait_state(job_id, 'cancelled')
        self.assertLess(result['progress'], 100)
        self.root.rename(Path(self.tmp.name) / 'old-kit')
        self.root.mkdir()
        self.assertEqual(self.client.get('/api/packs').status_code, 503)
        self.assertEqual(self.client.post('/api/jobs/index', json={'confirm': True}, headers=self.headers).status_code, 503)

    def test_failed_jobs_report_failure_without_changing_sources(self):
        source = self.root / 'knowledge/source.txt'
        source.parent.mkdir()
        source.write_text('untouched fixture')
        self.runner_fails = True
        self.release.set()
        response = self.client.post('/api/jobs/index', json={'confirm': True}, headers=self.headers)
        self.assertEqual(response.status_code, 202)
        result = self.wait_state(response.json()['id'], 'failed')
        self.assertIn('retry', result['error'])
        self.assertEqual(source.read_text(), 'untouched fixture')
        self.runner_fails = False
        self.runner_raises = True
        response = self.client.post('/api/jobs/index', json={'confirm': True}, headers=self.headers)
        self.assertEqual(response.status_code, 202)
        result = self.wait_state(response.json()['id'], 'failed')
        self.assertIn('drive', result['error'])
        self.assertEqual(source.read_text(), 'untouched fixture')

    def test_reviewed_plan_is_saved_and_worker_never_rereads_catalog(self):
        pack = self.client.get('/api/packs').json()['packs'][0]
        response = self.client.post('/api/jobs/download', json={'pack':'small','confirm':True,'plan_id':pack['plan_id']}, headers=self.headers)
        self.assertEqual(response.status_code,202)
        self.assertTrue(self.started.wait(1))
        plan_id=response.json()['plan_id']
        self.assertEqual(self.calls[0][1]['plan_id'],plan_id)
        saved=self.client.get('/api/content/plans/'+plan_id).json()
        path=self.root/'config/library-packs.json'
        changed=json.loads(path.read_text());changed['sources'][0]['source_url']='https://example.invalid/changed'
        path.write_text(json.dumps(changed))
        self.assertEqual(self.client.get('/api/content/plans/'+plan_id).json(),saved)
        self.assertEqual(saved['assets'][0]['asset']['download_url'],'https://example.invalid/fixture.txt')
        self.release.set();self.wait_state(response.json()['id'],'completed')

    def test_stale_review_is_rejected_before_any_plan_is_saved(self):
        pack=self.client.get('/api/packs').json()['packs'][0]
        path=self.root/'config/library-packs.json'
        changed=json.loads(path.read_text());changed['sources'][0]['license']='Changed fixture license'
        path.write_text(json.dumps(changed))
        response=self.client.post('/api/jobs/download', json={'pack':'small','confirm':True,'plan_id':pack['plan_id']}, headers=self.headers)
        self.assertEqual(response.status_code,409)
        self.assertEqual(self.calls,[])
        self.assertFalse((self.root/'runtime/content').exists())

    def test_repeated_index_request_reuses_running_job(self):
        first = self.client.post('/api/jobs/index', json={'confirm':True}, headers=self.headers)
        self.assertEqual(first.status_code,202)
        self.assertTrue(self.started.wait(1))
        second = self.client.post('/api/jobs/index', json={'confirm':True}, headers=self.headers)
        self.assertEqual(second.status_code,202)
        self.assertEqual(first.json()['id'],second.json()['id'])
        self.assertEqual(len(self.calls),1)
        self.release.set()
        self.wait_state(first.json()['id'],'completed')


if __name__ == '__main__':
    unittest.main()

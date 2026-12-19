"""Launcher browser auth is isolated from durable CLI credentials."""
from concurrent.futures import ThreadPoolExecutor
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from offline_kit.launcher_sessions import LauncherSessions, SESSION_SECONDS


class LauncherSessionsTests(unittest.TestCase):
    def setUp(self):
        self.now = [100.0]
        self.sessions = LauncherSessions(43123, reader_port=43124, clock=lambda:self.now[0])
        app = FastAPI()
        @app.get('/api/data')
        def data(): return {'private':'fixture'}
        self.sessions.install(app)
        self.client = TestClient(app, base_url=self.sessions.origin)
        self.addCleanup(self.client.close)

    def exchange(self, token, **headers):
        return self.client.post('/launcher/exchange', json={'token':token},
                                headers={'origin':self.sessions.origin, **headers})

    def token(self):
        return self.sessions.handoff().split('#')[1]

    def test_one_time_exchange_and_explicit_authorization(self):
        self.assertEqual(self.client.get('/api/data').status_code,401)
        token = self.token()
        response = self.exchange(token)
        self.assertEqual(response.status_code,200)
        self.assertNotIn('set-cookie', response.headers)
        authorization = {'Authorization': 'Bearer ' + response.json()['session_token']}
        self.assertEqual(self.client.get('/api/data').status_code, 401)
        self.assertEqual(self.client.get('/api/data', headers=authorization).json(), {'private': 'fixture'})
        self.assertEqual(self.exchange(token).status_code,401)
        self.assertEqual(response.headers['cache-control'],'no-store')
        self.assertEqual(response.headers['referrer-policy'],'no-referrer')
        self.assertNotIn('www-authenticate',response.headers)

    def test_new_exchange_revokes_restored_older_credentials(self):
        older = self.sessions.consume(self.token())
        pending = self.token()
        self.assertTrue(self.sessions.valid(older))  # Creating a handoff alone is not logout.
        current = self.sessions.consume(pending)
        self.assertFalse(self.sessions.valid(older))
        self.assertTrue(self.sessions.valid(current))
        self.assertEqual(self.client.get('/api/data', headers={'Authorization':'Bearer '+older}).status_code, 401)

    def test_logout_revokes_credentials_and_pending_handoffs_then_allows_reopen(self):
        session = self.sessions.consume(self.token())
        pending = self.token()
        response = self.client.post('/api/launcher/logout', headers={
            'Origin':self.sessions.origin, 'Authorization':'Bearer '+session})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'revoked':True, 'scope':'all-browser-sessions'})
        self.assertFalse(self.sessions.valid(session))
        self.assertIsNone(self.sessions.consume(pending))
        self.assertFalse(self.sessions.closed)
        self.assertEqual(self.client.get('/api/data', headers={'Authorization':'Bearer '+session}).status_code, 401)
        replacement = self.sessions.consume(self.token())
        self.assertTrue(self.sessions.valid(replacement))
        # A delayed request from the old page must not revoke a new handoff.
        response = self.client.post('/api/launcher/logout', headers={
            'Origin':self.sessions.origin, 'Authorization':'Bearer '+session})
        self.assertEqual(response.status_code, 401)
        self.assertTrue(self.sessions.valid(replacement))
        self.assertEqual(self.client.get('/launcher/signed-out').status_code, 200)

    def test_logout_rejects_missing_origin_bad_token_and_safe_methods(self):
        session = self.sessions.consume(self.token())
        for method, headers in (
            ('POST', {'Authorization':'Bearer '+session}),
            ('POST', {'Origin':'https://outside.invalid','Authorization':'Bearer '+session}),
            ('POST', {'Origin':self.sessions.origin}),
            ('GET', {'Origin':self.sessions.origin,'Authorization':'Bearer '+session}),
        ):
            with self.subTest(method=method, headers_present=list(headers)):
                response = self.client.request(method, '/api/launcher/logout', headers=headers)
                self.assertIn(response.status_code, (401,403,405))
                self.assertTrue(self.sessions.valid(session))

    def test_expiry_latest_handoff_and_shutdown(self):
        old = self.token(); token = self.token()
        self.assertIsNone(self.sessions.consume(old))
        self.now[0] += 30
        self.assertIsNone(self.sessions.consume(token))
        session = self.sessions.consume(self.token())
        self.assertTrue(self.sessions.valid(session))
        self.now[0] += SESSION_SECONDS
        self.assertFalse(self.sessions.valid(session))
        session = self.sessions.consume(self.token())
        self.sessions.close()
        self.assertFalse(self.sessions.valid(session))
        self.assertEqual(self.client.get('/launcher/bootstrap').status_code,503)

    def test_cross_origin_host_and_missing_origin_rejected(self):
        token = self.token()
        self.assertEqual(self.exchange(token,origin='https://outside.invalid').status_code,403)
        self.assertEqual(self.exchange(token,host='localhost:43123').status_code,403)
        self.assertEqual(self.exchange(token,**{'sec-fetch-site':'cross-site'}).status_code,403)
        self.assertEqual(self.client.post('/launcher/exchange',json={'token':token}).status_code,403)
        self.assertEqual(self.exchange(token).status_code,200)
        self.assertEqual(self.client.get('/api/data',headers={'origin':'http://127.0.0.1:43124'}).status_code,403)

    def test_instance_token_isolation(self):
        other = LauncherSessions(43124)
        token = self.token()
        self.assertIsNone(other.consume(token))
        session = self.sessions.consume(token)
        self.assertFalse(other.valid(session))
        self.assertNotIn(token,repr(self.sessions._bootstrap))
        self.assertNotIn(session,repr(self.sessions._sessions))

    def test_bootstrap_fragment_removed_before_exchange_and_no_assets(self):
        response = self.client.get('/launcher/bootstrap')
        self.assertEqual(response.status_code,200)
        self.assertLess(response.text.index('history.replaceState'),response.text.index('fetch('))
        self.assertIn('sessionStorage.setItem', response.text)
        self.assertIn("default-src 'none'",response.headers['content-security-policy'])
        self.assertIn("frame-ancestors 'none'",response.headers['content-security-policy'])
        self.assertNotIn('https://',response.text)
        self.assertNotIn('set-cookie',response.headers)
        self.assertNotIn('private',response.text)

    def test_static_shell_and_renderer_do_not_open_api_on_alternate_host(self):
        @self.client.app.get('/')
        def shell(): return {'static': 'shell'}
        @self.client.app.get('/assets/test.js')
        def asset(): return {'static': 'asset'}
        @self.client.app.get('/reader')
        def reader(): return {'static': 'renderer'}

        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get('/assets/test.js').status_code, 200)
        renderer = self.sessions.reader_origin
        self.assertEqual(self.client.get(renderer + '/reader').status_code, 200)
        self.assertEqual(self.client.get(renderer + '/api/data').status_code, 403)
        self.assertEqual(self.client.get(renderer + '/').status_code, 403)
        self.assertEqual(self.client.get('/reader').status_code, 403)
        self.assertEqual(self.client.get('/reader', headers={'host': self.sessions.reader_host}).status_code, 403)
        self.assertEqual(self.client.get(renderer + '/api/data', headers={'host': self.sessions.host}).status_code, 403)

    def test_atomic_consumption_and_malformed_requests(self):
        token = self.token()
        with ThreadPoolExecutor(max_workers=8) as pool:
            values = list(pool.map(self.sessions.consume,[token]*16))
        self.assertEqual(sum(value is not None for value in values),1)
        for body in ({'token':[]}, {'token':{}}, [], None, {'token':'a'*2000}):
            response = self.client.post('/launcher/exchange',json=body,headers={'origin':self.sessions.origin})
            self.assertEqual(response.status_code,401)

    def test_disconnected_context_invalidates_bootstrap(self):
        class Missing:
            def check_workspace(self):raise OSError('missing')
        self.client.app.state.runtime_context = Missing()
        self.assertEqual(self.client.get('/launcher/bootstrap').status_code,503)
        self.assertTrue(self.sessions.closed)


if __name__ == '__main__': unittest.main()

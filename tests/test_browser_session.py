"""Local browser authentication against disposable roots; no HTTP client dependency."""
import asyncio
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.browser_session import BrowserLogin, SESSION_SECONDS
try:
    from fastapi import FastAPI
    from offline_kit.web import protect_browser, create_app
except ImportError:
    FastAPI = None


async def request(app, headers=None, path='/private', method='GET', body=b'', response_body=False):
    messages = []
    sent_body = False
    async def receive():
        nonlocal sent_body
        if not sent_body:
            sent_body = True
            return {'type': 'http.request', 'body': body, 'more_body': False}
        await asyncio.Event().wait()
    async def send(message):
        messages.append(message)
    await app({'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
               'method': method, 'scheme': 'http', 'path': path, 'raw_path': path.encode(),
               'query_string': b'', 'root_path': '', 'server': ('127.0.0.1', 8011),
               'client': ('127.0.0.1', 12345),
               'headers': [(k.encode(), v.encode()) for k, v in
                           {'host': '127.0.0.1:8011', **(headers or {})}.items()]}, receive, send)
    start = next(message for message in messages if message['type'] == 'http.response.start')
    if response_body:
        return json.loads(b''.join(message.get('body', b'') for message in messages
                                   if message['type'] == 'http.response.body'))
    return start['status'], {k.decode(): v.decode() for k, v in start['headers']}


@unittest.skipIf(FastAPI is None, 'optional web dependencies are not installed')
class BrowserSessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.app = self.application('first-password')
        self.basic = {'authorization': 'Basic ' + base64.b64encode(b'kit:first-password').decode()}

    def application(self, password):
        app = FastAPI()
        protect_browser(app, password, root=self.root)
        @app.get('/private')
        def private():
            return {'private': True}
        return app

    def call(self, app=None, **kwargs):
        return asyncio.run(request(app or self.app, **kwargs))

    def test_basic_auth_issues_no_cookie_and_uses_no_ssd_storage(self):
        status, headers = self.call(headers=self.basic)
        self.assertEqual(status, 200)
        self.assertNotIn('set-cookie', headers)
        self.assertFalse((self.root / 'runtime').exists())
        for headers in ({}, {'authorization': 'Basic wrong'}, {'cookie': 'offlink_session=retired'}):
            status, response = self.call(headers=headers)
            self.assertEqual(status, 401)
            self.assertIn('www-authenticate', response)
            self.assertNotIn('set-cookie', response)

    def test_direct_local_browser_access(self):
        app = create_app(self.root, cli_reader_ports=(8011, 8012))
        static = self.root / 'frontend/dist'
        static.mkdir(parents=True)
        (static / 'index.html').write_text('<html>Offline Kit</html>')
        direct = {'sec-fetch-site': 'none', 'sec-fetch-mode': 'navigate', 'sec-fetch-dest': 'document'}
        for _ in range(2):
            status, headers = self.call(app, path='/', headers=direct)
            self.assertEqual(status, 200)
            self.assertNotIn('www-authenticate', headers)
        self.assertEqual(self.call(app, path='/api/session', headers={'sec-fetch-site': 'same-origin'})[0], 200)
        for headers in (direct, {}, {'sec-fetch-site': 'cross-site'}, {'sec-fetch-site': 'same-site'},
                        {'sec-fetch-site': 'same-origin', 'origin': 'http://localhost:8888'}):
            self.assertEqual(self.call(app, path='/api/session', headers=headers)[0], 403)

    def test_login_has_absolute_expiry(self):
        now = [0.0]
        login = BrowserLogin('first-password', clock=lambda: now[0])
        now[0] += SESSION_SECONDS - 1
        self.assertTrue(login.valid(self.basic['authorization']))
        now[0] += 1
        self.assertFalse(login.valid(self.basic['authorization']))

    def test_restart_requires_new_password(self):
        restarted = self.application('new-password')
        self.assertEqual(self.call(restarted, headers=self.basic)[0], 401)

    def test_cross_origin_requests_rejected_with_credentials(self):
        for extra in ({'sec-fetch-site': 'cross-site'}, {'sec-fetch-site': 'same-site'},
                      {'origin': 'http://127.0.0.1:8012'}):
            status, headers = self.call(headers={**self.basic, **extra})
            self.assertEqual(status, 403)
            self.assertNotIn('set-cookie', headers)

    def test_revoke_requires_csrf_and_prevents_further_requests(self):
        app = create_app(self.root, login_password='first-password')
        headers = {**self.basic, 'origin': 'http://127.0.0.1:8011'}
        revoke = {'method': 'POST', 'path': '/api/session/revoke', 'headers': headers}
        self.assertEqual(self.call(app, **revoke)[0], 403)
        session = self.call(app, path='/api/session', headers=headers, response_body=True)
        headers['x-csrf-token'] = session['csrf_token']
        self.assertEqual(self.call(app, **revoke, response_body=True)['status'], 'revoked')
        self.assertEqual(self.call(app, path='/api/session', headers=headers)[0], 403)

    def test_real_api_retains_mount_and_host_checks(self):
        app = create_app(self.root, login_password='first-password')
        self.assertEqual(self.call(app, path='/api/session', headers=self.basic)[0], 200)
        self.assertEqual(self.call(app, path='/api/session', headers={**self.basic, 'host': 'other.invalid'})[0], 400)
        original = self.root.with_name(self.root.name + '-original')
        self.root.rename(original)
        self.root.mkdir()
        try:
            self.assertEqual(self.call(app, path='/api/session', headers=self.basic)[0], 503)
        finally:
            self.root.rmdir()
            original.rename(self.root)

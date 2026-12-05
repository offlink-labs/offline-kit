"""Local browser authentication against disposable roots; no HTTP client dependency."""
import asyncio
import base64
from http.cookies import SimpleCookie
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.browser_session import BrowserSessions, COOKIE_NAME, SESSION_SECONDS, SessionStorageError
try:
    from fastapi import FastAPI
    from offline_kit.web import protect_browser, create_app
except ImportError:
    FastAPI = None


async def request(app, headers=None, path='/private', method='GET', body=b''):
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

    def login(self):
        status, headers = self.call(headers=self.basic)
        self.assertEqual(status, 200)
        cookie = SimpleCookie(headers['set-cookie'])[COOKIE_NAME]
        return cookie.value, cookie

    def test_unauthenticated_and_wrong_password_require_login(self):
        for headers in ({}, {'authorization': 'Basic wrong'}):
            status, response = self.call(headers=headers)
            self.assertEqual(status, 401)
            self.assertIn('www-authenticate', response)
            self.assertNotIn('set-cookie', response)
        self.assertFalse((self.root / 'runtime').exists())

    def test_cookie_survives_restart_and_stale_basic_header(self):
        token, cookie = self.login()
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'strict')
        self.assertEqual(int(cookie['max-age']), SESSION_SECONDS)
        self.assertEqual(cookie['path'], '/')
        self.assertFalse(cookie['domain'])
        restarted = self.application('different-password')
        for headers in ({'cookie': f'{COOKIE_NAME}={token}'},
                        {**self.basic, 'cookie': f'{COOKIE_NAME}={token}'}):
            status, response = self.call(restarted, headers=headers)
            self.assertEqual(status, 200)
            self.assertNotIn('www-authenticate', response)
            self.assertIn('set-cookie', response)
        self.assertEqual(self.call(restarted, headers=self.basic)[0], 401)

    def test_active_session_is_renewed(self):
        with patch('offline_kit.browser_session.time.time', return_value=2_000_000_000):
            token, _ = self.login()
        with patch('offline_kit.browser_session.time.time', return_value=2_000_086_400):
            status, headers = self.call(headers={'cookie': f'{COOKIE_NAME}={token}'})
        self.assertEqual(status, 200)
        renewed = SimpleCookie(headers['set-cookie'])[COOKIE_NAME].value
        self.assertEqual(int(renewed.split('.')[0]), 2_000_086_400 + SESSION_SECONDS)

    def test_tampered_malformed_and_expired_cookies_are_rejected(self):
        token, _ = self.login()
        signer = BrowserSessions(self.root)
        with patch('offline_kit.browser_session.time.time', return_value=1):
            expired = signer.issue(signer.key())
        for value in (token + 'x', 'invalid', '1.a.bad', expired, 'x' * 200):
            self.assertEqual(self.call(headers={'cookie': f'{COOKIE_NAME}={value}'})[0], 401)

    def test_cross_site_requests_are_rejected_even_with_credentials(self):
        token, _ = self.login()
        for extra in ({'sec-fetch-site': 'cross-site'}, {'origin': 'http://evil.invalid'}):
            status, headers = self.call(headers={**self.basic, 'cookie': f'{COOKIE_NAME}={token}', **extra})
            self.assertEqual(status, 403)
            self.assertNotIn('set-cookie', headers)

    def test_key_is_private_persistent_and_revocable(self):
        token, _ = self.login()
        path = self.root / 'runtime/browser-auth/session.key'
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.read_bytes(), BrowserSessions(self.root).key())
        path.unlink()
        self.assertEqual(self.call(headers={'cookie': f'{COOKIE_NAME}={token}'})[0], 401)

    def test_wrong_volume_with_recycled_device_and_inode_cannot_create_key(self):
        signer = BrowserSessions(self.root)
        device, inode = signer.identity[:2]
        signer.identity = (device, inode, bytes.fromhex('01' * 16))
        replacement = (device, inode, bytes.fromhex('02' * 16))
        with patch('offline_kit.browser_session.directory_identity', return_value=replacement):
            with self.assertRaises(SessionStorageError):
                signer.key()
        self.assertFalse((self.root / 'runtime/browser-auth/session.key').exists())

    def test_corrupt_or_world_readable_key_fails_closed(self):
        self.login()
        path = self.root / 'runtime/browser-auth/session.key'
        path.chmod(0o644)
        self.assertEqual(self.call(headers=self.basic)[0], 503)
        path.chmod(0o600)
        path.write_bytes(b'corrupt')
        self.assertEqual(self.call(headers=self.basic)[0], 503)

    def test_symlink_directory_and_key_are_refused(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (self.root / 'runtime').symlink_to(outside, target_is_directory=True)
        self.assertEqual(self.call(headers=self.basic)[0], 503)
        self.assertEqual(list(outside.iterdir()), [])
        (self.root / 'runtime').unlink()
        self.login()
        path = self.root / 'runtime/browser-auth/session.key'
        path.unlink()
        path.symlink_to(outside / 'key')
        self.assertEqual(self.call(headers=self.basic)[0], 503)
        self.assertFalse((outside / 'key').exists())

    def test_changed_root_is_refused(self):
        signer = BrowserSessions(self.root)
        signer.identity = (-1, -1)
        with self.assertRaises(SessionStorageError):
            signer.key()

    def test_cookie_auth_preserves_real_api_csrf_and_host_checks(self):
        token, _ = self.login()
        app = create_app(self.root, login_password='changed')
        cookie = {'cookie': f'{COOKIE_NAME}={token}'}
        self.assertEqual(self.call(app, path='/api/session', headers=cookie)[0], 200)
        self.assertEqual(self.call(app, path='/api/items/1/locate', method='POST', body=b'{"confirm":true}',
                                   headers={**cookie, 'origin': 'http://127.0.0.1:8011', 'content-type': 'application/json'})[0], 403)
        self.assertEqual(self.call(app, path='/api/session',
                                   headers={**cookie, 'host': 'evil.invalid'})[0], 400)

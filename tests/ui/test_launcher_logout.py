"""Packaged browser logout regression with disposable state and local fixtures.

Run after the tracked frontend build with the provisioned Playwright interpreter.
This does not qualify physical media, signed desktop launch or production keys.
"""
from pathlib import Path
import socket
import shutil
import sys
import tempfile
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from offline_kit.runtime_context import RuntimeContext
from offline_kit.launcher_sessions import LauncherSessions
from offline_kit.web import create_app
import uvicorn
from playwright.sync_api import sync_playwright, expect


class LauncherLogoutBrowserTests(unittest.TestCase):
    def test_logout_failure_retry_and_restored_credential_rejection(self):
        with tempfile.TemporaryDirectory(prefix='launcher-logout-') as temporary:
            base = Path(temporary).resolve()
            workspace = base / 'workspace'
            workspace.mkdir()
            (workspace / 'knowledge').mkdir()
            runtime = RuntimeContext(ROOT, workspace, base / 'host', ROOT / 'frontend/dist', require_mount=False)
            listener = socket.socket()
            listener.bind(('127.0.0.1', 0))
            sessions = LauncherSessions(listener.getsockname()[1])
            app = create_app(runtime_context=runtime, launcher_sessions=sessions,
                             app_paths={}, launcher=lambda *_: None, revealer=lambda *_: None,
                             model_probe=lambda _: True)
            server = uvicorn.Server(uvicorn.Config(app, log_level='critical', access_log=False))
            thread = threading.Thread(target=lambda: server.run(sockets=[listener]), daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 15
                while not server.started:
                    if not thread.is_alive() or time.monotonic() > deadline:
                        self.fail('Fixture server startup failed')
                    time.sleep(.05)
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(headless=True, **({'executable_path':shutil.which('google-chrome')} if shutil.which('google-chrome') else {}))
                    try:
                        context = browser.new_context()
                        external = []
                        def local_only(route):
                            if route.request.url.startswith(sessions.origin + '/'):
                                route.continue_()
                            else:
                                external.append(True)
                                route.abort()
                        context.route('**/*', local_only)
                        page = context.new_page()
                        def handoff():
                            page.goto(sessions.handoff())
                            page.wait_for_url(sessions.origin + '/')
                            page.wait_for_function("sessionStorage.getItem('offlink.launcher.session')!==null")
                            return page.evaluate("sessionStorage.getItem('offlink.launcher.session')")
                        old = handoff()
                        current = handoff()
                        self.assertFalse(sessions.valid(old))
                        self.assertTrue(sessions.valid(current))
                        # A restored old tab cannot read the workspace after replacement.
                        restored = context.new_page()
                        restored.goto(sessions.origin)
                        restored.evaluate("token=>sessionStorage.setItem('offlink.launcher.session',token)", old)
                        status = restored.evaluate("async()=> (await fetch('/api/session',{headers:{Authorization:'Bearer '+sessionStorage.getItem('offlink.launcher.session')}})).status")
                        self.assertEqual(status, 401)
                        restored.close()
                        page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Settings', exact=True).click()
                        button = page.get_by_role('button', name='Sign out', exact=True)
                        button.click()
                        page.get_by_role('dialog').get_by_role('button', name='Cancel', exact=True).click()
                        self.assertTrue(sessions.valid(current))
                        # Server failure must preserve the token and allow a retry.
                        page.route('**/api/launcher/logout', lambda route: route.fulfill(status=503, json={'detail':'fixture unavailable'}))
                        button.click()
                        page.get_by_role('dialog').get_by_role('button', name='Sign out', exact=True).click()
                        expect(page.get_by_role('region', name='Settings', exact=True).get_by_role('alert')).to_contain_text('Sign out could not be confirmed')
                        self.assertEqual(page.evaluate("sessionStorage.getItem('offlink.launcher.session')"), current)
                        self.assertTrue(sessions.valid(current))
                        page.unroute('**/api/launcher/logout')
                        pending = sessions.handoff().split('#')[1]
                        button.click()
                        page.get_by_role('dialog').get_by_role('button', name='Sign out', exact=True).click()
                        page.wait_for_url(sessions.origin + '/launcher/signed-out')
                        expect(page.get_by_role('heading', name='Signed out', exact=True)).to_be_visible()
                        self.assertIsNone(page.evaluate("sessionStorage.getItem('offlink.launcher.session')"))
                        self.assertFalse(sessions.valid(current))
                        self.assertIsNone(sessions.consume(pending))
                        status = context.request.get(sessions.origin + '/api/session', headers={'Authorization':'Bearer '+current}).status
                        self.assertEqual(status, 401)
                        replacement = handoff()
                        self.assertTrue(sessions.valid(replacement))
                        # A fresh same-tab handoff racing the logout response survives.
                        page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Settings', exact=True).click()
                        newer = []
                        def replace_during_response(route):
                            response = route.fetch()
                            self.assertEqual(response.status, 200)
                            token = sessions.consume(sessions.handoff().split('#')[1])
                            newer.append(token)
                            page.evaluate("token=>sessionStorage.setItem('offlink.launcher.session',token)", token)
                            route.fulfill(response=response)
                        page.route('**/api/launcher/logout', replace_during_response)
                        page.get_by_role('button', name='Sign out', exact=True).click()
                        page.get_by_role('dialog').get_by_role('button', name='Sign out', exact=True).click()
                        expect(page.get_by_role('button', name='Sign out', exact=True)).to_be_enabled()
                        self.assertEqual(len(newer), 1)
                        self.assertEqual(page.evaluate("sessionStorage.getItem('offlink.launcher.session')"), newer[0])
                        self.assertTrue(sessions.valid(newer[0]))
                        self.assertNotIn('/launcher/signed-out', page.url)
                        # Storage may become unavailable after the server has revoked
                        # access. Still leave the workspace instead of treating a
                        # failed read as a newer credential.
                        page.unroute('**/api/launcher/logout')
                        blocked_storage_token = handoff()
                        page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Settings', exact=True).click()
                        def block_storage_after_revocation(route):
                            response = route.fetch()
                            self.assertEqual(response.status, 200)
                            page.evaluate("""() => {
                                Storage.prototype.getItem = () => { throw new DOMException('Fixture blocked', 'SecurityError'); };
                                Storage.prototype.removeItem = () => { throw new DOMException('Fixture blocked', 'SecurityError'); };
                            }""")
                            route.fulfill(response=response)
                        page.route('**/api/launcher/logout', block_storage_after_revocation)
                        page.get_by_role('button', name='Sign out', exact=True).click()
                        page.get_by_role('dialog').get_by_role('button', name='Sign out', exact=True).click()
                        page.wait_for_url(sessions.origin + '/launcher/signed-out', timeout=5000)
                        expect(page.get_by_role('heading', name='Signed out', exact=True)).to_be_visible()
                        self.assertFalse(sessions.valid(blocked_storage_token))
                        self.assertEqual(page.evaluate("sessionStorage.getItem('offlink.launcher.session')"), blocked_storage_token)
                        # A failed read does not imply a failed delete. Never remove
                        # an unverified credential after a concurrent handoff.
                        page.unroute('**/api/launcher/logout')
                        previous = handoff()
                        page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Settings', exact=True).click()
                        def replace_before_failed_read(route):
                            response = route.fetch()
                            self.assertEqual(response.status, 200)
                            token = sessions.consume(sessions.handoff().split('#')[1])
                            newer.append(token)
                            page.evaluate("""token => {
                                sessionStorage.setItem('offlink.launcher.session', token);
                                Storage.prototype.getItem = () => { throw new DOMException('Fixture blocked', 'SecurityError'); };
                            }""", token)
                            route.fulfill(response=response)
                        page.route('**/api/launcher/logout', replace_before_failed_read)
                        page.get_by_role('button', name='Sign out', exact=True).click()
                        page.get_by_role('dialog').get_by_role('button', name='Sign out', exact=True).click()
                        page.wait_for_url(sessions.origin + '/launcher/signed-out', timeout=5000)
                        self.assertFalse(sessions.valid(previous))
                        self.assertTrue(sessions.valid(newer[-1]))
                        self.assertTrue(page.evaluate("token => sessionStorage.getItem('offlink.launcher.session') === token", newer[-1]))
                        self.assertFalse(external)
                    finally:
                        browser.close()
            finally:
                sessions.close()
                server.should_exit = True
                thread.join(15)
                listener.close()
                self.assertFalse(thread.is_alive())


if __name__ == '__main__':
    unittest.main()

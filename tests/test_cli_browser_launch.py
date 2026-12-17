"""Browser launch follows server readiness, never an unrelated occupied port."""
import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys
import threading
import unittest
from unittest import mock
from urllib.request import build_opener, ProxyHandler

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
try:
    from fastapi import FastAPI
    from offline_kit import cli_server
except ImportError:
    cli_server = None


@unittest.skipIf(cli_server is None, 'optional web dependencies unavailable')
class BrowserStartupTests(unittest.IsolatedAsyncioTestCase):
    async def serve(self, app, opener, enabled=True):
        with cli_server.listen(0) as listener:
            port = listener.getsockname()[1]
            url = f'http://127.0.0.1:{port}/'
            config = cli_server.uvicorn.Config(app, host='127.0.0.1', port=port,
                                              log_level='critical', lifespan='on')
            server = cli_server.BrowserServer(config, browser_url=url if enabled else None)
            finished = threading.Event()

            def complete(*args, **kwargs):
                try:
                    return opener(*args, **kwargs)
                finally:
                    finished.set()

            task = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                with mock.patch.object(cli_server.webbrowser, 'open', side_effect=complete) as browser:
                    for _ in range(200):
                        if task.done() or (server.started and (finished.is_set() or not enabled)):
                            break
                        await asyncio.sleep(.01)
                    server.should_exit = True
                    await asyncio.wait_for(task, 5)
                    return browser, url, server.started
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)

    async def test_opens_once_only_when_lifespan_and_http_are_ready(self):
        events = []
        outcomes = []

        @asynccontextmanager
        async def lifespan(app):
            await asyncio.sleep(.03)
            events.append('ready')
            yield

        app = FastAPI(lifespan=lifespan)

        @app.get('/')
        def home():
            return {'ready': True}

        def browser(url, new):
            self.assertEqual(events, ['ready'])
            with build_opener(ProxyHandler({})).open(url, timeout=2) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(b'"ready":true', response.read())
            self.assertEqual(new, 2)
            outcomes.append('HTTP ready and credentials absent')
            return True

        opened, url, started = await self.serve(app, browser)
        self.assertTrue(started)
        self.assertEqual(outcomes, ['HTTP ready and credentials absent'])
        opened.assert_called_once_with(url, new=2)
        self.assertNotIn('@', url)

    async def test_startup_failure_does_not_open_browser(self):
        @asynccontextmanager
        async def lifespan(app):
            raise RuntimeError('startup failed')
            yield
        opened, _, started = await self.serve(FastAPI(lifespan=lifespan), lambda *a, **k: True)
        self.assertFalse(started)
        opened.assert_not_called()

    async def test_opt_out_still_serves_without_browser(self):
        opened, _, started = await self.serve(FastAPI(), lambda *a, **k: True, enabled=False)
        self.assertTrue(started)
        opened.assert_not_called()

    async def test_browser_failure_does_not_fail_server(self):
        def browser(*args, **kwargs):
            raise OSError('no graphical browser')
        opened, _, started = await self.serve(FastAPI(), browser)
        self.assertTrue(started)
        opened.assert_called_once()

    async def test_slow_browser_does_not_block_server_shutdown(self):
        release = threading.Event()
        entered = threading.Event()

        def browser(*args, **kwargs):
            entered.set()
            release.wait(5)
            return True

        with cli_server.listen(0) as listener:
            port = listener.getsockname()[1]
            server = cli_server.BrowserServer(
                cli_server.uvicorn.Config(FastAPI(), log_level='critical'),
                browser_url=f'http://127.0.0.1:{port}/')
            with mock.patch.object(cli_server.webbrowser, 'open', side_effect=browser):
                task = asyncio.create_task(server.serve(sockets=[listener]))
                try:
                    for _ in range(100):
                        if entered.is_set():
                            break
                        await asyncio.sleep(.01)
                    self.assertTrue(entered.is_set())
                    self.assertTrue(server.started)
                    server.should_exit = True
                    await asyncio.wait_for(task, 1)
                    self.assertFalse(release.is_set())
                finally:
                    release.set()
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)

    def test_port_collision_never_opens_existing_service(self):
        with cli_server.listen(0) as busy, mock.patch.object(cli_server.webbrowser, 'open') as browser:
            with self.assertRaises(OSError):
                cli_server.run(busy.getsockname()[1], app_factory=lambda ports: FastAPI(), open_browser=True)
            browser.assert_not_called()


@unittest.skipIf(cli_server is None, 'optional web dependencies unavailable')
class BrowserLaunchPolicyTests(unittest.TestCase):
    def launch(self, *, stdin=True, stdout=True, flags=(), env=None):
        with mock.patch.object(sys, 'argv', ['cli_server', '--port', '8011', *flags]), \
             mock.patch.object(sys.stdin, 'isatty', return_value=stdin), \
             mock.patch.object(sys.stdout, 'isatty', return_value=stdout), \
             mock.patch.dict(os.environ, env or {}, clear=True), \
             mock.patch.object(cli_server, 'inspect_startup', return_value={'warnings':[]}), \
             mock.patch.object(cli_server, 'run') as run:
            cli_server.main()
            return run.call_args.kwargs

    def test_interactive_launch_opens(self):
        self.assertTrue(self.launch()['open_browser'])

    def test_redirected_input_or_output_does_not_open(self):
        self.assertFalse(self.launch(stdin=False)['open_browser'])
        self.assertFalse(self.launch(stdout=False)['open_browser'])

    def test_explicit_cli_and_environment_opt_out(self):
        self.assertFalse(self.launch(flags=['--no-browser'])['open_browser'])
        self.assertFalse(self.launch(env={'OFFLINE_KIT_NO_BROWSER': '1'})['open_browser'])

    def test_private_login_handoff_keeps_auth_and_does_not_open(self):
        options = self.launch(env={'OFFLINE_KIT_LOGIN_OUTPUT_FD': '8'})
        self.assertFalse(options['open_browser'])
        with mock.patch.object(cli_server, 'create_app') as factory:
            options['app_factory']((8011, 8012))
            factory.assert_called_once_with(cli_reader_ports=(8011, 8012), login_output_fd=8)


if __name__ == '__main__':
    unittest.main()

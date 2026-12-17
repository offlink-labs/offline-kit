"""Run the CLI UI and its isolated reader on process-owned loopback sockets."""

import argparse
import logging
from contextlib import ExitStack
import os
from pathlib import Path
import socket
import sys
import threading
import webbrowser

from .legacy_startup import StartupError, inspect_startup


def _arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8011, metavar='PORT')
    parser.add_argument('--no-browser', action='store_true',
                        help='Do not open the default browser after startup')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('port must be between 1 and 65535')
    return parser, args


def _readiness(parser, root):
    try:
        return inspect_startup(root)
    except StartupError as exc:
        parser.error(f'{exc.code}: {exc}')


# CLI execution must diagnose missing dependencies before importing the server.
# Parsing first also keeps --help available without a provisioned runtime.
_validated_entry = None
if __name__ == '__main__':
    _parser, _args = _arguments()
    _validated_entry = (_args, _readiness(_parser, Path(__file__).resolve().parents[2]))

try:
    import uvicorn
    from .web import ROOT, create_app
except ImportError:
    if __name__ != '__main__':
        raise
    _parser.error('runtime_unavailable: The local Python environment cannot load the UI tools. Restore the locked offline runtime and retry.')


def listen(port):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(('127.0.0.1', port))
        listener.listen(128)
        return listener
    except BaseException:
        listener.close()
        raise


class BrowserServer(uvicorn.Server):
    """Open only this server's application origin after successful startup."""

    def __init__(self, config, *, browser_url=None):
        super().__init__(config)
        self.browser_url = browser_url

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if not self.started or self.should_exit or self.browser_url is None:
            return
        # A slow OS browser handler must not delay serving or Ctrl-C shutdown.
        threading.Thread(target=self.open_browser, daemon=True,
                         name='offline-kit-browser').start()

    def open_browser(self):
        try:
            opened = webbrowser.open(self.browser_url, new=2)
        except Exception:
            opened = False
        if not opened:
            logging.getLogger('uvicorn.error').warning(
                'Could not open the default browser. Open %s manually.', self.browser_url)


def run(port, *, app_factory, log_level='info', open_browser=False):
    with ExitStack() as stack:
        primary = stack.enter_context(listen(port))
        primary_port = primary.getsockname()[1]
        sockets = [primary]
        try:
            renderer = stack.enter_context(listen(0))
        except OSError:
            ports = None
        else:
            sockets.append(renderer)
            ports = (primary_port, renderer.getsockname()[1])
        app = app_factory(ports)
        config = uvicorn.Config(app, host='127.0.0.1', port=primary_port, log_level=log_level,
                                proxy_headers=False, access_log=False)
        BrowserServer(config, browser_url=f'http://127.0.0.1:{primary_port}/'
                      if open_browser else None).run(sockets=sockets)


def main(validated=None):
    if validated is None:
        parser, args = _arguments()
        readiness = _readiness(parser, ROOT)
    else:
        args, readiness = validated
    for warning in readiness['warnings']:
        print(warning['message'], file=sys.stderr)
    login_fd = os.environ.pop('OFFLINE_KIT_LOGIN_OUTPUT_FD', None)

    def application(ports):
        return create_app(cli_reader_ports=ports, login_output_fd=int(login_fd) if login_fd is not None else None)

    open_browser = (not args.no_browser and os.environ.get('OFFLINE_KIT_NO_BROWSER') != '1'
                    and login_fd is None and sys.stdin.isatty() and sys.stdout.isatty())
    run(args.port, app_factory=application, open_browser=open_browser)


if __name__ == '__main__':
    main(_validated_entry)

"""Run the CLI UI and its isolated reader on process-owned loopback sockets."""

import argparse
from contextlib import ExitStack
import os
import socket

import uvicorn

from .paths import PathError, ReadPaths
from .web import ROOT, create_app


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


def run(port, *, app_factory, log_level='info'):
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
        uvicorn.Server(config).run(sockets=sockets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8011, metavar='PORT')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('port must be between 1 and 65535')
    try:
        ReadPaths.checkout(ROOT).check()
    except PathError as exc:
        parser.error(f'Unavailable workspace ({exc.code})')
    login_fd = os.environ.pop('OFFLINE_KIT_LOGIN_OUTPUT_FD', None)

    def application(ports):
        return create_app(cli_reader_ports=ports, login_output_fd=int(login_fd) if login_fd is not None else None)

    run(args.port, app_factory=application)


if __name__ == '__main__':
    main()

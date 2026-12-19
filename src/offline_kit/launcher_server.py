"""Explicit packaged backend with optional private native lifecycle protocol."""
import argparse
import asyncio
from contextlib import contextmanager
import fcntl
import json
import logging
import os
from pathlib import Path
import socket
import stat
import sys
import uuid

from .runtime_context import RuntimeContext


@contextmanager
def workspace_lock(context, kit_id):
    """Hold the existing setup lock; never create/adopt foreign metadata."""
    from scripts.storage import directory_identity
    context.check_workspace()
    root_fd = os.open(context.workspace_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    lock_fd = None
    try:
        if directory_identity(root_fd) != context._identity:
            raise ValueError('Workspace changed')
        lock_fd = os.open('.setup.lock', os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=root_fd)
        info = os.fstat(lock_fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('Unsafe lock')
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        from .workspace_setup import WorkspaceSetup
        setup = WorkspaceSetup(context.resource_root)
        kit = setup._kit(root_fd)
        if kit['kit_id'] != kit_id or kit['state'] != 'ready' or not setup._ready(root_fd):
            raise ValueError('Workspace changed or incomplete')
        context.check_workspace()
        yield
    finally:
        if lock_fd is not None:
            os.close(lock_fd)
        os.close(root_fd)


def valid_request_id(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)).lower() == value.lower()
    except (ValueError, AttributeError):
        return False


async def serve_owned(context, selected, input_fd=0, output=None):
    import uvicorn
    from .launcher_sessions import LauncherSessions
    from .web import create_app
    output = output or sys.stdout
    def emit(**event):
        output.write(json.dumps(event, separators=(',', ':')) + '\n')
        output.flush()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    reader_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        for listener in (sock, reader_sock):
            listener.bind(('127.0.0.1', 0))
            listener.listen(128)
        port = sock.getsockname()[1]
        sessions = LauncherSessions(port, reader_port=reader_sock.getsockname()[1])
        app = create_app(runtime_context=context, launcher_sessions=sessions)
    except BaseException:
        sock.close()
        reader_sock.close()
        raise
    config = uvicorn.Config(app, host='127.0.0.1', port=port, access_log=False,
                            log_config=None, log_level='critical', timeout_graceful_shutdown=2)
    server = uvicorn.Server(config)
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue(maxsize=32)
    pending = bytearray()
    stopped = False

    def stop():
        nonlocal stopped
        stopped = True
        app.state.stop_launcher_jobs()
        server.should_exit = True

    def storage_lost():
        if stopped:
            return
        app.state.invalidate_launcher_workspace()
        emit(event='error', code='workspace_unavailable', message='Reconnect the selected SSD and try again.')
        stop()

    def readable():
        try:
            data = os.read(input_fd, 4096)
            if not data:
                loop.remove_reader(input_fd)
                stop()
                return
            pending.extend(data)
            if len(pending) > 8192:
                raise ValueError('Control too large')
            while b'\n' in pending:
                line, _, rest = pending.partition(b'\n')
                pending[:] = rest
                if len(line) > 4096:
                    raise ValueError('Control too large')
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError('Invalid control')
                if value.get('command') == 'stop':
                    stop()
                elif value.get('command') == 'open' and valid_request_id(value.get('request_id')):
                    queue.put_nowait(value['request_id'])
                else:
                    raise ValueError('Invalid control')
        except (ValueError, OSError, KeyError, TypeError, AttributeError, asyncio.QueueFull):
            stop()

    async def control():
        while not stopped and not server.should_exit:
            try:
                request_id = await asyncio.wait_for(queue.get(), timeout=.25)
            except asyncio.TimeoutError:
                continue
            if not server.started:
                # Native requests follow ready. Fail closed on out-of-order control.
                stop()
                break
            try:
                context.check_workspace()
            except Exception:
                storage_lost()
                break
            emit(event='session', instance_id=sessions.instance_id, request_id=request_id,
                 url=sessions.handoff())

    async def monitor():
        while not stopped and not server.should_exit:
            await asyncio.sleep(.5)
            try:
                context.check_workspace()
            except Exception:
                storage_lost()

    task = None
    auxiliaries = []
    try:
        loop.add_reader(input_fd, readable)
        task = asyncio.create_task(server.serve(sockets=[sock, reader_sock]))
        auxiliaries = [asyncio.create_task(control()), asyncio.create_task(monitor())]
        for _ in range(400):
            if server.started or task.done() or stopped:
                break
            await asyncio.sleep(.025)
        if server.started and not stopped:
            context.check_workspace()
            emit(event='ready', instance_id=sessions.instance_id, port=port, process_group=os.getpgrp(),
                 kit_id=selected['kit_id'], volume_uuid=selected['volume_uuid'],
                 workspace_identity=selected['workspace_identity'])
        elif not stopped:
            stop()
            raise RuntimeError('Backend did not start')
        # Any control task failure also stops the service; never silently lose ownership.
        while not task.done():
            if any(t.done() and not t.cancelled() and t.exception() is not None for t in auxiliaries):
                stop()
            await asyncio.sleep(.05)
        await task
    finally:
        stop()
        loop.remove_reader(input_fd)
        for auxiliary in auxiliaries:
            auxiliary.cancel()
        await asyncio.gather(*auxiliaries, return_exceptions=True)
        if task is not None and not task.done():
            await task
        sessions.close()
        sock.close()
        reader_sock.close()
    emit(event='stopped')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resource-root', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--host-state-root', type=Path, required=True)
    parser.add_argument('--static-root', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8011)
    parser.add_argument('--login-output-fd', type=int)
    parser.add_argument('--launcher-mode', action='store_true')
    parser.add_argument('--expected-workspace-identity')
    parser.add_argument('--expected-kit-id')
    parser.add_argument('--expected-volume-uuid')
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('Port must be between 0 and 65535')
    if args.resource_root.resolve() != Path(__file__).resolve().parents[2]:
        parser.error('Resources must match the bundled backend code')
    bundled_python = args.resource_root.resolve().parent / 'python'
    if (not sys.flags.isolated or not sys.dont_write_bytecode or
            Path(sys.prefix).resolve() != bundled_python or
            not Path(sys.executable).resolve().is_relative_to(bundled_python)):
        parser.error('Packaged startup requires the adjacent bundled Python with -I -B')
    if args.launcher_mode:
        if args.login_output_fd is not None or not all((args.expected_workspace_identity, args.expected_kit_id, args.expected_volume_uuid)):
            parser.error('Launcher startup requires workspace identities and private stdio control')
        # No request paths, tokens, exceptions or library contents in logging output.
        logging.disable(logging.CRITICAL)
        from .workspace_setup import SetupError, WorkspaceSetup
        try:
            # Foundation may already establish the child as group leader.
            if os.getpgrp() != os.getpid():
                os.setsid()
            if os.getpgrp() != os.getpid():
                raise RuntimeError('Owned process group unavailable')
            selected = WorkspaceSetup(args.resource_root).dispatch({
                'action':'start', 'path':str(args.workspace), 'expected_workspace_identity':args.expected_workspace_identity,
                'expected_kit_id':args.expected_kit_id, 'expected_volume_uuid':args.expected_volume_uuid})
            context = RuntimeContext(args.resource_root, args.workspace, args.host_state_root, args.static_root)
            if context.workspace_identity_token != selected['workspace_identity']:
                raise ValueError('Workspace changed after selection')
            context.resource('config/app-metadata.json')
            context.resource('scripts/index.py')
            with workspace_lock(context, args.expected_kit_id):
                asyncio.run(serve_owned(context, selected))
        except Exception as error:
            code = getattr(error, 'code', None)
            if isinstance(error, BlockingIOError) or code == 'workspace_busy':
                code, message = 'workspace_busy', 'Another launcher is using this kit. Close it and try again.'
            elif code in ('drive_changed', 'kit_changed', 'drive_unavailable', 'external_drive_required'):
                code, message = 'workspace_unavailable', 'Reconnect the selected SSD and select the kit again.'
            elif isinstance(error, SetupError):
                # Preserve the shared service's safe, actionable retry guidance.
                code, message = error.code, str(error)
            else:
                code, message = 'startup_failed', 'The library could not start. Reconnect the SSD and try again.'
            print(json.dumps({'event':'error','code':code, 'message':message}), flush=True)
            raise SystemExit(1) from None
        return
    if args.login_output_fd is None:
        parser.error('Legacy packaged startup requires --login-output-fd')
    context = RuntimeContext(args.resource_root, args.workspace, args.host_state_root, args.static_root)
    context.resource('config/app-metadata.json')
    context.resource('scripts/index.py')
    from .web import create_app
    import uvicorn
    app = create_app(runtime_context=context, login_output_fd=args.login_output_fd)
    uvicorn.run(app, host='127.0.0.1', port=args.port, access_log=False)


if __name__ == '__main__':
    main()

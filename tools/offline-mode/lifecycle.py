"""Bounded supervision for children started in their own POSIX session."""
import os
import selectors
import signal
import subprocess
import sys
import time


class ShutdownSignals:
    """Raise once during normal work; leave bounded cleanup uninterrupted."""

    def __init__(self):
        self.requested = False

    def __call__(self, *args):
        if not self.requested:
            self.begin()
            raise KeyboardInterrupt

    def begin(self):
        self.requested = True


def spawn(args, **kwargs):
    return subprocess.Popen(args, start_new_session=True, **kwargs)


def signal_group(proc, sig):
    try:
        os.killpg(proc.pid, sig)
    except ProcessLookupError:
        return False
    except PermissionError:
        # A group containing only zombies has no signalable members.
        # Preserve permission failures for every group with a live member.
        rows = subprocess.check_output(
            ['/bin/ps', '-axo', 'pgid=,stat='], text=True, timeout=2)
        for row in rows.splitlines():
            fields = row.split()
            if len(fields) != 2:
                raise RuntimeError('Cannot verify process group cleanup')
            if fields[0] == str(proc.pid) and not fields[1].startswith('Z'):
                raise
        return False
    return True


def stop_group(proc, timeout=5):
    lifeline = getattr(proc, "_lifeline", None)
    if lifeline is not None:
        os.close(lifeline)
        proc._lifeline = None
        # Let the guardian reap its group before signalling the guardian itself.
        try:
            result = proc.wait(timeout=timeout)
            if result != 0:
                raise RuntimeError(f'Offline supervisor exited with status {result} during cleanup')
            return
        except subprocess.TimeoutExpired:
            pass
    # Call only for a handle returned by spawn. Its session owns this process group.
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if not signal_group(proc, sig):
            break
        if sig == signal.SIGTERM:
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                proc.poll()
                if not signal_group(proc, 0):
                    break
                time.sleep(.025)
    result = proc.wait(timeout=timeout)
    if lifeline is not None and result != 0:
        raise RuntimeError(f'Offline supervisor exited with status {result} during cleanup')


def ready(proc, timeout=45, on_line=None):
    deadline = time.monotonic() + timeout
    pending = b''
    with selectors.DefaultSelector() as selector:
        selector.register(proc.stdout, selectors.EVENT_READ)
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError('Offline backend exited before readiness')
            if not selector.select(min(.1, max(0, deadline-time.monotonic()))):
                continue
            data = os.read(proc.stdout.fileno(), 4096)
            if not data:
                raise RuntimeError('Offline backend closed startup output')
            pending += data
            if len(pending) > 65536:
                raise RuntimeError('Offline backend startup output exceeded limit')
            while b'\n' in pending:
                line, pending = pending.split(b'\n', 1)
                if on_line is not None:
                    on_line(line.decode('utf-8', errors='replace'))
                if line.startswith(b'READY '):
                    fields = line.split()
                    if len(fields) != 3:
                        raise RuntimeError('Invalid readiness response')
                    try:
                        ports = tuple(int(v) for v in fields[1:])
                    except ValueError:
                        raise RuntimeError('Invalid readiness ports') from None
                    if len(set(ports)) != 2 or not all(0 < p < 65536 for p in ports):
                        raise RuntimeError('Invalid readiness ports')
                    return ports
    raise TimeoutError('Offline backend startup deadline exceeded')


def monitor(proc, thread, control, interval=.1):
    with selectors.DefaultSelector() as selector:
        selector.register(control, selectors.EVENT_READ)
        while True:
            if proc.poll() is not None:
                raise RuntimeError('Private model exited')
            if not thread.is_alive():
                raise RuntimeError('Offline server exited')
            if selector.select(interval):
                data = os.read(control.fileno(), 4096)
                if not data:
                    return


def stop_server(server, thread, timeout=5):
    server.should_exit = True
    thread.join(timeout)
    if thread.is_alive():
        server.force_exit = True
        thread.join(timeout)
    if thread.is_alive():
        raise RuntimeError('Offline server did not stop')


def wait_server(server, thread, model, timeout=12):
    deadline = time.monotonic() + timeout
    while True:
        if model.poll() is not None:
            raise RuntimeError('Private model exited during server startup')
        if not thread.is_alive():
            raise RuntimeError('Offline server exited during startup')
        if server.started:
            return
        if time.monotonic() >= deadline:
            raise TimeoutError('Offline server startup deadline exceeded')
        time.sleep(min(.1, max(0, deadline-time.monotonic())))


def spawn_guarded(args, *, cleanup_timeout=2, **kwargs):
    """Own a child through a supervisor that survives an abrupt owner exit.

    Only the owner holds the pipe's write end. The child never inherits it.
    EOF therefore reaches the supervisor even when the owner receives SIGKILL.
    """
    if not 0 < cleanup_timeout <= 60:
        raise ValueError('Invalid supervisor cleanup deadline')
    read_fd, write_fd = os.pipe()
    try:
        proc = spawn([sys.executable, '-IBu', os.path.abspath(__file__),
                      '--guard', str(read_fd), str(cleanup_timeout), *map(os.fspath, args)],
                     pass_fds=(read_fd,), **kwargs)
    except BaseException:
        os.close(write_fd)
        raise
    finally:
        os.close(read_fd)
    proc._lifeline = write_fd
    return proc


def supervise(read_fd, args, cleanup_timeout=2):
    stopping = False
    def stop(signum, frame):
        nonlocal stopping
        stopping = True
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, stop)
    # No pass_fds: the model/backend must never inherit the lifeline.
    child = spawn(args, stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(read_fd, selectors.EVENT_READ)
            while not stopping:
                result = child.poll()
                if result is not None:
                    return result if result >= 0 else 128-result
                if selector.select(.1) and not os.read(read_fd, 4096):
                    return 0
        return 0
    finally:
        os.close(read_fd)
        stop_group(child, timeout=cleanup_timeout)


if __name__ == '__main__':
    if len(sys.argv) < 5 or sys.argv[1] != '--guard':
        raise SystemExit('Internal lifecycle supervisor requires a lifeline and command')
    raise SystemExit(supervise(int(sys.argv[2]), sys.argv[4:], float(sys.argv[3])))

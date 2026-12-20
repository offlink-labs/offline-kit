"""Explicit HTTP transport bound to the model supervisor's live child.

Ollama binds port zero itself. OS process/socket observations identify the resulting
listener and the accepted TCP connection before any HTTP bytes are sent.
"""
from contextlib import closing
import ctypes
import os
import http.client
import io
import json
import re
import subprocess
import time
from pathlib import Path


class EndpointOwnershipError(OSError):
    pass


class ModelNotReady(EndpointOwnershipError):
    pass


def process_rows(parent):
    # macOS refuses execution of setuid ps inside sandbox-exec. libproc
    # observes the same child relationship without launching a privileged tool.
    try:
        lib = ctypes.CDLL('/usr/lib/libproc.dylib', use_errno=True)
        query = lib.proc_listchildpids
        query.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
        query.restype = ctypes.c_int
        buffer = (ctypes.c_int * 64)()
        count = query(parent, buffer, ctypes.sizeof(buffer))
        if count < 0 or count >= len(buffer):
            raise ValueError('Invalid child process observation')
        return [(pid, parent, os.getpgid(pid))
                for pid in buffer[:count] if pid > 0]
    except (OSError, ValueError, AttributeError) as exc:
        raise EndpointOwnershipError('Cannot verify model process ownership') from exc


def socket_rows(*, pid=None, port=None, state='LISTEN'):
    binary = next((p for p in ('/usr/sbin/lsof', '/usr/bin/lsof', '/bin/lsof')
                   if Path(p).is_file()), None)
    if binary is None:
        raise EndpointOwnershipError('Socket ownership inspection is unavailable')
    command = [binary, '-nP', '-a', '-Fpn']
    if pid is not None:
        command += ['-p', str(pid)]
    command += ['-iTCP' + (f':{port}' if port is not None else ''), '-sTCP:'+state]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=2)
        if result.returncode == 1 and not result.stdout and not result.stderr:
            return []
        if result.returncode != 0 or result.stderr:
            raise ValueError('Socket inspection failed')
        owner = None
        rows = []
        for line in result.stdout.splitlines():
            if line.startswith('p'):
                owner = int(line[1:])
            elif line.startswith('n') and owner is not None:
                rows.append((owner, line[1:]))
            elif not line.startswith('f'):
                raise ValueError('Malformed socket table')
        return rows
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise EndpointOwnershipError('Cannot verify model socket ownership') from exc


class _OwnedConnection(http.client.HTTPConnection):
    def __init__(self, endpoint, timeout):
        self.endpoint = endpoint
        super().__init__('127.0.0.1', endpoint.port, timeout=timeout)

    def connect(self):
        super().connect()
        try:
            self.endpoint.verify_connection(self.sock)
        except BaseException:
            self.close()
            raise


class OwnedModelEndpoint:
    def __init__(self, supervisor, port=None):
        if port is not None and (type(port) is not int or not 0 < port < 65536):
            raise ValueError('Invalid model port')
        self.supervisor = supervisor
        self.port = port
        self.pid = None

    def model_pid(self):
        if self.supervisor.poll() is not None:
            raise EndpointOwnershipError('Model supervisor exited')
        children = [(pid, group) for pid, parent, group in process_rows(self.supervisor.pid)
                    if parent == self.supervisor.pid]
        if not children and self.pid is None:
            raise ModelNotReady('Model process is not ready')
        if len(children) != 1:
            raise EndpointOwnershipError('Model process ownership changed')
        pid, group = children[0]
        if group != pid or (self.pid is not None and self.pid != pid):
            raise EndpointOwnershipError('Model process identity changed')
        self.pid = pid
        return pid

    def verify_listener(self):
        # An explicit port is used only by controlled callers/tests. Reject an
        # existing foreign listener even while the model child is still starting.
        existing = socket_rows(port=self.port) if self.port is not None else None
        try:
            pid = self.model_pid()
        except ModelNotReady:
            if existing:
                raise EndpointOwnershipError('Model port already has a listener') from None
            raise
        if self.port is None:
            rows = socket_rows(pid=pid)
            if not rows:
                raise ModelNotReady('Model listener is not ready')
            if len(rows) != 1 or rows[0][0] != pid:
                raise EndpointOwnershipError('Unexpected model listeners')
            match = re.fullmatch(r'127\.0\.0\.1:([0-9]+)', rows[0][1])
            if not match or not 0 < int(match[1]) < 65536:
                raise EndpointOwnershipError('Model listener is not IPv4 loopback')
            self.port = int(match[1])
            existing = socket_rows(port=self.port)
        if existing != [(pid, f'127.0.0.1:{self.port}')]:
            raise EndpointOwnershipError('Model listener collision or ownership change')
        if self.supervisor.poll() is not None:
            raise EndpointOwnershipError('Model supervisor exited')

    def verify_connection(self, sock):
        # A listener check alone has a check/connect race. Identify the accepted
        # socket's server-side tuple before sending headers or a prompt. Once
        # accepted, this TCP connection cannot be reassigned to a new listener.
        local_host, local_port = sock.getsockname()[:2]
        if local_host != '127.0.0.1' or sock.getpeername()[:2] != ('127.0.0.1', self.port):
            raise EndpointOwnershipError('Unexpected model connection')
        expected = f'127.0.0.1:{self.port}->127.0.0.1:{local_port}'
        deadline = time.monotonic()+1
        while True:
            self.verify_listener()
            owners = [pid for pid, address in socket_rows(port=self.port, state='ESTABLISHED')
                      if address == expected]
            if owners == [self.pid]:
                if self.supervisor.poll() is not None:
                    raise EndpointOwnershipError('Model supervisor exited')
                return
            if owners or time.monotonic() >= deadline:
                raise EndpointOwnershipError('Accepted model connection is not owned')
            time.sleep(.02)

    def request(self, method, path, body=None, timeout=2):
        if (method, path) not in (('GET', '/api/tags'), ('POST', '/api/generate')):
            raise EndpointOwnershipError('Unsupported model operation')
        self.verify_listener()
        with closing(_OwnedConnection(self, timeout)) as connection:
            connection.request(method, path, body=body,
                               headers={'Content-Type': 'application/json'})
            response = connection.getresponse()
            raw = response.read(1_000_001)
            if response.status != 200 or len(raw) > 1_000_000:
                raise EndpointOwnershipError('Model returned an invalid response')
        if self.supervisor.poll() is not None:
            raise EndpointOwnershipError('Model supervisor exited')
        return raw

    def models(self):
        tags = json.loads(self.request('GET', '/api/tags'))
        return [entry['name'] for entry in tags['models']]

    def open(self, request, timeout=90):
        # scripts/ai.py keeps its fixed logical URL. Only this explicitly injected
        # transport maps that operation to the observed private endpoint.
        if request.full_url != 'http://127.0.0.1:11435/api/generate' or request.get_method() != 'POST':
            raise EndpointOwnershipError('Unexpected model request')
        return io.BytesIO(self.request('POST', '/api/generate', request.data, timeout))

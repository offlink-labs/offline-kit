"""Shared local-only capabilities; native browser enforcement is separately gated."""
import json
from pathlib import Path
import re
import socket
from urllib.parse import urlsplit

POLICY_PATH = Path(__file__).resolve().parents[2] / 'packages/contracts/offline-capabilities.json'


class OfflinePolicy:
    def __init__(self):
        source = json.loads(POLICY_PATH.read_text())
        if source['schema'] != 1 or source['id'] != 'offline-local-v1':
            raise ValueError('Unsupported Offline Mode policy')
        self.id = source['id']
        self.capabilities = tuple(source['capabilities'])
        self._routes = {method: tuple(re.compile(pattern) for pattern in patterns)
                        for method, patterns in source['routes'].items()}
        self._network = source['network']

    def route_allowed(self, method, path):
        if not path.startswith('/') or any(x in path for x in ('%', '\\', '//', '\x00')):
            return False
        if any(part in ('.', '..') for part in path.split('/')):
            return False
        method = 'GET' if method == 'HEAD' else method
        return any(pattern.fullmatch(path) for pattern in self._routes.get(method, ()))

    def destination_allowed(self, role, host, port, transport, bindings):
        if host != self._network['host'] or transport != self._network['transport']:
            return False
        if type(port) is not int or not 0 < port < 65536:
            return False
        return any(type(bindings.get(name)) is int and bindings[name] == port
                   for name in self._network['roles'].get(role, ()))

    def sandbox_profile(self):
        # Port leases are enforced at the transport/native-filter boundary.
        # The inherited backend/model profile also denies all nonloopback IP.
        return ('(version 1)\n(allow default)\n(deny network-outbound)\n'
                '(allow network-outbound (remote ip "localhost:*") (remote unix-socket))\n'
                '(deny process-exec (literal "/usr/bin/open") (literal "/usr/bin/osascript"))\n')

    def browser_request_allowed(self, method, url, ports):
        try:
            parsed = urlsplit(url)
            return (parsed.scheme == 'http' and parsed.username is None and parsed.password is None
                    and self.destination_allowed('browser', parsed.hostname, parsed.port, 'tcp',
                                                 dict(zip(('ui', 'reader'), ports)))
                    and self.route_allowed(method, parsed.path or '/'))
        except ValueError:
            return False


class BackendNetworkGuard:
    """Python defense in depth; inherited OS policy covers native children."""
    def __init__(self, policy, endpoint):
        self.policy = policy
        self.endpoint = endpoint

    def __call__(self, event, args):
        if event not in ('socket.getaddrinfo', 'socket.connect', 'socket.sendto', 'socket.sendmsg',
                         'socket.gethostbyname', 'socket.gethostbyaddr'):
            return
        address = args[1] if event in ('socket.connect', 'socket.sendto', 'socket.sendmsg') else args[0]
        if event == 'socket.sendmsg' and address is None:
            try:
                address = args[0].getpeername()
            except OSError as exc:
                raise PermissionError('Unknown socket destination') from exc
        host = address[0] if isinstance(address, tuple) else address
        if isinstance(host, bytes):
            host = host.decode('ascii', 'strict')
        if event in ('socket.connect', 'socket.sendto', 'socket.sendmsg') and isinstance(address, tuple):
            endpoint = self.endpoint()
            protocol = 'tcp' if args[0].type == socket.SOCK_STREAM else 'udp'
            if not self.policy.destination_allowed('backend', host, address[1], protocol,
                    {'model': endpoint.port if endpoint else None}):
                raise PermissionError('Only the owned model endpoint is available')
        if host not in ('127.0.0.1', 'localhost', None) and not str(host).startswith('/'):
            raise PermissionError('Network access disabled')


class NativeEnforcementUnavailable(RuntimeError):
    pass


def require_native_browser_enforcement():
    # Deliberately no environment flag, JSON receipt, proxy setting or fixture
    # token can enable this gate. A verified native session lease is not yet wired.
    raise NativeEnforcementUnavailable(
        'Offline Mode is unavailable: trusted native browser network enforcement '
        'is not available in this build. No browser or model session was started.')

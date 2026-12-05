"""Persistent, signed browser sessions for the loopback UI."""
from contextlib import ExitStack
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import stat
import time

from scripts.storage import directory_identity, path_identity

SESSION_SECONDS = 365 * 24 * 60 * 60
COOKIE_NAME = 'offlink_session'


class SessionStorageError(Exception):
    """Authentication storage is unavailable or unsafe; fail closed."""


class BrowserSessions:
    def __init__(self, root):
        self.root = Path(root)
        self.identity = path_identity(self.root)

    def key(self):
        """Read a private key through directory descriptors, never through symlinks."""
        try:
            with ExitStack() as stack:
                directory = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                stack.callback(os.close, directory)
                if directory_identity(directory) != self.identity:
                    raise SessionStorageError('Library root changed')
                for name in ('runtime', 'browser-auth'):
                    try:
                        os.mkdir(name, mode=0o700, dir_fd=directory)
                    except FileExistsError:
                        pass
                    directory = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                        dir_fd=directory)
                    stack.callback(os.close, directory)
                    info = os.fstat(directory)
                    if info.st_dev != self.identity[0] or info.st_uid != os.getuid() or info.st_mode & 0o022:
                        raise SessionStorageError('Unsafe session directory')
                # Publish a fully written key atomically, including with concurrent servers.
                try:
                    fd = os.open('session.key', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                except FileNotFoundError:
                    temporary = '.key-' + secrets.token_hex(16)
                    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=directory)
                    try:
                        with os.fdopen(fd, 'wb') as output:
                            output.write(secrets.token_bytes(32))
                            output.flush()
                            os.fsync(output.fileno())
                        try:
                            os.link(temporary, 'session.key', src_dir_fd=directory,
                                    dst_dir_fd=directory, follow_symlinks=False)
                        except FileExistsError:
                            pass
                    finally:
                        os.unlink(temporary, dir_fd=directory)
                    fd = os.open('session.key', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                with os.fdopen(fd, 'rb') as source:
                    info = os.fstat(source.fileno())
                    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
                            info.st_mode & 0o077 or info.st_nlink != 1 or info.st_dev != self.identity[0]):
                        raise SessionStorageError('Unsafe session key')
                    key = source.read(33)
                if len(key) != 32:
                    raise SessionStorageError('Invalid session key')
                return key
        except OSError as exc:
            raise SessionStorageError('Local session storage unavailable') from exc

    @staticmethod
    def issue(key):
        payload = f'{int(time.time()) + SESSION_SECONDS}.{secrets.token_hex(16)}'
        signature = hmac.new(key, payload.encode('ascii'), hashlib.sha256).hexdigest()
        return payload + '.' + signature

    @staticmethod
    def valid(token, key):
        if not token or len(token) > 160:
            return False
        try:
            expires, nonce, signature = token.split('.')
            payload = (expires + '.' + nonce).encode('ascii')
            expected = hmac.new(key, payload, hashlib.sha256).hexdigest()
            return (len(nonce) == 32 and 0 < int(expires) - time.time() <= SESSION_SECONDS and
                    hmac.compare_digest(signature, expected))
        except (ValueError, UnicodeError, TypeError):
            return False

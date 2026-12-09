"""Process-scoped CLI browser login using HTTP Basic authentication."""
import base64
import hmac
import threading
import time


SESSION_SECONDS = 8 * 60 * 60


class BrowserLogin:
    def __init__(self, password, *, clock=time.monotonic):
        self.authorization = b'Basic ' + base64.b64encode(('kit:' + password).encode())
        self.clock = clock
        self.expires = clock() + SESSION_SECONDS
        self.revoked = threading.Event()

    def ended(self):
        return self.revoked.is_set() or self.clock() >= self.expires

    def valid(self, header):
        return not self.ended() and hmac.compare_digest(header.encode('latin-1'), self.authorization)

    def revoke(self):
        self.revoked.set()

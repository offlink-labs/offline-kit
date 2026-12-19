"""In-memory backend authority for browser handoffs; browsers may persist tokens."""
import base64
import hashlib
import json
import secrets
import threading
import time
import uuid

from starlette.responses import HTMLResponse, JSONResponse

BOOTSTRAP_SECONDS = 30
SESSION_SECONDS = 8 * 60 * 60
_SCRIPT = """(async()=>{
    const token=location.hash.slice(1);
    history.replaceState(null,'','/launcher/bootstrap');
    try {
        const response=await fetch('/launcher/exchange',{
            method:'POST',headers:{'Content-Type':'application/json'},
            credentials:'omit',redirect:'error',body:JSON.stringify({token})
        });
        if(!response.ok)throw Error();
        const {session_token}=await response.json();
        if(!/^[A-Za-z0-9_-]{43}$/.test(session_token))throw Error();
        sessionStorage.setItem('offlink.launcher.session',session_token);
        location.replace('/');
    } catch {
        document.getElementById('status').textContent='This sign-in link expired or is unavailable. Choose Open library in Offline Kit to try again.';
    }
})();"""
_CSP = "default-src 'none'; script-src 'sha256-" + base64.b64encode(hashlib.sha256(_SCRIPT.encode()).digest()).decode() + "'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
_PAGE = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Offline Kit</title><p id="status">Opening your library…</p><script>' + _SCRIPT + '</script></html>'


class LauncherSessions:
    def __init__(self, port, *, reader_port=None, clock=time.monotonic):
        self.instance_id = str(uuid.uuid4())
        if reader_port == port:
            raise ValueError('The renderer must have a separate port')
        self.port = port
        self.host = f'127.0.0.1:{port}'
        self.origin = f'http://{self.host}'
        self.reader_port = reader_port
        self.reader_host = f'127.0.0.1:{reader_port}' if reader_port is not None else None
        self.reader_origin = f'http://{self.reader_host}' if self.reader_host is not None else None
        self.clock = clock
        self._bootstrap = {}
        self._sessions = {}
        self._lock = threading.Lock()
        self.closed = False

    @staticmethod
    def _digest(token):
        if not isinstance(token, str) or not 32 <= len(token) <= 256:
            return None
        return hashlib.sha256(token.encode()).digest()

    def _prune(self):
        now = self.clock()
        self._bootstrap = {k:v for k,v in self._bootstrap.items() if v > now}
        self._sessions = {k:v for k,v in self._sessions.items() if v > now}

    def handoff(self):
        with self._lock:
            if self.closed:
                raise RuntimeError('Session closed')
            self._prune()
            # Only the latest handoff is pending; browser retries ask the app again.
            self._bootstrap.clear()
            token = secrets.token_urlsafe(32)
            self._bootstrap[self._digest(token)] = self.clock() + BOOTSTRAP_SECONDS
            return self.origin + '/launcher/bootstrap#' + token

    def consume(self, token):
        with self._lock:
            self._prune()
            expiry = self._bootstrap.pop(self._digest(token), None)
            if self.closed or expiry is None:
                return None
            session = secrets.token_urlsafe(32)
            # A newly exchanged handoff replaces every older browser credential,
            # including credentials recovered from an older browser snapshot.
            self._sessions.clear()
            self._sessions[self._digest(session)] = self.clock() + SESSION_SECONDS
            return session

    def valid(self, token):
        with self._lock:
            self._prune()
            return not self.closed and self._digest(token) in self._sessions

    def revoke(self, token):
        """Atomically authorize logout and invalidate sessions and pending links."""
        with self._lock:
            self._prune()
            if self.closed or self._digest(token) not in self._sessions:
                return False
            self._sessions.clear()
            self._bootstrap.clear()
            return True

    def close(self):
        with self._lock:
            self.closed = True
            self._bootstrap.clear()
            self._sessions.clear()

    def install(self, app):
        @app.middleware('http')
        async def launcher_auth(request, call_next):
            context = getattr(app.state, 'runtime_context', None)
            if context is not None:
                try:
                    context.check_workspace()
                except Exception:
                    self.close()
                    invalidate = getattr(app.state, 'invalidate_launcher_workspace', None)
                    if invalidate is not None:
                        invalidate()
            path = request.url.path
            host = request.headers.get('host', '')
            origin = request.headers.get('origin')
            safe_method = request.method in ('GET', 'HEAD')
            _, listener_port = request.scope.get('server') or (None, None)
            reader = (safe_method and path == '/reader' and host == self.reader_host and
                      listener_port == self.reader_port and origin in (None, self.origin))
            if not reader and (path == '/reader' or host != self.host or listener_port != self.port or
                               origin not in (None, self.origin) or
                               request.headers.get('sec-fetch-site') in {'cross-site', 'same-site'}):
                response = JSONResponse({'detail':'Same-origin access required'}, status_code=403)
            elif self.closed:
                response = JSONResponse({'detail':'Launcher session ended', 'code':'session_ended'}, status_code=503)
            elif reader or (safe_method and (path == '/' or path.startswith('/assets/'))):
                # The packaged UI and isolated renderer are immutable. Only API
                # responses contain workspace data and require the bearer token.
                response = await call_next(request)
            elif safe_method and path == '/launcher/signed-out':
                response = HTMLResponse('<!doctype html><html lang="en"><meta charset="utf-8">'
                    '<meta name="viewport" content="width=device-width"><title>Signed out</title>'
                    '<h1>Signed out</h1><p>Choose Open library in Offline Kit to sign in again.</p>'
                    '<p>Your saved library and preferences remain. Sign out does not eject the drive.</p></html>')
                response.headers['Content-Security-Policy'] = "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
            elif path == '/api/launcher/logout':
                scheme, _, token = request.headers.get('authorization', '').partition(' ')
                if request.method != 'POST':
                    response = JSONResponse({'detail':'Use POST to sign out'}, status_code=405, headers={'Allow':'POST'})
                elif origin != self.origin:
                    response = JSONResponse({'detail':'Same-origin access required'}, status_code=403)
                elif scheme.lower() != 'bearer' or not self.revoke(token):
                    response = JSONResponse({'detail':'Launcher credential expired or replaced'}, status_code=401)
                else:
                    response = JSONResponse({'revoked':True, 'scope':'all-browser-sessions'})
            elif path == '/launcher/bootstrap' and request.method in ('GET', 'HEAD'):
                response = HTMLResponse(_PAGE if request.method == 'GET' else '')
                response.headers['Content-Security-Policy'] = _CSP
            elif path == '/launcher/exchange' and request.method == 'POST':
                if origin != self.origin or request.headers.get('sec-fetch-site', 'same-origin') != 'same-origin':
                    response = JSONResponse({'detail':'Same-origin access required'}, status_code=403)
                else:
                    body = bytearray()
                    try:
                        async for chunk in request.stream():
                            body.extend(chunk)
                            if len(body) > 1024:
                                raise ValueError('oversize')
                        value = json.loads(body)
                        session = self.consume(value.get('token')) if isinstance(value, dict) else None
                    except (ValueError, UnicodeError):
                        session = None
                    if session is None:
                        response = JSONResponse({'detail':'Sign-in link expired or already used'}, status_code=401)
                    else:
                        response = JSONResponse({'session_token': session})
            else:
                scheme, _, token = request.headers.get('authorization', '').partition(' ')
                if scheme.lower() == 'bearer' and self.valid(token):
                    response = await call_next(request)
                else:
                    response = JSONResponse({'detail':'Open library from Offline Kit to sign in'}, status_code=401,
                                            headers={'X-Offline-Kit-Launcher':'1'})
            response.headers['Cache-Control'] = 'no-store'
            response.headers['Referrer-Policy'] = 'no-referrer'
            response.headers['X-Content-Type-Options'] = 'nosniff'
            if not reader:
                response.headers['X-Frame-Options'] = 'DENY'
            return response

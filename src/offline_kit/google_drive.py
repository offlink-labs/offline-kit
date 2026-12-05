"""Opt-in Drive copies. No network at construction/status; session-only OAuth."""
import base64
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import urlencode, urlsplit, parse_qs
from urllib.request import Request, build_opener, HTTPRedirectHandler

SCOPE = 'https://www.googleapis.com/auth/drive.file'
MAX_BYTES = 5_000_000
FORMATS = {
    '.doc': ('Docs', 'document', 'application/msword'),
    '.docx': ('Docs', 'document', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
    '.odt': ('Docs', 'document', 'application/vnd.oasis.opendocument.text'),
    '.xls': ('Sheets', 'spreadsheet', 'application/vnd.ms-excel'),
    '.xlsx': ('Sheets', 'spreadsheet', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
    '.ods': ('Sheets', 'spreadsheet', 'application/vnd.oasis.opendocument.spreadsheet'),
    '.ppt': ('Slides', 'presentation', 'application/vnd.ms-powerpoint'),
    '.pptx': ('Slides', 'presentation', 'application/vnd.openxmlformats-officedocument.presentationml.presentation'),
    '.odp': ('Slides', 'presentation', 'application/vnd.oasis.opendocument.presentation'),
}

class DriveError(Exception):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def google_request(url, data=None, token=None, content_type=None):
    headers = {'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if content_type:
        headers['Content-Type'] = content_type
    try:
        with build_opener(NoRedirect).open(Request(url, data=data, headers=headers), timeout=40) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError('oversize response')
        return json.loads(raw)
    except Exception:
        raise DriveError('Google request failed. Check your connection and Google Drive before retrying; a copy may already exist.') from None


class DriveConnection:
    def __init__(self, credentials_loader, transport=google_request):
        self.credentials_loader = credentials_loader
        self.transport = transport
        self.lock = threading.RLock()
        self.token = None
        self.expires = 0
        self.account = None
        self.pending = None
        self.error = None

    def status(self):
        with self.lock:
            connected = bool(self.token and time.time() < self.expires)
            return {'connected': connected, 'account': self.account if connected else None,
                    'pending': bool(self.pending), 'error': self.error}

    def disconnect(self):
        with self.lock:
            self.token = self.account = self.pending = None
            self.expires = 0
            self.error = None

    def connect(self):
        credentials = self.credentials_loader()
        client = credentials.get('installed', {})
        if not re.fullmatch(r'[A-Za-z0-9._-]+\.apps\.googleusercontent\.com', client.get('client_id', '')):
            raise DriveError('Google connection needs a Desktop app OAuth client. See the Google Drive setup guide.')
        with self.lock:
            if self.pending:
                raise DriveError('Google sign-in is already pending. Finish it or disconnect before retrying.')
            state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
            self.pending = state
            self.error = None
        connection = self
        class Callback(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass  # Never log OAuth callback codes.
            def setup(self):
                super().setup()
                self.connection.settimeout(5)
            def do_GET(self):
                query = parse_qs(urlsplit(self.path).query)
                supplied = query.get('state', [''])[0]
                if urlsplit(self.path).path != '/callback' or not hmac.compare_digest(supplied, state):
                    self.send_error(400, 'Invalid OAuth callback')
                    return
                with connection.lock:
                    valid = connection.pending == state
                if not valid:
                    self.send_error(400, 'Sign-in expired')
                    return
                try:
                    if 'error' in query or not query.get('code'):
                        raise DriveError('Google sign-in was cancelled or refused.')
                    form = {'client_id': client['client_id'], 'code': query['code'][0],
                            'code_verifier': verifier, 'redirect_uri': redirect,
                            'grant_type': 'authorization_code'}
                    if client.get('client_secret'):
                        form['client_secret'] = client['client_secret']
                    result = connection.transport('https://oauth2.googleapis.com/token',
                        urlencode(form).encode(), content_type='application/x-www-form-urlencoded')
                    if SCOPE not in result.get('scope', '').split():
                        raise DriveError('Google Drive file permission was not granted.')
                    token = result['access_token']
                    user = connection.transport('https://www.googleapis.com/drive/v3/about?fields=user(emailAddress)', token=token)
                    account = user['user']['emailAddress']
                    with connection.lock:
                        if connection.pending == state:
                            connection.token, connection.account = token, account
                            connection.expires = time.time() + min(int(result['expires_in']), 3600) - 30
                            connection.pending = None
                    message = b'Google Drive connected. Return to OFFLINE-KIT. No file has been uploaded.'
                except Exception:
                    with connection.lock:
                        if connection.pending == state:
                            connection.error = 'Google sign-in failed or was cancelled. Retry from the kit.'
                            connection.pending = None
                    message = b'Google sign-in failed or was cancelled. Return to OFFLINE-KIT to retry.'
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.end_headers()
                self.wfile.write(message)
        try:
            server = HTTPServer(('127.0.0.1', 0), Callback)
        except OSError:
            self.disconnect()
            raise DriveError('Cannot start local Google sign-in callback.') from None
        redirect = f'http://127.0.0.1:{server.server_port}/callback'
        server.timeout = 1
        def listen():
            try:
                deadline = time.time() + 300
                while time.time() < deadline:
                    with self.lock:
                        if self.pending != state:
                            break
                    server.handle_request()
            finally:
                server.server_close()
                with self.lock:
                    if self.pending == state:
                        self.pending = None
                        self.error = 'Google sign-in timed out. Retry to connect.'
        threading.Thread(target=listen, daemon=True).start()
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        return 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode({
            'client_id': client['client_id'], 'redirect_uri': redirect, 'response_type': 'code',
            'scope': SCOPE, 'state': state, 'code_challenge': challenge, 'code_challenge_method': 'S256',
            'access_type': 'online', 'prompt': 'select_account consent'})

    def upload(self, name, content, account):
        fmt = FORMATS.get(Path(name).suffix.lower())
        if not fmt or len(content) > MAX_BYTES:
            raise DriveError('Choose a supported Office file of 5 MB or less.')
        # Hold lock so account cannot switch during a confirmed upload.
        with self.lock:
            if not self.status()['connected'] or self.account != account:
                raise DriveError('Google account changed or expired. Reconnect and review the upload again.')
            boundary = 'offlinekit_' + secrets.token_hex(24)
            metadata = json.dumps({'name': Path(name).stem + ' (OFFLINE-KIT copy)',
                'mimeType': 'application/vnd.google-apps.' + fmt[1]}).encode()
            body = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode() + metadata +
                f'\r\n--{boundary}\r\nContent-Type: {fmt[2]}\r\n\r\n'.encode() + content +
                f'\r\n--{boundary}--\r\n'.encode())
            result = self.transport('https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id',
                body, token=self.token, content_type='multipart/related; boundary=' + boundary)
            file_id = result.get('id', '')
            if not re.fullmatch(r'[A-Za-z0-9_-]+', file_id):
                raise DriveError('Google returned an unexpected result. Check Drive before retrying.')
            return {'url': f'https://docs.google.com/{fmt[1]}/d/{file_id}/edit', 'id': file_id}

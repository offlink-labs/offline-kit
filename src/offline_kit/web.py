"""Loopback-only catalog API, bounded previews, and named Mac app handoffs."""
from contextlib import ExitStack, closing, contextmanager
import base64
import hmac
import http.client
import json
import plistlib
from xml.parsers.expat import ExpatError
import os
from pathlib import Path
import re
import secrets
import hashlib
import shutil
import sqlite3
import stat
import subprocess
import sys
import threading
import time
from urllib.parse import quote, unquote

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .google_drive import DriveConnection, DriveError, FORMATS as GOOGLE_FORMATS, MAX_BYTES as GOOGLE_MAX_BYTES
from scripts.storage import directory_identity, path_identity
from .browser_session import BrowserSessions, SessionStorageError, COOKIE_NAME, SESSION_SECONDS
from .ui_memory import UIMemory, MemoryErrorSafe, local_answer

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from catalog_visibility import visible_catalog_path
from manifest import load_manifest, ManifestError
from .content_catalog import load_catalog
from .content_plans import build_plan, legacy_view
from .content_install import InstallStore, BASE as CONTENT_STORE
from scripts.storage import WorkspaceGuard


ROOT = Path(__file__).resolve().parents[2]
APP_METADATA = json.loads((ROOT / 'config/app-metadata.json').read_text())
ALLOWED_KINDS = {'knowledge', 'repositories', 'projects', 'datasets', 'maps', 'media'}
from file_types import TEXT_EXTENSIONS as PREVIEW_EXTENSIONS, TEXT_NAMES as PREVIEW_NAMES
PREVIEW_FILE_LIMIT = 512_000
PREVIEW_TEXT_LIMIT = 64_000
VLC_MEDIA_EXTENSIONS = {
    '.mp3', '.m4a', '.flac', '.wav', '.ogg', '.opus', '.aac', '.aiff',
    '.mp4', '.mkv', '.mov', '.webm', '.avi', '.m4v',
}
DEFAULT_APP_PATHS = {
    'kiwix': Path('/Applications/Kiwix.app'),
    'vscode': Path('/Applications/Visual Studio Code.app'),
    'word': Path('/Applications/Microsoft Word.app'),
    'excel': Path('/Applications/Microsoft Excel.app'),
    'powerpoint': Path('/Applications/Microsoft PowerPoint.app'),
    'onlyoffice': Path('/Applications/ONLYOFFICE.app'),
    'libreoffice': Path('/Applications/LibreOffice.app'),
    'vlc': Path('/Applications/VLC.app'),
    'calibre': Path('/Applications/calibre.app/Contents/ebook-viewer.app'),
    'preview': Path('/System/Applications/Preview.app'),
}

# Developer ID bundle identifiers and signing teams for the supported Mac apps.
APP_SIGNERS = {
    'kiwix': ('self.Kiwix', 'L7HWM3SP3L'),
    'vscode': ('com.microsoft.VSCode', 'UBF8T346G9'),
    'word': ('com.microsoft.Word', 'UBF8T346G9'),
    'excel': ('com.microsoft.Excel', 'UBF8T346G9'),
    'powerpoint': ('com.microsoft.Powerpoint', 'UBF8T346G9'),
    'onlyoffice': ('asc.onlyoffice.ONLYOFFICE', '2WH24U26GJ'),
    'libreoffice': ('org.libreoffice.script', '7P5S3ZLCN7'),
    'vlc': ('org.videolan.vlc', '75GAHG3SZQ'),
    'calibre': ('com.calibre-ebook.ebook-viewer', 'NTY7FVCEKP'),
    'preview': ('com.apple.Preview', None),
}


def native_handoff(key, app_path, document_path=None):
    """Validate and optionally open via the same native file reference URL."""
    identifier, team = APP_SIGNERS[key]
    requirement = ('anchor apple' if key == 'preview' else 'anchor apple generic')
    if identifier:
        requirement += f' and identifier "{identifier}"'
    if team:
        requirement += f' and certificate leaf[subject.OU] = "{team}"'
    command = ['/usr/bin/osascript', '-l', 'JavaScript', str(SCRIPTS / 'mac_handoff.js'),
               str(app_path), requirement]
    if document_path is not None:
        command.append(str(document_path))
    try:
        subprocess.run(command, check=True, timeout=90, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 77:
            raise HTTPException(403, 'Application signature or publisher could not be verified') from None
        raise HTTPException(503, 'macOS could not complete the app handoff') from None
    except (OSError, subprocess.TimeoutExpired):
        raise HTTPException(503, 'macOS app verification is unavailable') from None


def choose_local_app():
    """Ask macOS for one app bundle without installing or launching it."""
    try:
        result = subprocess.run(
            ['/usr/bin/osascript', str(SCRIPTS / 'mac_choose_app.applescript')],
            check=True, capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise HTTPException(503, 'The macOS application browser is unavailable') from None
    return result.stdout.rstrip('\n')


def file_identity_path(fd):
    """macOS volfs resolves a file by volume and file ID, including after a rename."""
    st = os.fstat(fd)
    path = (Path('/.vol') / str(st.st_dev) / str(st.st_ino) if sys.platform == 'darwin'
            else Path('/proc') / str(os.getpid()) / 'fd' / str(fd))
    if not os.path.samestat(st, path.stat()):
        raise OSError('File identity unavailable')
    return path


CATEGORY_FORMATS = json.loads((ROOT / 'packages/contracts/category-formats.json').read_text())['categories']
CATEGORIES = tuple(CATEGORY_FORMATS)
IMPORT_FORMATS = {category: rule['extensions'] for category, rule in CATEGORY_FORMATS.items()}
READINESS = ('Ready offline', 'App needed', 'Limited support', 'Unavailable', 'Download needed')
CATALOG_FIELDS = ('id', 'path', 'name', 'kind', 'source_url', 'source_version', 'license',
                  'parse_status', 'indexed_at', 'source_id', 'source_verified_at', 'last_verified', 'duration_seconds')


def _app_version(path):
    """Read bounded bundle metadata without executing the app or following symlinks."""
    try:
        path = Path(path)
        # Normalize only macOS system aliases, retaining checks on all other components.
        for alias, target in [('/var/', '/private/var/'), ('/tmp/', '/private/tmp/')]:
            if sys.platform == 'darwin' and str(path).startswith(alias):
                path = Path(target + str(path)[len(alias):])
                break
        with ExitStack() as stack:
            fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
            stack.callback(os.close, fd)
            for part in (*path.parts[1:], 'Contents'):
                fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                stack.callback(os.close, fd)
            info = os.open('Info.plist', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            stack.callback(os.close, info)
            st = os.fstat(info)
            if not stat.S_ISREG(st.st_mode) or st.st_size > 1_000_000:
                return None
            with os.fdopen(os.dup(info), 'rb') as stream:
                raw = stream.read(1_000_001)
            if len(raw) > 1_000_000:
                return None
            data = plistlib.loads(raw)
            if not isinstance(data, dict):
                return None
            for key in ('CFBundleShortVersionString', 'CFBundleVersion'):
                value = data.get(key)
                if isinstance(value, str) and 0 < len(value.strip()) <= 100 and not any(ord(c) < 32 for c in value):
                    return value.strip()
    except (OSError, ValueError, TypeError, ExpatError, plistlib.InvalidFileException):
        pass
    return None


def _category_accepts(path, category):
    rule = CATEGORY_FORMATS[category]
    name = Path(path).name.lower()
    return name in rule['filenames'] or Path(name).suffix in rule['extensions']


def _internal_map_glyph(path, kind):
    """Map rendering glyphs are package assets, not Library files."""
    parts = Path(path).parts
    return (kind == 'maps' and len(parts) >= 3 and parts[0] == 'maps'
            and parts[-1].lower().endswith('.pbf')
            and any(part.lower() in {'fonts', 'text'} for part in parts[1:-1]))


def _category_directories(category):
    rule = CATEGORY_FORMATS[category]
    return rule.get('directories', [rule['directory']])


def _categories(path, kind):
    folders = [category for category in CATEGORY_FORMATS
               if any(path.startswith(directory + '/') for directory in _category_directories(category))]
    candidates = folders + _legacy_categories(path, kind)
    return list(dict.fromkeys(category for category in candidates if _category_accepts(path, category)))


def _legacy_categories(path, kind):
    """Legacy locations remain available through See more, subject to the format contract."""
    suffix = Path(path).suffix.lower()
    if suffix == '.zim':
        return ['Kiwix', 'Read']
    if kind in {'projects', 'repositories'} or path.startswith('knowledge/repos/'):
        return ['Repos']
    if kind == 'maps':
        return ['Maps']
    if suffix in {'.pkg', '.dmg', '.exe', '.msi', '.appimage'}:
        return ['Apps']
    if suffix in {'.mp3', '.m4a', '.flac', '.wav', '.ogg', '.opus', '.aac', '.aiff'}:
        return ['Music']
    if suffix in {'.mp4', '.mkv', '.mov', '.webm', '.avi', '.m4v'}:
        return ['Movies']
    if path.startswith(('knowledge/games/', 'media/games/')) or suffix in {'.rom', '.nes', '.sfc', '.gb', '.gbc', '.gba'}:
        return ['Games']
    if kind == 'knowledge' or suffix in {'.pdf', '.epub', '.txt', '.md', '.html', '.rst'}:
        return ['Docs', 'Read']
    return ['Docs']


def _catalog_select(con):
    columns = {row[1] for row in con.execute('PRAGMA table_info(files)')}
    return ','.join(f'files.{name}' if name in columns else f'NULL AS {name}' for name in CATALOG_FIELDS)


class LocateRequest(BaseModel):
    confirm: bool = False


class DeleteRequest(BaseModel):
    confirm: bool = False


class GoogleUploadRequest(BaseModel):
    confirm: bool = False
    sha256: str
    account: str


class HandoffRequest(BaseModel):
    app: str


class DownloadRequest(BaseModel):
    pack: str
    plan_id: str | None = None
    edition: str | None = None
    include_optional: bool = True
    confirm: bool = False
    max_bytes: int | None = None
    enable_kiwix: bool = False


class IndexRequest(BaseModel):
    confirm: bool = False


class ChatRequest(BaseModel):
    prompt: str
    conversation_id: str | None = None
    model: str | None = None


class RepositoryChatRequest(BaseModel):
    prompt: str
    repository_id: str
    model: str | None = None


class RuntimeRequest(BaseModel):
    confirm: bool = False
    model: str | None = None
    app_paths: dict[str, str] | None = None


class SettingsRequest(BaseModel):
    auto_save: bool | None = None
    retention_days: int | None = None
    display_name: str | None = None


def _root_identity(root: Path):
    try:
        return path_identity(root)
    except OSError:
        return None


def _open_root(root: Path, identity):
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            current = directory_identity(fd)
        except OSError:
            os.close(fd)
            raise
    except OSError as exc:
        raise HTTPException(503, 'SSD mount unavailable; restart service after remount') from exc
    if current != identity:
        os.close(fd)
        raise HTTPException(503, 'SSD mount changed; restart service')
    return fd


def _relative_parts(relative: str, kind: str, allowed_kinds=ALLOWED_KINDS):
    if not isinstance(relative, str) or '\\' in relative or '\x00' in relative:
        raise HTTPException(403, 'Catalog path is not allowed')
    parts = relative.split('/')
    if any(part in ('', '.', '..') for part in parts) or len(parts) < 2 or parts[0] != kind or kind not in allowed_kinds:
        raise HTTPException(403, 'Catalog path is not allowed')
    return parts


def _has_local_content(root: Path, identity, relative: str) -> bool:
    """Return whether a declared content folder contains a real local file."""
    allowed = {'knowledge', 'maps', 'datasets', 'models'}
    if not isinstance(relative, str) or '\\' in relative or '\x00' in relative:
        return False
    parts = relative.split('/')
    if any(part in ('', '.', '..') for part in parts) or parts[0] not in allowed:
        return False
    parent_fd = None
    try:
        parent_fd = _open_root(root, identity)
        for component in parts:
            next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                              dir_fd=parent_fd)
            os.close(parent_fd)
            parent_fd = next_fd
        visited = [0]

        def scan(directory_fd, depth):
            if visited[0] >= 10000:
                return False
            with os.scandir(directory_fd) as entries:
                for entry in entries:
                    visited[0] += 1
                    if visited[0] > 10000:
                        return False
                    try:
                        info = os.stat(entry.name, dir_fd=directory_fd, follow_symlinks=False)
                    except OSError:
                        continue
                    if (stat.S_ISREG(info.st_mode) and info.st_dev == identity[0] and
                            info.st_size > 0 and not entry.name.startswith('.') and
                            not entry.name.endswith('.part')):
                        return True
                    if depth < 6 and stat.S_ISDIR(info.st_mode) and info.st_dev == identity[0]:
                        try:
                            child_fd = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                               dir_fd=directory_fd)
                        except OSError:
                            continue
                        try:
                            if scan(child_fd, depth + 1):
                                return True
                        finally:
                            os.close(child_fd)
            return False

        return scan(parent_fd, 0)
    except (OSError, HTTPException):
        return False
    finally:
        if parent_fd is not None:
            os.close(parent_fd)


@contextmanager
def _item_file(root: Path, identity, relative: str, kind: str, allowed_kinds=ALLOWED_KINDS):
    """Open a catalog file through nofollow directory descriptors."""
    parts = _relative_parts(relative, kind, allowed_kinds)
    with ExitStack() as stack:
        parent_fd = _open_root(root, identity)
        stack.callback(os.close, parent_fd)
        try:
            for component in parts[:-1]:
                next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                  dir_fd=parent_fd)
                stack.callback(os.close, next_fd)
                parent_fd = next_fd
            file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                              dir_fd=parent_fd)
            stack.callback(os.close, file_fd)
            file_stat = os.fstat(file_fd)
        except OSError as exc:
            raise HTTPException(404, 'Catalog file unavailable or unsafe') from exc
        if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_dev != identity[0]:
            raise HTTPException(403, 'Catalog file is not a regular SSD file')
        yield file_fd, root.joinpath(*parts), file_stat


def _handoff_names(kind: str, relative: str):
    suffix = Path(relative).suffix.lower()
    if kind in {'knowledge', 'projects', 'repositories'}:
        if suffix == '.pdf':
            return ('preview',)
        if suffix in {'.epub', '.mobi'}:
            return ('calibre',)
    if kind == 'knowledge' and suffix == '.zim':
        return ('kiwix',)
    if (kind in {'projects', 'repositories'} or relative.startswith('knowledge/repos/')) and (suffix in PREVIEW_EXTENSIONS or Path(relative).name.lower() in PREVIEW_NAMES):
        return ('vscode',)
    if kind in {'projects', 'repositories'} and suffix in {'.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.odt', '.ods', '.odp'}:
        office_app = ('word' if suffix in {'.doc', '.docx', '.odt'} else
                      'excel' if suffix in {'.xls', '.xlsx', '.ods'} else 'powerpoint')
        return ('onlyoffice', 'libreoffice', office_app)
    if ((kind == 'knowledge' and relative.startswith(('knowledge/music/', 'knowledge/movies/'))) or kind == 'media') and suffix in VLC_MEDIA_EXTENSIONS:
        return ('vlc',)
    return ()


def _reveal_file(path: Path):
    subprocess.run(['/usr/bin/open', '-R', str(path)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)


def _validate_catalog_path(db: Path):
    try:
        root_stat = os.stat(db.parent.parent, follow_symlinks=False)
        index_stat = os.stat(db.parent, follow_symlinks=False)
        db_stat = os.stat(db, follow_symlinks=False)
        if (not stat.S_ISDIR(index_stat.st_mode) or not stat.S_ISREG(db_stat.st_mode)
                or root_stat.st_dev != index_stat.st_dev or root_stat.st_dev != db_stat.st_dev
                or db.resolve(strict=True) != db.parent.parent.resolve(strict=True) / 'index/catalog.sqlite'):
            raise HTTPException(503, 'Catalog path is unsafe')
    except (OSError, RuntimeError) as exc:
        raise HTTPException(503, 'Catalog unavailable; run make index') from exc


def _connect(db: Path):
    _validate_catalog_path(db)
    try:
        con = sqlite3.connect(f'file:{quote(str(db))}?mode=ro', uri=True)
        con.create_function('visible_catalog_path', 1, lambda path: int(visible_catalog_path(path)), deterministic=True)
        return con
    except sqlite3.Error as exc:
        raise HTTPException(503, 'Catalog unavailable') from exc


def _record(row):
    return dict(zip(('id', 'path', 'name', 'kind', 'source_url', 'source_version',
                     'license', 'parse_status', 'indexed_at'), row))


def protect_browser(app, login_password=None, login_output_fd=None, *, root=ROOT):
    sessions = BrowserSessions(root)
    password = login_password or secrets.token_urlsafe(24)
    authorization = b'Basic ' + base64.b64encode(('kit:' + password).encode())

    @app.on_event('startup')
    def show_local_login():
        if login_output_fd is not None:
            with os.fdopen(login_output_fd, 'w') as output:
                print(password, file=output)
        elif login_password is None and sys.stderr.isatty():
            print(f'OFFLINE-KIT browser login — username kit, password {password}', file=sys.stderr)

    @app.middleware('http')
    async def private_responses(request, call_next):
        supplied = request.headers.get('authorization', '').encode('latin-1')
        basic_login = hmac.compare_digest(supplied, authorization)
        token = request.cookies.get(COOKIE_NAME)
        # Never honor cached Basic credentials on a cross-site request. Cookie
        # authentication supplements (and does not replace) write CSRF checks.
        origin = request.headers.get('origin')
        cross_site = (request.headers.get('sec-fetch-site') == 'cross-site' or
                      (origin is not None and origin != f'{request.url.scheme}://{request.headers.get("host", "")}'))
        key = None
        try:
            if request.url.path == '/reader' and request.method in {'GET', 'HEAD'}:
                # Public immutable renderer only: never grant a session or expose book bytes.
                response = await call_next(request)
            elif cross_site:
                response = JSONResponse({'detail': 'Same-origin access required'}, status_code=403)
            else:
                if basic_login or token:
                    key = sessions.key()
                if basic_login or (key is not None and sessions.valid(token, key)):
                    response = await call_next(request)
                    response.set_cookie(COOKIE_NAME, sessions.issue(key), max_age=SESSION_SECONDS,
                                        httponly=True, samesite='strict', path='/',
                                        secure=request.url.scheme == 'https')
                else:
                    response = JSONResponse({'detail': 'Browser login required'}, status_code=401,
                                            headers={'WWW-Authenticate': 'Basic realm="OFFLINE-KIT"'})
        except SessionStorageError:
            response = JSONResponse({'detail': 'Local sign-in storage is unavailable. Check the drive and restart the app.'},
                                    status_code=503)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if request.url.path != '/reader':
            response.headers['X-Frame-Options'] = 'DENY'
        return response


def create_app(root: Path = ROOT, static_dir: Path | None = None,
               app_paths: dict[str, Path] | None = None, launcher=None, job_runner=None,
               answer_responder=None, model_probe=None, revealer=None, model_list_probe=None,
               login_password=None, login_output_fd=None):
    root = Path(root).absolute()
    identity = _root_identity(root)
    db = root / 'index/catalog.sqlite'
    static_dir = Path(static_dir) if static_dir else root / 'frontend/dist'
    default_apps = {name: Path(path) for name, path in (DEFAULT_APP_PATHS if app_paths is None else app_paths).items()
            if name in DEFAULT_APP_PATHS}
    def google_credentials():
        try:
            with _item_file(root, identity, 'runtime/google-client.json', 'runtime', {'runtime'}) as (fd, _, st):
                if st.st_size > 32_000:
                    raise ValueError('oversize')
                return json.loads(os.read(fd, 32_001))
        except (HTTPException, ValueError, OSError):
            raise DriveError('Google setup is incomplete. Add the Desktop OAuth client using the setup guide.') from None
    drive = DriveConnection(google_credentials)
    app_drive = drive
    reveal = revealer or _reveal_file
    csrf_token = secrets.token_urlsafe(32)
    memory = UIMemory(root)
    jobs = {}
    jobs_lock = threading.Lock()
    active = {'id': None}
    app = FastAPI(title='OFFLINE-KIT', docs_url=None, redoc_url=None)
    protect_browser(app, login_password, login_output_fd, root=root)
    app.state.google_drive = app_drive
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost'],
                       www_redirect=False)

    from .map_viewer import register_maps
    register_maps(app, root, identity, _item_file)
    from .regional_maps import register_regional_maps
    from .map_packages import register_region_packages
    def guard_map_root():
        fd = _open_root(root, identity)
        os.close(fd)
    from .map_search import register_map_search
    register_map_search(app, root, identity, _item_file)
    from .map_source_catalog import (CatalogError as MapSourceCatalogError,
                                    load_catalog as load_map_source_catalog,
                                    search_locations as search_map_locations,
                                    artifacts_for_location as map_artifacts_for_location)
    from .maps.downloads import register_map_downloads
    from .maps.admission import MapJobAdmission
    map_job_admission = MapJobAdmission(max_pending=1)

    def map_source_catalog():
        fd = _open_root(root, identity)
        os.close(fd)
        config_dir = root / 'config'
        path = config_dir / 'map-source-catalog.json'
        try:
            parent = os.lstat(config_dir)
            st = os.lstat(path)
            if (not stat.S_ISDIR(parent.st_mode) or parent.st_dev != identity[0] or
                    not stat.S_ISREG(st.st_mode) or st.st_dev != identity[0]):
                raise HTTPException(503, 'Map source catalog is unsafe')
            return load_map_source_catalog(path)
        except (OSError, MapSourceCatalogError) as exc:
            raise HTTPException(503, 'Map source catalog unavailable') from exc

    def guard_map_download_root():
        fd = _open_root(root, identity)
        os.close(fd)

    @app.get('/api/maps/sources/locations')
    def map_source_locations(q: str = Query('', max_length=160),
                             limit: int = Query(20, ge=1, le=100)):
        try:
            return {'locations': search_map_locations(q, limit, catalog=map_source_catalog())}
        except (ValueError, MapSourceCatalogError) as exc:
            raise HTTPException(503, 'Map source lookup unavailable') from exc

    @app.get('/api/maps/sources/locations/{location_id}/artifacts')
    def map_source_artifacts(location_id: str):
        try:
            return {'artifacts': map_artifacts_for_location(
                location_id, catalog=map_source_catalog())}
        except (ValueError, MapSourceCatalogError) as exc:
            raise HTTPException(503, 'Map source lookup unavailable') from exc

    @app.get('/api/maps/sources/artifacts/{artifact_id}')
    def map_source_artifact(artifact_id: str):
        catalog = map_source_catalog()
        matches = [item for item in catalog.get('artifacts', [])
                   if isinstance(item, dict) and item.get('id') == artifact_id]
        if len(matches) != 1:
            raise HTTPException(404, 'Map source artifact unavailable')
        return matches[0]

    @app.get('/api/health')
    def health():
        try:
            fd = _open_root(root, identity)
        except HTTPException:
            return {'status': 'mount_changed', 'read_only': True}
        else:
            os.close(fd)
        try:
            _validate_catalog_path(db)
        except HTTPException as exc:
            return {'status': 'catalog_unsafe' if exc.detail == 'Catalog path is unsafe' else 'catalog_missing',
                    'read_only': True}
        usage = shutil.disk_usage(root)
        result = {'status': 'ready', 'read_only': False,
                  'free_bytes': usage.free, 'total_bytes': usage.total, 'used_bytes': usage.used}
        state = model_state()
        result.update({'model': state['model'], 'model_available': state['model_available']})
        return result

    @app.get('/api/session')
    def session():
        return {'csrf_token': csrf_token}

    def require_write(request: Request):
        host = request.headers.get('host', '')
        if (request.headers.get('origin') != f'{request.url.scheme}://{host}' or
                request.headers.get('sec-fetch-site', 'same-origin') != 'same-origin' or
                not hmac.compare_digest(request.headers.get('x-csrf-token', ''), csrf_token)):
            raise HTTPException(403, 'Same-origin confirmation and session token required')
        fd = _open_root(root, identity)
        os.close(fd)

    register_region_packages(app, root, root_guard=guard_map_root,
                            identity=identity, open_file=_item_file,
                            map_source_catalog_loader=map_source_catalog,
                            require_write=require_write, admission=map_job_admission)
    # Register exact regional job routes before `/regions/{region_id}`.
    register_regional_maps(app, root, identity, _item_file, require_write=require_write)
    register_map_downloads(app, root, map_source_catalog,
                           require_write=require_write, root_guard=guard_map_download_root,
                           admission=map_job_admission)

    def guard_map_root():
        fd = _open_root(root, identity)
        os.close(fd)

    from .repository_browser import register_repositories
    register_repositories(app, root, guard_map_root, require_write)

    def memory_call(action, *args, **kwargs):
        fd = _open_root(root, identity)
        os.close(fd)
        try:
            return action(*args, **kwargs)
        except MemoryErrorSafe as exc:
            raise HTTPException(503, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    def configured_apps():
        prefs = memory_call(memory.runtime_preferences)
        discovered = dict(default_apps)
        if app_paths is None:
            # Apps belong to the current Mac/user, rather than the SSD's creator.
            for key, system_path in default_apps.items():
                user_path = (Path.home() / 'Applications/calibre.app/Contents/ebook-viewer.app'
                             if key == 'calibre' else Path.home() / 'Applications' / system_path.name)
                if app_available(user_path):
                    discovered[key] = user_path
        return {**discovered, **{key: Path(value) for key, value in prefs.get('app_paths', {}).items()
                                  if key in DEFAULT_APP_PATHS}}

    def app_available(path):
        if path is None:
            return False
        try:
            # macOS supplies /var and /tmp aliases; every other symlink is refused.
            system_aliases = {'/var': '/private/var', '/tmp': '/private/tmp'}
            return stat.S_ISDIR(os.lstat(path).st_mode) and all(
                not node.is_symlink() or (str(node) in system_aliases and
                    str(node.resolve(strict=True)) == system_aliases[str(node)]) for node in path.parents)
        except OSError:
            return False

    def validated_app_path(key: str, value: str) -> Path:
        path = Path(value)
        if key == 'calibre' and path.name == 'calibre.app':
            path = path / 'Contents/ebook-viewer.app'
        expected_name = DEFAULT_APP_PATHS[key].name
        if (not path.is_absolute() or '..' in path.parts or len(str(path)) > 4096 or
                '\x00' in value or path.name != expected_name or not app_available(path)):
            raise HTTPException(400, f'Choose an existing, non-symlink {expected_name} application folder')
        return path

    def model_state():
        selected = memory_call(memory.runtime_preferences).get('model', '')
        configured = ''
        try:
            with _item_file(root, identity, 'config/ai.json', 'config', {'config'}) as (fd, _, st):
                if st.st_size > 1_000_000:
                    raise ValueError('Oversized model configuration')
                rag = json.loads(os.read(fd, 1_000_001))['rag']
            if not isinstance(rag, dict) or rag.get('ollama_host') != '127.0.0.1:11434':
                raise ValueError('Local runtime configuration unavailable')
            model = rag.get('default_model')
            if not isinstance(model, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,199}', model):
                raise ValueError('Local model configuration unavailable')
            configured = model
        except (HTTPException, ValueError, KeyError, TypeError):
            pass
        selected = selected or configured
        models, available = [], False
        try:
            if model_list_probe is not None:
                models = model_list_probe()
            elif model_probe is not None:
                models = [selected] if selected and model_probe(selected) else []
                if not models:
                    raise ValueError('Local service unavailable')
            else:
                # Fixed loopback destination, bounded response, no redirect handling.
                with closing(http.client.HTTPConnection('127.0.0.1', 11434, timeout=.5)) as connection:
                    connection.request('GET', '/api/tags')
                    response = connection.getresponse()
                    raw = response.read(1_000_001)
                    if response.status != 200 or len(raw) > 1_000_000:
                        raise ValueError('Local service unavailable')
                    tags = json.loads(raw)
                models = [entry.get('name') for entry in tags.get('models', []) if isinstance(entry, dict)]
            if not isinstance(models, list):
                raise ValueError('Invalid model list')
            models = sorted({name for name in models if isinstance(name, str) and
                             re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,199}', name)})[:256]
            available = True
        except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException):
            models = []
        return {'model': selected, 'models': models, 'service_available': available,
                'model_available': bool(selected and selected in models)}

    @app.get('/api/runtime')
    def get_runtime():
        fd = _open_root(root, identity)
        os.close(fd)
        usage = shutil.disk_usage(root)
        try:
            _validate_catalog_path(db)
            catalog_status = 'ready'
        except HTTPException as exc:
            catalog_status = 'unsafe' if exc.detail == 'Catalog path is unsafe' else 'missing'
        return {**model_state(), 'apps': [
            {'id': key, 'name': {'kiwix':'Kiwix', 'vscode':'Visual Studio Code',
                                 'word':'Microsoft Word', 'excel':'Microsoft Excel', 'powerpoint':'Microsoft PowerPoint', 'onlyoffice':'ONLYOFFICE', 'libreoffice':'LibreOffice', 'vlc':'VLC', 'calibre':'Calibre E-book Viewer', 'preview':'Preview'}[key],
             'path': str(path), 'available': app_available(path)}
            for key, path in configured_apps().items()],
            'storage': {'free_bytes': usage.free, 'total_bytes': usage.total},
            'catalog_status': catalog_status}

    @app.put('/api/runtime')
    def put_runtime(data: RuntimeRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm changing local runtime settings')
        changes = {}
        if data.model is not None:
            if data.model not in model_state()['models']:
                raise HTTPException(400, 'Choose an installed local model; refresh runtime status')
            changes['model'] = data.model
        if data.app_paths is not None:
            if set(data.app_paths) - set(DEFAULT_APP_PATHS):
                raise HTTPException(400, 'Only registered app paths are supported')
            paths = {}
            for key, value in data.app_paths.items():
                path = validated_app_path(key, value)
                native_handoff(key, path)
                paths[key] = str(path)
            changes['app_paths'] = paths
        memory_call(memory.update_runtime_preferences, changes)
        return get_runtime()

    @app.post('/api/runtime/apps/{key}/browse')
    def browse_app_path(key: str, request: Request):
        require_write(request)
        if key not in DEFAULT_APP_PATHS:
            raise HTTPException(404, 'App is not configurable')
        selected = choose_local_app()
        if not selected:
            return {'cancelled': True}
        path = validated_app_path(key, selected)
        return {'cancelled': False, 'path': str(path)}

    @app.on_event('startup')
    def cleanup_ui_memory():
        # A missing or unsafe UI state directory must never be silently replaced.
        memory_call(memory.cleanup)

    @app.get('/api/settings')
    def get_settings():
        return memory_call(memory.settings)

    @app.put('/api/settings')
    def put_settings(data: SettingsRequest, request: Request):
        require_write(request)
        changes = data.model_dump(exclude_unset=True)
        return memory_call(memory.update_settings, **changes)

    @app.post('/api/settings/reset')
    def reset_settings(request: Request):
        require_write(request)
        return memory_call(memory.reset_settings)

    @app.post('/api/chat')
    def chat(data: ChatRequest, request: Request):
        require_write(request)
        fd = _open_root(root, identity)
        os.close(fd)
        selected_model = data.model or memory_call(memory.runtime_preferences).get('model')
        if selected_model and selected_model not in model_state()['models']:
            raise HTTPException(503, 'Selected local model unavailable; check runtime settings')
        try:
            answer, citations = local_answer(root, data.prompt, selected_model, responder=answer_responder)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        except MemoryErrorSafe as exc:
            raise HTTPException(503, str(exc)) from exc
        saved = memory_call(memory.save_exchange, data.prompt, answer, citations,
                            selected_model or 'local', data.conversation_id)
        return {'answer': answer, 'citations': citations, **saved}

    @app.post('/api/repositories/ask')
    def repository_chat(data: RepositoryChatRequest, request: Request):
        require_write(request)
        from .repository_library import lookup_repository
        record = lookup_repository(root, data.repository_id)
        if record['indexing_status'] != 'indexed':
            raise HTTPException(409, 'Index this repository before asking a scoped question.')
        fd = _open_root(root, identity)
        os.close(fd)
        selected_model = data.model or memory_call(memory.runtime_preferences).get('model')
        if selected_model and selected_model not in model_state()['models']:
            raise HTTPException(503, 'Selected local model unavailable; check runtime settings')
        try:
            answer, citations = local_answer(root, data.prompt, selected_model,
                responder=answer_responder, path_scope=record['path'] + '/')
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        except MemoryErrorSafe as exc:
            raise HTTPException(503, str(exc)) from exc
        # Scoped questions are intentionally transient until conversation records
        # can preserve their repository boundary on reopen.
        return {'answer': answer, 'citations': citations, 'conversation_id': None, 'saved': False}

    @app.get('/api/conversations')
    def conversations():
        return {'items': memory_call(memory.list_conversations)}

    @app.get('/api/conversations/{conversation_id}')
    def conversation(conversation_id: str):
        return memory_call(memory.get_conversation, conversation_id)

    @app.delete('/api/conversations/{conversation_id}')
    def delete_conversation(conversation_id: str, request: Request):
        require_write(request)
        memory_call(memory.delete_conversation, conversation_id)
        return {'status': 'deleted'}

    @app.delete('/api/memory')
    def delete_memory(request: Request):
        require_write(request)
        memory_call(memory.delete_memory)
        return {'status': 'deleted'}

    def content_catalog():
        fd = _open_root(root, identity)
        os.close(fd)
        config_dir = root / 'config'
        path = root / 'config/library-packs.json'
        try:
            parent = os.lstat(config_dir)
            st = os.lstat(path)
            if (not stat.S_ISDIR(parent.st_mode) or parent.st_dev != identity[0] or
                    not stat.S_ISREG(st.st_mode) or st.st_dev != identity[0]):
                raise HTTPException(503, 'Source registry is unsafe')
            return load_catalog(path)
        except (OSError, ManifestError, ValueError) as exc:
            raise HTTPException(503, 'Source registry unavailable') from exc

    def manifest():
        try:
            return legacy_view(content_catalog())
        except ValueError as exc:
            raise HTTPException(503, 'Source registry requires explicit edition selection') from exc

    def content_store():
        fd = _open_root(root, identity)
        os.close(fd)
        return InstallStore(root, WorkspaceGuard(root, require_mount=root == ROOT), expected_identity=identity)

    @app.get('/api/content/search')
    def discover_content(q: str = Query('', max_length=500), limit: int = Query(30, ge=1, le=100)):
        from .search_results import content_discovery
        try:
            return content_discovery(root, q, catalog=content_catalog(), limit=limit)
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(503, 'Content discovery unavailable') from exc

    @app.get('/api/library/packs')
    def installed_library(pack: str | None = None, q: str = '', offset: int = Query(0, ge=0),
                          limit: int = Query(50, ge=1, le=100)):
        from . import content_index
        try:
            store = content_store()
            state = content_index.snapshot(store)
            if db.exists():
                with closing(_connect(db)) as con:
                    result = content_index.read_library(con, state, pack=pack, query=q[:500])
            else:
                result = content_index.read_library(None, state, pack=pack, query=q[:500])
            lifecycle = store.read(f'{CONTENT_STORE}/index.json', {})
            running = False
            if state['packs']:
                try:
                    with store.locked(): pass
                except ValueError:
                    running = True
            result['index_state'] = ('running' if running else
                'failed' if lifecycle.get('state') == 'failed' else
                'completed' if result['index_current'] else 'pending')
            result['total'] = len(result['documents'])
            result['documents'] = result['documents'][offset:offset + limit]
            result['next_offset'] = offset + limit if offset + limit < result['total'] else None
            return result
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(503, 'Installed pack metadata unavailable; reconnect the drive and retry') from exc

    def receipt_paths():
        from . import content_index
        return set(content_index.provenance(content_index.snapshot(content_store())))

    @app.get('/api/content/plans/{plan_id}')
    def saved_content_plan(plan_id: str):
        try:
            return content_store().plan(plan_id)
        except (ValueError, OSError, RuntimeError) as exc:
            raise HTTPException(404, 'Saved content plan unavailable') from exc

    @app.get('/api/content/receipts/{receipt_id}')
    def content_receipt(receipt_id: str):
        try:
            return content_store().receipt(receipt_id)
        except (ValueError, OSError, RuntimeError) as exc:
            raise HTTPException(404, 'Installation receipt unavailable') from exc

    def asset_state():
        path = root / 'index/library-state.json'
        try:
            index_stat = os.lstat(path.parent)
            st = os.lstat(path)
            if (not stat.S_ISDIR(index_stat.st_mode) or index_stat.st_dev != identity[0] or
                    not stat.S_ISREG(st.st_mode) or st.st_dev != identity[0] or st.st_size > 4_000_000):
                return {}
            return json.loads(path.read_text()).get('assets', {})
        except (OSError, ValueError, AttributeError):
            return {}

    @app.get('/api/packs')
    def packs():
        catalog = content_catalog()
        try:
            registry = legacy_view(catalog)
        except ValueError as exc:
            raise HTTPException(503, 'Source registry requires explicit edition selection') from exc
        state = asset_state()
        result = []
        for pack in registry['packs']:
            plan = build_plan(catalog, [{'id':pack['id']}])
            assets = []
            content_paths = pack.get('hide_when_content_at', [])
            has_local_content = any(_has_local_content(root, identity, path) for path in content_paths)
            for source in registry['sources']:
                if source['pack'] != pack['id']:
                    continue
                record = state.get(source['id'], {})
                assets.append({'id': source['id'], 'edition': source.get('edition') or source.get('version'),
                    'license': source['license'], 'notice': source.get('notice'),
                    'estimated_bytes': source.get('estimated_bytes', source['max_bytes']),
                    'max_bytes': source['max_bytes'], 'destination': source['destination'],
                    'source_url': source['source_url'], 'source_page': source.get('source_page'),
                    'refresh_days': source.get('refresh_days'), 'publisher_sha256': source.get('publisher_sha256'),
                    'local_sha256': record.get('local_sha256'),
                    'publisher_sha256_verified': record.get('publisher_sha256_verified', False),
                    'checked_at': record.get('checked_at'),
                    'status': record.get('download_status', 'PLANNED'),
                    'downloaded_bytes': record.get('bytes') if record.get('download_status') == 'VERIFIED' else None,
                    'downloaded_at': record.get('retrieved_at') if record.get('download_status') == 'VERIFIED' else None})
            result.append({'id': pack['id'], 'description': pack['description'], 'assets': assets,
                'plan_id': plan['id'], 'storage_bytes':plan['storage_bytes'],
                'estimated_bytes': sum(a['estimated_bytes'] for a in assets),
                'max_bytes': plan['max_bytes'],
                'has_local_content': has_local_content})
        return {'packs': result}

    @app.put('/api/library/files')
    @app.put('/api/library/zim')
    async def import_zim(request: Request):
        """Copy one user-selected category file into the SSD library without overwriting."""
        require_write(request)
        try:
            filename = unquote(request.headers.get('x-file-name', ''), errors='strict')
        except UnicodeDecodeError as exc:
            raise HTTPException(400, 'Filename encoding is invalid') from exc
        # The browser supplies a filename, never a path. Keep it a single safe component.
        if (not filename or filename in {'.', '..'} or '/' in filename or '\\' in filename or
                '\x00' in filename or len(filename) > 240):
            raise HTTPException(400, 'Choose a file with a valid filename')
        if any(ord(char) < 32 for char in filename):
            raise HTTPException(400, 'Filename contains unsupported characters')
        category = 'Kiwix' if request.url.path.endswith('/zim') else request.headers.get('x-library-category', 'All')
        if category != 'All' and category not in IMPORT_FORMATS:
            raise HTTPException(400, 'Unknown library category')
        suffix = Path(filename).suffix.lower()
        allowed = IMPORT_FORMATS.get(category, {ext for values in IMPORT_FORMATS.values() for ext in values})
        if suffix not in allowed:
            raise HTTPException(400, 'File type is not supported by this category')
        if category == 'All':
            category = next(key for key in dict.fromkeys(('Kiwix', 'Apps', 'Music', 'Movies', 'Games', 'Read', 'Docs', 'Maps', 'Repos', *CATEGORIES)) if suffix in IMPORT_FORMATS[key])
        relative_folder = CATEGORY_FORMATS[category]['directory']
        declared = request.headers.get('content-length')
        try:
            expected = int(declared) if declared is not None else None
        except ValueError as exc:
            raise HTTPException(400, 'Invalid file size') from exc
        max_bytes = 100_000_000_000
        if expected is not None and (expected <= 0 or expected > max_bytes):
            raise HTTPException(413, 'File must be smaller than 100 GB')
        from .music_import import copy_upload, music_subfolder
        subfolder = request.headers.get('x-music-folder', '')
        if subfolder and category != 'Music':
            raise HTTPException(400, 'Folder imports are supported in Music')
        return await copy_upload(root, identity, relative_folder + music_subfolder(subfolder),
                                 filename, request, expected, max_bytes)

    def default_runner(kind, args, cancel, progress):
        if root != ROOT:
            raise RuntimeError('Web jobs require the tracked OFFLINE-KIT root')
        if kind == 'repository_clone':
            from .repository_library import clone_remote
            return bool(clone_remote(root, args['url'], args['name'], args['job_id'], cancel,
                                     progress, guard_map_root, args.get('commit')))
        if kind in {'index', 'repository_index'}:
            command = [sys.executable, str(SCRIPTS / 'index.py'), 'run']
        else:
            command = [sys.executable, str(SCRIPTS / 'library.py'), 'download', '--plan-id', args['plan_id'],
                       '--max-bytes', str(args['max_bytes'])]
            if args.get('enable_kiwix'):
                command.append('--enable-kiwix-download')
        process = subprocess.Popen(command, cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            while process.poll() is None:
                if cancel.is_set():
                    process.send_signal(2)
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                    return False
                if kind == 'download':
                    operation = content_store().read(f"{CONTENT_STORE}/operations/{args['plan_id']}.json", {})
                    completed = len(operation.get('assets', {}))
                    progress(completed)
                time.sleep(.2)
            return process.returncode == 0
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()

    def start_job(kind, args, total, frozen_plan=None):
        with jobs_lock:
            if active['id'] is not None:
                raise HTTPException(409, 'Another local job is running')
            if frozen_plan is not None:
                try:
                    store = content_store()
                    with store.locked(): store.save_plan(frozen_plan)
                except (ValueError, OSError, RuntimeError) as exc:
                    raise HTTPException(409, 'Content plan could not be saved; retry the local operation') from exc
            job_id = secrets.token_urlsafe(12)
            if kind == 'repository_clone':
                args = {**args, 'job_id': job_id}
            job = {'id': job_id, 'kind': kind, 'state': 'queued', 'progress': 0,
                   'done': 0, 'total': total, 'error': None}
            if frozen_plan is not None: job['plan_id'] = frozen_plan['id']
            jobs[job_id] = (job, threading.Event())
            active['id'] = job_id

        def run():
            record, cancel = jobs[job_id]
            try:
                with jobs_lock:
                    record['state'] = 'running'
                if kind in {'index', 'repository_index'}:
                    from .repository_library import set_index_status
                    set_index_status(root, args.get('repository_id'), 'indexing')
                def progress(done):
                    with jobs_lock:
                        record['done'] = min(done, total)
                        record['progress'] = round(100 * record['done'] / max(total, 1))
                success = (job_runner or default_runner)(kind, args, cancel, progress)
                if kind == 'download' and job_runner is None:
                    operation = content_store().read(f"{CONTENT_STORE}/operations/{args['plan_id']}.json", {})
                    record['installation_state'] = operation.get('state')
                    if operation.get('receipt_id'):
                        record['receipt_id'] = operation['receipt_id']
                with jobs_lock:
                    record['state'] = 'cancelled' if cancel.is_set() else ('completed' if success else 'failed')
                    if success and not cancel.is_set():
                        record['done'] = total
                        record['progress'] = 100
                    elif not cancel.is_set():
                        record['error'] = ({
                            'partial':'Required files installed; optional files failed. Review and retry the download.',
                            'projection_pending':'Files verified; local publication needs recovery. Retry the saved plan.'
                        }.get(record.get('installation_state')) or
                            'Local job failed; inspect source availability and retry.')
                if kind in {'index', 'repository_index'}:
                    from .repository_library import set_index_status
                    final_state = 'indexed' if success and not cancel.is_set() else 'failed'
                    set_index_status(root, args.get('repository_id'), final_state,
                                     None if final_state == 'indexed' else 'Indexing did not complete; retry it.')
            except Exception as exc:
                with jobs_lock:
                    record['state'] = 'cancelled' if cancel.is_set() else 'failed'
                    if not cancel.is_set():
                        from .repository_library import CloneFailure
                        record['error'] = str(exc) if isinstance(exc, CloneFailure) else 'Local job failed; check the drive and retry.'
                if kind in {'index', 'repository_index'}:
                    from .repository_library import set_index_status
                    set_index_status(root, args.get('repository_id'), 'failed', 'Indexing did not complete; retry it.')
            finally:
                with jobs_lock:
                    active['id'] = None
        threading.Thread(target=run, daemon=True).start()
        return dict(job)

    from .repository_library import register_clone_routes, register_search_route, lookup_repository
    register_clone_routes(app, root, guard_map_root, require_write, start_job)
    register_search_route(app, root)

    @app.post('/api/repositories/{repository_id}/index', status_code=202)
    def repository_index_job(repository_id: str, request: Request):
        require_write(request)
        lookup_repository(root, repository_id)
        with jobs_lock:
            if active['id'] is not None:
                existing = jobs[active['id']][0]
                if existing['kind'] in {'index', 'repository_index'}:
                    return dict(existing)
        return start_job('repository_index', {'repository_id': repository_id}, 1)

    @app.post('/api/jobs/download', status_code=202)
    def download_job(data: DownloadRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm the selected pack and network transfer')
        try:
            plan = build_plan(content_catalog(), [{'id':data.pack, **({'edition':data.edition} if data.edition else {})}],
                              include_optional=data.include_optional)
        except ValueError as exc:
            raise HTTPException(400, 'Choose a registered downloadable pack and edition') from exc
        if not plan['assets']:
            raise HTTPException(400, 'Choose a registered downloadable pack')
        if data.plan_id is not None and data.plan_id != plan['id']:
            raise HTTPException(409, 'The pack changed; review its current download plan')
        if any(e['asset']['connector']=='kiwix_zim' for e in plan['assets']) and not data.enable_kiwix:
            raise HTTPException(400, 'Kiwix edition requires separate confirmation')
        budget = data.max_bytes if data.max_bytes is not None else plan['max_bytes']
        if isinstance(budget, bool) or budget < plan['max_bytes'] or budget > 2_000_000_000:
            raise HTTPException(400, 'Transfer budget must cover the selected pack and be at most 2 GB')
        return start_job('download', {'pack':data.pack, 'plan_id':plan['id'], 'max_bytes':budget,
                         'source_ids':[e['asset'].get('legacy',{}).get('source_id',e['key']) for e in plan['assets']],
                         'enable_kiwix':data.enable_kiwix}, len(plan['assets']), frozen_plan=plan)

    @app.post('/api/jobs/index', status_code=202)
    def index_job(data: IndexRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm the local index update')
        with jobs_lock:
            if active['id'] is not None:
                existing = jobs[active['id']][0]
                if existing['kind'] == 'index':
                    return dict(existing)
        return start_job('index', {}, 1)

    @app.get('/api/jobs/{job_id}')
    def job_status(job_id: str):
        fd = _open_root(root, identity)
        os.close(fd)
        with jobs_lock:
            item = jobs.get(job_id)
            if item is None:
                raise HTTPException(404, 'Job not found')
            return dict(item[0])

    @app.post('/api/jobs/{job_id}/cancel')
    def cancel_job(job_id: str, request: Request):
        require_write(request)
        with jobs_lock:
            item = jobs.get(job_id)
            if item is None:
                raise HTTPException(404, 'Job not found')
            if item[0]['state'] in {'queued', 'running'}:
                item[1].set()
            return dict(item[0])

    def lookup(item_id: int):
        if item_id < 1:
            raise HTTPException(404, 'Item not found')
        fd = _open_root(root, identity)
        os.close(fd)
        with closing(_connect(db)) as con:
            try:
                row = con.execute('SELECT ' + _catalog_select(con) + ' FROM files WHERE id=? AND duplicate_of IS NULL AND visible_catalog_path(path)=1',
                    (item_id,)).fetchone()
            except sqlite3.Error as exc:
                raise HTTPException(503, 'Catalog requires reindexing') from exc
        if not row:
            raise HTTPException(404, 'Item not found')
        record = dict(zip(CATALOG_FIELDS, row))
        if record['path'].lower().startswith('maps/packages/'):
            raise HTTPException(404, 'Item not found')
        return record

    @app.get('/api/search')
    def search(q: str = Query('', max_length=200), kind: str = '', source: str = ''):
        fd = _open_root(root, identity)
        os.close(fd)
        tokens = re.findall(r'[^\W_]+', q, re.UNICODE)[:12]
        if kind and kind not in ALLOWED_KINDS:
            raise HTTPException(400, 'Unknown catalog kind')
        if not tokens:
            clauses = ['duplicate_of IS NULL', 'visible_catalog_path(path)=1', "path NOT LIKE 'maps/packages/%'"]
            params = []
            if kind:
                clauses.append('kind=?'); params.append(kind)
            if source:
                clauses.append('source_id=?'); params.append(source)
            with closing(_connect(db)) as con:
                try:
                    rows = con.execute('''SELECT id,path,name,kind,source_url,source_version,
                        license,parse_status,indexed_at FROM files WHERE ''' + ' AND '.join(clauses) +
                        ' ORDER BY name COLLATE NOCASE,id LIMIT 20', params).fetchall()
                except sqlite3.Error as exc:
                    raise HTTPException(503, 'Catalog requires reindexing') from exc
            return {'items': [_record(row) for row in rows]}
        match = ' OR '.join(f'"{token}"' for token in tokens)
        clauses = ["files_fts MATCH ?", "files.duplicate_of IS NULL", "visible_catalog_path(files.path)=1", "files.path NOT LIKE 'maps/packages/%'"]
        params = [match]
        if kind:
            clauses.append('files.kind=?'); params.append(kind)
        if source:
            clauses.append('files.source_id=?'); params.append(source)
        sql = '''SELECT files.id,files.path,files.name,files.kind,files.source_url,
            files.source_version,files.license,files.parse_status,files.indexed_at
            FROM files_fts JOIN files ON files.id=files_fts.rowid WHERE ''' + ' AND '.join(clauses) + \
            ' ORDER BY bm25(files_fts,5,2,1) LIMIT 20'
        with closing(_connect(db)) as con:
            try:
                rows = con.execute(sql, params).fetchall()
            except sqlite3.Error as exc:
                raise HTTPException(503, 'Catalog requires reindexing') from exc
        return {'items': [_record(row) for row in rows]}

    @app.get('/api/items/{item_id}')
    def item(item_id: int):
        return enrich(lookup(item_id))

    def enrich(record):
        record = dict(record)
        name = Path(record['path']).name.lower()
        record['preview_available'] = (record['parse_status'] == 'indexed' and
                                       (Path(name).suffix in PREVIEW_EXTENSIONS or name in PREVIEW_NAMES))
        apps = configured_apps()
        labels = {'kiwix': 'Open in Kiwix', 'vscode': 'Open in VS Code',
                  'word': 'Open in Word', 'excel': 'Open in Excel', 'powerpoint': 'Open in PowerPoint', 'onlyoffice': 'Open in ONLYOFFICE', 'libreoffice': 'Open in LibreOffice', 'vlc': 'Open in VLC', 'calibre': 'Open in Calibre', 'preview': 'Open in Preview'}
        record['reader_available'] = False
        record['handoffs'] = [{'app': name, 'label': labels[name],
                               'available': app_available(apps.get(name))}
                              for name in _handoff_names(record['kind'], record['path'])]
        record.update({'entry_type': 'file', 'categories': _categories(record['path'], record['kind']),
                       'size': None, 'locate_available': False, 'readiness': 'Unavailable',
                       'download_pack': None,
                       'delete_available': False,
                       'ready_action': 'File unavailable or unsafe. Reconnect the SSD or refresh the catalog.'})
        if record['kind'] in {'knowledge', 'maps', 'datasets'} and not record['path'].startswith('knowledge/repos/'):
            try:
                required_paths = {source['destination'] for source in manifest()['sources']} | receipt_paths()
                record['delete_available'] = record['path'] not in required_paths
            except HTTPException:
                pass
        record['app_state'] = 'Installer staged' if record['categories'] == ['Apps'] else None
        try:
            with _item_file(root, identity, record['path'], record['kind']) as (fd, _, st):
                record['size'] = st.st_size
                record['preview_available'] = (record['preview_available'] and st.st_size <= PREVIEW_FILE_LIMIT
                                               and b'\x00' not in os.read(fd, 1024))
        except HTTPException as exc:
            if exc.status_code == 503:
                raise
            record['preview_available'] = False
            record['handoffs'] = [{**value, 'available': False} for value in record['handoffs']]
            record['app_state'] = None
            if exc.status_code == 404 and not (root / record['path']).exists() and not (root / record['path']).is_symlink():
                try:
                    source = next((value for value in manifest()['sources'] if value['destination'] == record['path']), None)
                    if source:
                        record.update({'download_pack': source['pack'], 'readiness': 'Download needed',
                                       'ready_action': 'Registered content is absent. Review its pack before choosing an online transfer.'})
                except HTTPException:
                    pass
            return record
        record['locate_available'] = True
        record['reader_available'] = (Path(record['path']).suffix.lower() in {'.epub', '.mobi'} and
                                      record['size'] <= 32 * 1024 * 1024 and (static_dir / 'reader.html').is_file())
        handoff_ready = any(value['available'] for value in record['handoffs'])
        record['readiness'] = ('Ready offline' if record.get('reader_available') or record['preview_available'] or handoff_ready else
                               'App needed' if record['handoffs'] else 'Limited support')
        setup_actions = {
            'kiwix': 'Install or configure Kiwix to read this archive.',
            'vscode': 'Install or configure the code editor to open this item.',
            'onlyoffice': 'Install or configure ONLYOFFICE or LibreOffice to edit this office document.',
            'libreoffice': 'Install or configure LibreOffice to edit this office document.',
            'vlc': 'Install or configure VLC to play this media file.',
            'calibre': 'Install Calibre in Applications, then refresh this item. For a custom location, configure its E-book Viewer in Library → Apps.',
            'preview': 'Preview is included with macOS. Check its path in Library → Apps.',
        }
        record['ready_action'] = ('Read book in OFFLINK' if record.get('reader_available') else 'Text preview available' if record['preview_available'] else
            'Open with the detected local app' if handoff_ready else
            setup_actions.get(record['handoffs'][0]['app']) if record['handoffs'] else
            'Installer file only; this does not mean the app is installed. Installation is user-directed.' if record['app_state'] else
            'Metadata and file location are available. A viewer or player is not integrated for this format.')
        if record['readiness'] == 'Limited support' and (Path(name).suffix in PREVIEW_EXTENSIONS or name in PREVIEW_NAMES):
            record['ready_action'] = (
                f'This file exceeds the {PREVIEW_FILE_LIMIT:,}-byte text preview limit. Use Locate to open it in a local text reader.'
                if record['size'] > PREVIEW_FILE_LIMIT else
                'Text preview is unavailable because this file is not indexed as text or contains binary data. Refresh the catalog or use Locate.')
        return record

    def registered_inventory():
        """Known viewer registrations and staged installer records; never install or execute."""
        fd = _open_root(root, identity)
        os.close(fd)
        records, warnings = [], []
        for key, path in configured_apps().items():
            installed = app_available(path)
            metadata = APP_METADATA['apps'].get(key, {})
            records.append({'id': 'app:' + key, 'name': {'kiwix': 'Kiwix', 'vscode': 'Visual Studio Code',
                'word': 'Microsoft Word', 'excel': 'Microsoft Excel', 'powerpoint': 'Microsoft PowerPoint', 'onlyoffice': 'ONLYOFFICE', 'libreoffice': 'LibreOffice', 'vlc': 'VLC', 'calibre': 'Calibre E-book Viewer', 'preview': 'Preview'}[key],
                'entry_type': 'app', 'kind': 'apps', 'categories': ['Apps'], 'path': str(path),
                'source_id': 'configured-apps', 'source_url': metadata.get('website_url'),
                **metadata, 'source_version': _app_version(path) if installed else None,
                'source_verified_at': None, 'last_verified': None, 'size': None, 'parse_status': 'unsupported',
                'readiness': 'Ready offline' if installed else 'App needed',
                'app_state': 'Installed app' if installed else 'App needed',
                'download_app_url': (metadata.get('download_url') if not installed
                    and isinstance(metadata.get('download_url'), str)
                    and metadata['download_url'].startswith('https://') else None),
                'ready_action': 'Configured app detected. Open compatible content from Library.' if installed else 'Install this app separately, then refresh Library.',
                'locate_available': installed, 'preview_available': False, 'handoffs': []})
        staged_paths = {record.get('path') for record in records if record.get('entry_type') == 'installer'}
        installer_extensions = set(IMPORT_FORMATS['Apps']) - {'.app'}
        try:
            root_fd = _open_root(root, identity)
            try:
                installers_fd = os.open('installers', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
            finally:
                os.close(root_fd)
            try:
                staged_fd = os.open('staged', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=installers_fd)
            finally:
                os.close(installers_fd)
            try:
                with os.scandir(staged_fd) as entries:
                    for index, entry in enumerate(entries):
                        if index >= 256:
                            warnings.append('Staged installer listing is limited to the first 256 directory entries.')
                            break
                        relative_path = 'installers/staged/' + entry.name
                        if relative_path in staged_paths or Path(entry.name).suffix.lower() not in installer_extensions:
                            continue
                        try:
                            file_stat = os.stat(entry.name, dir_fd=staged_fd, follow_symlinks=False)
                        except OSError:
                            continue
                        if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_dev != identity[0]:
                            continue
                        records.append({'id': 'staged:' + hashlib.sha256(relative_path.encode()).hexdigest()[:24],
                            'name': entry.name, 'entry_type': 'installer', 'kind': 'apps', 'categories': ['Apps'],
                            'path': relative_path, 'source_id': 'local-staged', 'source_url': None,
                            'website_url': None, 'download_url': None, 'license_url': None,
                            'source_version': None, 'license': None, 'source_verified_at': None,
                            'last_verified': None, 'size': file_stat.st_size, 'parse_status': 'unsupported',
                            'readiness': 'Limited support', 'app_state': 'Installer staged',
                            'ready_action': 'Staged installer file only. Its source, license, and publisher verification are not recorded here; review before installation.',
                            'locate_available': True, 'preview_available': False, 'handoffs': []})
            finally:
                os.close(staged_fd)
        except (OSError, HTTPException):
            # Missing staged storage is a normal empty state; the registered
            # provisioning inventory below still reports independently.
            pass
        if not (root / 'config/provisioning.json').exists() and not (root / 'config/provisioning.json').is_symlink():
            return records, warnings
        try:
            with _item_file(root, identity, 'config/provisioning.json', 'config', {'config'}) as (fd, _, st):
                if st.st_size > 1_000_000:
                    raise ValueError('Oversized registry')
                manifest = json.loads(os.read(fd, 1_000_001))
            if not isinstance(manifest, dict) or manifest.get('schema_version') != 1 or not isinstance(manifest.get('artifacts'), list) or len(manifest['artifacts']) > 256:
                raise ValueError('Invalid registry')
            seen = set()
            for artifact in manifest['artifacts']:
                if not isinstance(artifact, dict) or artifact.get('kind') not in {'host_tool', 'runtime', 'application_installer'}:
                    continue
                key, path = artifact.get('id'), artifact.get('path')
                if not isinstance(key, str) or not re.fullmatch(r'[\w.-]{1,120}', key) or key in seen:
                    raise ValueError('Invalid registry ID')
                seen.add(key)
                if isinstance(path, str) and path.lower().startswith('maps/packages/'):
                    continue
                present, size = False, None
                if isinstance(path, str):
                    try:
                        with _item_file(root, identity, path, 'installers', {'installers'}) as (_, _, st):
                            present, size = True, st.st_size
                    except HTTPException as exc:
                        if exc.status_code == 503:
                            raise
                text_value = lambda field: artifact.get(field) if isinstance(artifact.get(field), str) else None
                blockers = artifact.get('readiness_blockers', [])
                blockers = [value for value in blockers if isinstance(value, str)][:5] if isinstance(blockers, list) else []
                metadata = APP_METADATA['installers'].get(key, {})
                records = [record for record in records if not (
                    record.get('entry_type') == 'installer' and record.get('source_id') == 'local-staged'
                    and record.get('path') == path)]
                records.append({'id': 'installer:' + key, 'name': key, 'entry_type': 'installer', 'kind': 'apps',
                    'categories': ['Apps'], 'path': path if isinstance(path, str) else None,
                    'source_id': 'provisioning', 'source_url': text_value('source_url'),
                    'app_id': text_value('app_id') if text_value('app_id') in DEFAULT_APP_PATHS else None,
                    'website_url': text_value('website_url') or metadata.get('website_url'),
                    'download_url': text_value('source_url') or metadata.get('download_url'),
                    'license_url': text_value('license_url'),
                    'source_version': text_value('version'), 'license': text_value('license'),
                    'source_verified_at': None, 'last_verified': None, 'size': size, 'parse_status': 'unsupported',
                    'readiness': 'Limited support' if present else 'Download needed',
                    'app_state': 'Installer staged' if present else 'Download needed',
                    'ready_action': ('Staged file only; installation and publisher verification are separate. ' if present else 'No safe staged installer is available. Review offline setup guidance. ') + ' '.join(blockers),
                    'locate_available': present, 'preview_available': False, 'handoffs': []})
        except (HTTPException, ValueError, TypeError, OSError):
            warnings.append('Staged installer inventory is unavailable or unsafe. Check the provisioning manifest.')
        staged_apps = {record.get('app_id') for record in records
                       if record.get('entry_type') == 'installer' and record.get('locate_available')}
        for record in records:
            if record.get('entry_type') == 'app' and (warnings or record['id'][4:] in staged_apps):
                record['download_app_url'] = None
        return records, warnings

    @app.get('/api/runtime/apps/{key}/setup')
    def app_setup(key: str):
        if key not in DEFAULT_APP_PATHS:
            raise HTTPException(404, 'App is not configurable')
        records, warnings = registered_inventory()
        metadata = APP_METADATA['apps'].get(key, {})
        url = metadata.get('download_url')
        return {'name': metadata.get('name', key), 'description': metadata.get('description'),
                'license': metadata.get('license'),
                'website_url': metadata.get('website_url'), 'license_url': metadata.get('license_url'),
                'download_url': url if isinstance(url, str) and url.startswith('https://') else None,
                'installers': [record for record in records
                               if record.get('app_id') == key and record.get('locate_available')],
                'warnings': warnings}

    @app.get('/api/registered/{record_id}')
    def registered_item(record_id: str):
        records, _ = registered_inventory()
        for record in records:
            if record['id'] == record_id:
                return record
        raise HTTPException(404, 'Registered item unavailable')

    @app.get('/api/categories')
    def category_inventory():
        """Global indexed membership; search filters never change category visibility."""
        fd = _open_root(root, identity)
        os.close(fd)
        counts = dict.fromkeys(CATEGORIES, 0)
        with closing(_connect(db)) as con:
            try:
                rows = con.execute("SELECT path,kind FROM files WHERE duplicate_of IS NULL AND visible_catalog_path(path)=1 AND path NOT LIKE 'maps/packages/%'")
                for path, kind in rows:
                    if _internal_map_glyph(path, kind):
                        continue
                    for category in _categories(path, kind):
                        counts[category] += 1
            except sqlite3.Error as exc:
                raise HTTPException(503, 'Catalog requires reindexing') from exc
        return {'categories': [
            {'name': category, 'count': counts[category],
             'visible': not rule.get('hide_when_empty', False) or counts[category] > 0}
            for category, rule in CATEGORY_FORMATS.items()]}

    @app.get('/api/catalog')
    def catalog(q: str = Query('', max_length=200), category: str = '', readiness: str = '',
                source: str = Query('', max_length=200), kind: str = '', scope: str = 'all',
                music_results: bool = False, unified: bool = False, sort: str = 'relevance',
                offset: int = Query(0, ge=0, le=1_000_000), limit: int = Query(24, ge=1, le=48)):
        fd = _open_root(root, identity)
        os.close(fd)
        if category and category not in CATEGORIES:
            raise HTTPException(400, 'Unknown catalog category')
        if scope not in {'all', 'folder'}:
            raise HTTPException(400, 'Unknown catalog scope')
        if scope == 'folder' and not category:
            raise HTTPException(400, 'Folder scope requires a category')
        if readiness and readiness not in READINESS:
            raise HTTPException(400, 'Unknown readiness filter')
        if kind and kind not in ALLOWED_KINDS:
            raise HTTPException(400, 'Unknown catalog kind')
        if sort not in {'relevance', 'title'}:
            raise HTTPException(400, 'Unknown search sort')
        if unified:
            from .search_results import search_results
            registered, warnings = registered_inventory()
            with closing(_connect(db)) as con:
                con.create_function('in_category', 3, lambda path, kind, category: int(category in _categories(path, kind)), deterministic=True)
                con.create_function('internal_map_glyph', 2, lambda path, kind: int(_internal_map_glyph(path, kind)), deterministic=True)
                try:
                    result = search_results(con, q=q, category=category, source=source, kind=kind,
                                            readiness=readiness, sort=sort, offset=offset, limit=limit,
                                            enrich=enrich, registered=registered, music=app.state.music,
                                            fields=CATALOG_FIELDS, select=_catalog_select(con))
                except sqlite3.Error as exc:
                    raise HTTPException(503, 'Catalog requires reindexing') from exc
            return {**result, 'warnings': warnings}
        tokens = re.findall(r'[^\W_]+', q, re.UNICODE)[:12]
        clauses, params = ['files.duplicate_of IS NULL', 'visible_catalog_path(files.path)=1', "files.path NOT LIKE 'maps/packages/%'", 'internal_map_glyph(files.path,files.kind)=0'], []
        if kind:
            clauses.append('files.kind=?'); params.append(kind)
        if source:
            clauses.append("COALESCE(files.source_id,'local')=?"); params.append(source)
        if category:
            clauses.append('in_category(files.path,files.kind,?)=1'); params.append(category)
        if scope == 'folder':
            directories = _category_directories(category)
            clauses.append('(' + ' OR '.join('files.path LIKE ?' for _ in directories) + ')')
            params.extend(directory + '/%' for directory in directories)
        join, excerpt, order = '', "''", 'files.name COLLATE NOCASE,files.id'
        if tokens:
            clauses.append('files_fts MATCH ?'); params.append(' OR '.join(f'"{token}"' for token in tokens))
            join = ' JOIN files_fts ON files.id=files_fts.rowid'
            excerpt, order = "snippet(files_fts,2,'','',' … ',24)", 'bm25(files_fts,5,2,1),files.id'
        elif q.strip():
            clauses.append('0')
        with closing(_connect(db)) as con:
            con.create_function('in_category', 3, lambda path, kind, category: int(category in _categories(path, kind)), deterministic=True)
            con.create_function('internal_map_glyph', 2, lambda path, kind: int(_internal_map_glyph(path, kind)), deterministic=True)
            try:
                # Music search has its own canonical results and playback actions.
                # Keep generic Library file actions available (including VLC).
                if music_results and con.execute("SELECT 1 FROM sqlite_master WHERE name='music_tracks'").fetchone():
                    clauses.append('files.path NOT IN (SELECT relative_path FROM music_tracks)')
                sql = 'SELECT ' + _catalog_select(con) + ',' + excerpt + ' FROM files' + join + ' WHERE ' + ' AND '.join(clauses) + ' ORDER BY ' + order + ' LIMIT 101 OFFSET ?'
                rows = con.execute(sql, (*params, offset)).fetchall()
                sources = [row[0] for row in con.execute("SELECT DISTINCT COALESCE(source_id,'local') FROM files WHERE duplicate_of IS NULL AND visible_catalog_path(path)=1 AND path NOT LIKE 'maps/packages/%' ORDER BY 1 LIMIT 1000")]
            except sqlite3.Error as exc:
                raise HTTPException(503, 'Catalog requires reindexing') from exc
        items, processed = [], 0
        for row in rows[:100]:
            processed += 1
            record = enrich(dict(zip(CATALOG_FIELDS, row[:-1])))
            record['excerpt'] = row[-1][:500] if record['parse_status'] == 'indexed' else ''
            if readiness and record['readiness'] != readiness:
                continue
            items.append(record)
            if len(items) == limit:
                break
        registered, warnings = registered_inventory()
        registered = [record for record in registered if (scope == 'all' or category == 'Apps') and (not category or (category == 'Apps' or (record.get('path') and _category_accepts(record['path'], category)))) and (not category or category == 'Apps') and not kind
                      and (not source or record['source_id'] == source)
                      and (not readiness or record['readiness'] == readiness)
                      and (not q.strip() or any(token.lower() in (record['name'] + ' ' + (record['path'] or '')).lower() for token in tokens))]
        return {'items': items, 'registered_items': registered if offset == 0 else [],
                'next_offset': offset + processed if processed < len(rows) else None,
                'sources': sorted(set(sources) | {'configured-apps', 'provisioning'}), 'warnings': warnings}

    def reveal_checked(path, before):
        try:
            current = os.stat(path, follow_symlinks=False)
            if (current.st_dev, current.st_ino) != (before.st_dev, before.st_ino):
                raise HTTPException(409, 'File changed before locating')
            reveal(path)
        except (OSError, subprocess.SubprocessError) as exc:
            raise HTTPException(503, 'Finder could not reveal this item') from exc

    @app.post('/api/items/{item_id}/locate')
    def locate_item(item_id: int, data: LocateRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm opening Finder')
        record = lookup(item_id)
        with _item_file(root, identity, record['path'], record['kind']) as (_, path, st):
            reveal_checked(path, st)
        return {'status': 'located'}

    @app.delete('/api/items/{item_id}')
    def delete_item(item_id: int, data: DeleteRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm deleting this file from the SSD')
        record = lookup(item_id)
        allowed_kinds = {'knowledge', 'maps', 'datasets'}
        if record['kind'] not in allowed_kinds or record['path'].startswith('knowledge/repos/'):
            raise HTTPException(403, 'This product or project file is protected')
        if record['path'] in ({source['destination'] for source in manifest()['sources']} | receipt_paths()):
            raise HTTPException(403, 'Registered library content is protected')
        parts = _relative_parts(record['path'], record['kind'], allowed_kinds)
        parent_fd = _open_root(root, identity)
        try:
            for component in parts[:-1]:
                next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                  dir_fd=parent_fd)
                os.close(parent_fd)
                parent_fd = next_fd
            try:
                file_stat = os.stat(parts[-1], dir_fd=parent_fd, follow_symlinks=False)
            except OSError as exc:
                raise HTTPException(404, 'File is no longer available') from exc
            if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_dev != identity[0]:
                raise HTTPException(403, 'Only regular files stored on the SSD can be deleted')
            try:
                os.unlink(parts[-1], dir_fd=parent_fd)
            except OSError as exc:
                raise HTTPException(503, 'Could not delete the file from the SSD') from exc
        finally:
            os.close(parent_fd)
        return {'status': 'deleted', 'path': record['path']}

    @app.post('/api/registered/{record_id}/locate')
    def locate_registered(record_id: str, data: LocateRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm opening Finder')
        record = registered_item(record_id)
        if not record['locate_available']:
            raise HTTPException(404, 'Registered item unavailable')
        if record['entry_type'] == 'installer':
            with _item_file(root, identity, record['path'], 'installers', {'installers'}) as (_, path, st):
                reveal_checked(path, st)
        else:
            path = configured_apps()[record_id.split(':', 1)[1]]
            try:
                st = os.lstat(path)
            except OSError as exc:
                raise HTTPException(404, 'App unavailable') from exc
            if not stat.S_ISDIR(st.st_mode):
                raise HTTPException(404, 'App unavailable')
            reveal_checked(path, st)
        return {'status': 'located'}

    def home_item(item_id):
        record = item(item_id)
        # Readiness requires a safe, present file and an implemented local action.
        with _item_file(root, identity, record['path'], record['kind']) as (fd, _, file_stat):
            preview_ready = (record['preview_available'] and file_stat.st_size <= PREVIEW_FILE_LIMIT
                             and b'\x00' not in os.read(fd, 1024))
        handoff_ready = any(value['available'] for value in record['handoffs'])
        record['readiness'] = ('Ready offline' if record.get('reader_available') or preview_ready or handoff_ready else
                               'App needed' if record['handoffs'] else 'Limited support')
        record['ready_action'] = 'Read book in OFFLINK' if record.get('reader_available') else 'Text preview available' if preview_ready else (
            'Local app available' if handoff_ready else 'Metadata available')
        return record

    @app.get('/api/home')
    def home():
        fd = _open_root(root, identity)
        os.close(fd)
        with closing(_connect(db)) as con:
            try:
                candidates = con.execute("SELECT id FROM files WHERE duplicate_of IS NULL AND visible_catalog_path(path)=1 AND path NOT LIKE 'maps/packages/%' "
                                         'ORDER BY indexed_at DESC,id DESC LIMIT 60').fetchall()
            except sqlite3.Error as exc:
                raise HTTPException(503, 'Catalog requires reindexing') from exc
        ready = []
        for (item_id,) in candidates:
            try:
                record = home_item(item_id)
            except HTTPException as exc:
                if exc.status_code == 503:
                    raise
                continue
            if record['readiness'] == 'Ready offline':
                ready.append(record)
            if len(ready) == 6:
                break
        recent = []
        memory_error = None
        settings = None
        try:
            settings = memory_call(memory.settings)
            for activity in memory_call(memory.list_recent):
                try:
                    record = home_item(activity['item_id'])
                except HTTPException as exc:
                    if exc.status_code == 503:
                        raise
                    continue
                # Reindexing can reuse an ID; never resume a different file.
                if memory.item_key(record['path']) != activity['id']:
                    continue
                recent.append({**record, 'viewed_at': activity['created_at']})
                if len(recent) == 3:
                    break
        except HTTPException:
            memory_error = 'Recent history unavailable. Check local memory in Settings.'
        return {'ready': ready, 'recent': recent, 'settings': settings, 'memory_error': memory_error}

    @app.post('/api/items/{item_id}/recent')
    def record_recent(item_id: int, request: Request):
        require_write(request)
        record = home_item(item_id)
        return {'saved': memory_call(memory.record_recent, item_id, record['path'])}

    @app.get('/api/items/{item_id}/preview')
    def preview(item_id: int):
        record = lookup(item_id)
        name = Path(record['path']).name.lower()
        if record['parse_status'] != 'indexed' or (Path(name).suffix not in PREVIEW_EXTENSIONS and name not in PREVIEW_NAMES):
            raise HTTPException(415, 'Preview is not supported for this format')
        with _item_file(root, identity, record['path'], record['kind']) as (fd, _, file_stat):
            if file_stat.st_size > PREVIEW_FILE_LIMIT:
                raise HTTPException(413, 'File is too large to preview')
            raw = os.read(fd, PREVIEW_TEXT_LIMIT + 1)
        if b'\x00' in raw[:1024]:
            raise HTTPException(415, 'Binary file preview is not supported')
        return {'text': raw[:PREVIEW_TEXT_LIMIT].decode('utf-8', errors='replace'),
                'truncated': len(raw) > PREVIEW_TEXT_LIMIT or file_stat.st_size > PREVIEW_TEXT_LIMIT}

    @app.get('/api/google/status')
    def google_status():
        return drive.status()

    @app.post('/api/google/connect')
    def google_connect(data: DeleteRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm connecting to Google')
        try:
            return {'url': drive.connect()}
        except DriveError as exc:
            raise HTTPException(400, str(exc)) from None

    @app.post('/api/google/disconnect')
    def google_disconnect(request: Request):
        require_write(request)
        drive.disconnect()
        return {'connected': False}

    def google_file(item_id):
        record = lookup(item_id)
        if record['kind'] not in {'projects', 'repositories'} or Path(record['path']).suffix.lower() not in GOOGLE_FORMATS:
            raise HTTPException(400, 'This file type is not supported for Google copies')
        with _item_file(root, identity, record['path'], record['kind']) as (fd, _, st):
            if st.st_size > GOOGLE_MAX_BYTES:
                raise HTTPException(413, 'Google copies currently support files up to 5 MB')
            raw = os.read(fd, GOOGLE_MAX_BYTES + 1)
            if len(raw) > GOOGLE_MAX_BYTES:
                raise HTTPException(413, 'File exceeds 5 MB')
        return record, raw

    @app.post('/api/items/{item_id}/google/preview')
    def google_preview(item_id: int, request: Request):
        require_write(request)
        record, raw = google_file(item_id)
        status = drive.status()
        if not status['connected']:
            raise HTTPException(409, 'Connect Google Drive before reviewing an upload')
        return {'name': Path(record['path']).name, 'size': len(raw),
                'sha256': hashlib.sha256(raw).hexdigest(), 'account': status['account'],
                'app': GOOGLE_FORMATS[Path(record['path']).suffix.lower()][0]}

    @app.post('/api/items/{item_id}/google/upload')
    def google_upload(item_id: int, data: GoogleUploadRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm uploading this file to Google Drive')
        record, raw = google_file(item_id)
        if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), data.sha256):
            raise HTTPException(409, 'File changed. Review the upload again')
        try:
            return drive.upload(Path(record['path']).name, raw, data.account)
        except DriveError as exc:
            raise HTTPException(502, str(exc)) from None

    @app.post('/api/items/{item_id}/open')
    def open_item(item_id: int, handoff: HandoffRequest, request: Request):
        host = request.headers.get('host', '')
        if request.headers.get('origin') != f'{request.url.scheme}://{host}' or request.headers.get('sec-fetch-site', 'same-origin') != 'same-origin':
            raise HTTPException(403, 'Cross-origin app handoff refused')
        if not hmac.compare_digest(request.headers.get('x-csrf-token', ''), csrf_token):
            raise HTTPException(403, 'Invalid app handoff token')
        record = lookup(item_id)
        if handoff.app not in _handoff_names(record['kind'], record['path']):
            raise HTTPException(400, 'App is not allowed for this item')
        with _item_file(root, identity, record['path'], record['kind']) as (fd, _, _):
            open_document(handoff.app, fd)
        return {'status': 'opened', 'app': handoff.app, 'item_id': item_id}

    def open_document(app_name, document_fd):
        app_path = configured_apps().get(app_name)
        if not app_available(app_path):
            raise HTTPException(503, 'Requested app is not installed')
        try:
            app_fd = os.open(app_path, os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                app_reference = file_identity_path(app_fd)
                document_reference = file_identity_path(document_fd)
                if launcher is None:
                    native_handoff(app_name, app_reference, document_reference)
                else:
                    launcher(app_reference, document_reference)
            finally:
                os.close(app_fd)
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise HTTPException(503, 'App handoff failed') from exc

    from .reader import register_reader
    register_reader(app, root, identity, _item_file, lookup, require_write, memory_call, memory, static_dir)

    from .music import register_music
    register_music(app, root, identity, _item_file, guard_map_root, require_write)
    from .music_personal import register_music_personal
    register_music_personal(app, memory, memory_call, require_write, app.state.music)

    @app.post('/api/music/tracks/{track_id}/open-vlc')
    def open_music(track_id: str, request: Request):
        require_write(request)
        with app.state.music.open_track(track_id) as (row, fd, _, _):
            if 'vlc' not in _handoff_names('knowledge', row['relative_path']):
                raise HTTPException(400, 'VLC cannot open this track format')
            open_document('vlc', fd)
        return {'status': 'opened', 'app': 'vlc'}

    @app.post('/api/music/tracks/{track_id}/locate')
    def locate_music(track_id: str, data: LocateRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm opening Finder')
        with app.state.music.open_track(track_id) as (_, _, path, info):
            reveal_checked(path, info)
        return {'status': 'located'}

    @app.get('/')
    def home(request: Request):
        index = static_dir / 'index.html'
        if not index.is_file():
            return JSONResponse({'detail': 'UI bundle missing; run make ui-build'}, status_code=503)
        return FileResponse(index, headers={'Cache-Control': 'no-store',
            'Content-Security-Policy': f"default-src 'self'; frame-src http://localhost:{request.url.port or 80} http://127.0.0.1:{request.url.port or 80}; connect-src 'self'; img-src 'self' data: blob:; style-src 'self'; style-src-attr 'unsafe-inline'; worker-src 'self' blob:; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})

    app.mount('/assets', StaticFiles(directory=static_dir / 'assets', check_dir=False), name='assets')
    return app


_login_fd = os.environ.pop('OFFLINE_KIT_LOGIN_OUTPUT_FD', None)
app = create_app(login_output_fd=int(_login_fd) if _login_fd is not None else None)

"""Loopback-only catalog API, bounded previews, and named Mac app handoffs."""
from contextlib import ExitStack, closing, contextmanager
import fcntl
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
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .google_drive import DriveConnection, DriveError, FORMATS as GOOGLE_FORMATS, MAX_BYTES as GOOGLE_MAX_BYTES
from scripts.storage import StorageError, directory_identity, path_identity
from .conversation import SourceScope, ConversationContext, resolve_question, next_context
from . import library_lookup
from .content_evidence import Evidence
from .browser_session import BrowserLogin
from .game_player import launch_game, verified_core
from .ui_memory import UIMemory, MemoryErrorSafe, local_answer
from .runtime_context import RuntimeContext, packaged_route_allowed
from .paths import PathError, Paths, checkout_guard, writer_paths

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
    'retroarch': Path('/Applications/RetroArch.app'),
    'kiwix': Path('/Applications/Kiwix.app'),
    'vscode': Path('/Applications/Visual Studio Code.app'),
    'opencode': Path('/Applications/OpenCode.app'),
    'zed': Path('/Applications/Zed.app'),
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
    'retroarch': ('com.libretro.dist.RetroArch', 'UK699V5ZS8'),
    'kiwix': ('self.Kiwix', 'L7HWM3SP3L'),
    'vscode': ('com.microsoft.VSCode', 'UBF8T346G9'),
    'opencode': ('ai.opencode.desktop', '5NZ4Q7NXJ4'),
    'zed': ('dev.zed.Zed', None),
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


# These fields are inputs to the evidence check only. Never serialize them.
_ORIGIN_FIELDS = CATALOG_FIELDS + ('sha256', 'size', 'modified_ns')


def _catalog_select(con, fields=CATALOG_FIELDS):
    columns = {row[1] for row in con.execute('PRAGMA table_info(files)')}
    return ','.join(f'files.{name}' if name in columns else f'NULL AS {name}' for name in fields)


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


class LibrarySelection(BaseModel):
    selection: str = Field(max_length=65536)
    us_use: bool = Field(False, strict=True)


class DownloadRequest(BaseModel):
    pack: str
    plan_id: str | None = None
    edition: str | None = None
    include_optional: bool = Field(True, strict=True)
    confirm: bool = Field(False, strict=True)
    max_bytes: int | None = Field(None, strict=True)
    enable_kiwix: bool = Field(False, strict=True)


class OnboardingEventRequest(BaseModel):
    action: str = Field(min_length=1, max_length=16)
    proof: str | None = Field(default=None, max_length=256)


class IndexRequest(BaseModel):
    confirm: bool = False


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    model: str | None = None


    requirement_mode: bool = False
    reset_context: bool = False
    scope: SourceScope | None = None
    session_context: ConversationContext | None = None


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
    if kind == 'knowledge' and relative.startswith('knowledge/games/') and suffix in {'.gb', '.gbc'}:
        return ('retroarch',)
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


class CatalogUnavailable(HTTPException):
    def __init__(self, code, detail):
        super().__init__(503, detail)
        self.code = code


def _catalog_sql_error(exc):
    code = getattr(exc, 'sqlite_errorcode', 0) & 0xff
    if code == sqlite3.SQLITE_ERROR:
        return CatalogUnavailable('catalog_incompatible', 'Catalog schema requires reindexing')
    return CatalogUnavailable('catalog_unreadable', 'Catalog could not be read')


def _validate_catalog_path(db: Path):
    unsafe = CatalogUnavailable('catalog_unsafe', 'Catalog path is unsafe')
    try:
        root_stat = os.stat(db.parent.parent, follow_symlinks=False)
        index_stat = os.stat(db.parent, follow_symlinks=False)
        if not stat.S_ISDIR(index_stat.st_mode) or root_stat.st_dev != index_stat.st_dev:
            raise unsafe
        db_stat = os.stat(db, follow_symlinks=False)
        if (not stat.S_ISREG(db_stat.st_mode) or root_stat.st_dev != db_stat.st_dev
                or db.resolve(strict=True) != db.parent.parent.resolve(strict=True) / 'index/catalog.sqlite'):
            raise unsafe
    except FileNotFoundError as exc:
        raise CatalogUnavailable('catalog_missing', 'Catalog unavailable; run make index') from exc
    except OSError as exc:
        raise CatalogUnavailable('catalog_unreadable', 'Catalog could not be read') from exc
    except RuntimeError as exc:
        raise unsafe from exc


def _connect(db: Path):
    _validate_catalog_path(db)
    try:
        con = sqlite3.connect(f'file:{quote(str(db))}?mode=ro', uri=True, timeout=1)
        con.create_function('visible_catalog_path', 1, visible_catalog_path, deterministic=True)
        return con
    except sqlite3.Error as exc:
        raise _catalog_sql_error(exc) from exc


def _catalog_status(con):
    try:
        # These columns are used unconditionally by Home and Library/Search.
        # Older catalogs may omit optional metadata projected by _catalog_select.
        con.execute('SELECT id, path, name, kind, indexed_at, duplicate_of, source_id FROM files LIMIT 0')
        # Exercise FTS even on an empty catalog, including its backing index.
        con.execute("SELECT snippet(files_fts,2,'','','',1) FROM files_fts "
                    "WHERE files_fts MATCH ? LIMIT 1", ('"offlinkreadinessprobe"',)).fetchone()
        return 'ready' if con.execute('SELECT 1 FROM files LIMIT 1').fetchone() else 'catalog_empty'
    except sqlite3.Error as exc:
        raise _catalog_sql_error(exc) from exc


def _record(row):
    return dict(zip(('id', 'path', 'name', 'kind', 'source_url', 'source_version',
                     'license', 'parse_status', 'indexed_at'), row))


def protect_browser(app, login_password=None, login_output_fd=None, *, root=ROOT, reader_ports=None):
    identity = _root_identity(root)
    password = login_password or secrets.token_urlsafe(24)
    login = BrowserLogin(password)
    local_browser = bool(reader_ports and login_password is None and login_output_fd is None)
    app_port, reader_port = reader_ports or (None, None)
    app_hosts = (f'127.0.0.1:{app_port}', f'localhost:{app_port}')
    if app_port == 80:
        app_hosts += ('127.0.0.1', 'localhost')
    app_origins = {f'http://{host}' for host in app_hosts}

    @app.on_event('startup')
    def show_local_login():
        if login_output_fd is not None:
            with os.fdopen(login_output_fd, 'w') as output:
                print(password, file=output)
        elif not local_browser and login_password is None and sys.stderr.isatty():
            print(f'OFFLINE-KIT browser login — username kit, password {password}', file=sys.stderr)

    @app.middleware('http')
    async def private_responses(request, call_next):
        # HTTP authentication protection spaces include the port. Cookies do not.
        origin = request.headers.get('origin')
        cross_site = (request.headers.get('sec-fetch-site') in {'cross-site', 'same-site'} or
                      (origin is not None and origin != f'{request.url.scheme}://{request.headers.get("host", "")}'))
        reader_shell = request.url.path == '/reader' and request.method in {'GET', 'HEAD'}
        _, listener_port = request.scope.get('server') or (None, None)
        host = request.headers.get('host')
        if reader_ports and (listener_port != app_port or reader_shell):
            if (listener_port == reader_port and host == f'127.0.0.1:{reader_port}' and reader_shell
                    and (origin is None or origin in app_origins)):
                response = await call_next(request)
            else:
                response = JSONResponse({'detail': 'Reader listener serves only the isolated renderer'}, status_code=403)
        elif reader_ports and host not in app_hosts:
            response = JSONResponse({'detail': 'Unexpected application origin'}, status_code=403)
        elif reader_shell:
            response = JSONResponse({'detail': 'No isolated reader listener is available'}, status_code=404)
        elif cross_site:
            response = JSONResponse({'detail': 'Same-origin access required'}, status_code=403)
        elif local_browser and login.revoked.is_set():
            response = JSONResponse({'detail': 'Browser session ended. Restart the local UI.',
                                     'code': 'session_ended'}, status_code=403)
        elif not local_browser and login.ended():
            response = JSONResponse({'detail': 'Browser session ended. Restart the local UI and sign in again.',
                                     'code': 'session_ended'},
                                    status_code=403)
        elif local_browser and not (
            request.headers.get('sec-fetch-site') == 'same-origin' or
            (request.headers.get('sec-fetch-site') == 'none' and
             request.headers.get('sec-fetch-mode') == 'navigate' and
             request.headers.get('sec-fetch-dest') == 'document' and request.method == 'GET' and
             request.url.path == '/')
        ):
            response = JSONResponse({'detail': 'Open the local Offline Kit home page in your browser.'},
                                    status_code=403)
        elif not local_browser and not login.valid(request.headers.get('authorization', '')):
            response = JSONResponse({'detail': 'Browser login required'}, status_code=401,
                                    headers={'WWW-Authenticate': 'Basic realm="OFFLINE-KIT"'})
        else:
            try:
                os.close(_open_root(root, identity))
            except HTTPException as exc:
                response = JSONResponse({'detail': exc.detail, 'code': 'mount_changed'}, status_code=exc.status_code)
            else:
                response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if request.url.path != '/reader':
            response.headers['X-Frame-Options'] = 'DENY'
        return response

    return login


class SavedTranslationRequest(BaseModel):
    pair: str = Field(min_length=5, max_length=5)
    source: str = Field(min_length=1, max_length=4000)
    translated: str = Field(min_length=1, max_length=16000)


def create_app(root: Path = ROOT, static_dir: Path | None = None,
               app_paths: dict[str, Path] | None = None, launcher=None, job_runner=None,
               answer_responder=None, model_probe=None, revealer=None, model_list_probe=None,
               login_password=None, login_output_fd=None, runtime_context: RuntimeContext | None = None,
               launcher_sessions=None, cli_reader_ports=None, model_opener=None, offline_policy=None):
    packaged = runtime_context is not None
    if cli_reader_ports and (packaged or cli_reader_ports[0] == cli_reader_ports[1]):
        raise ValueError('The CLI renderer requires its own listener in CLI mode')
    reader_origin = (launcher_sessions.reader_origin if launcher_sessions is not None else
                     f'http://127.0.0.1:{cli_reader_ports[1]}' if cli_reader_ports else None)
    if packaged:
        packaged_paths = Paths.packaged(runtime_context)
        root = packaged_paths.resolve('workspace')
        static_dir = packaged_paths.resolve('static')
    root = Path(root).absolute()
    identity = _root_identity(root)
    db = packaged_paths.resolve('catalog') if packaged else root / 'index/catalog.sqlite'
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
    # A job must never reselect a replacement drive, even on its error path.
    try:
        job_paths = (packaged_paths if packaged else
                     writer_paths(root, WorkspaceGuard(root) if root == ROOT else checkout_guard(root)))
        if job_paths.workspace_identity != identity:
            job_paths = None
    except (ValueError, OSError, RuntimeError):
        job_paths = None

    def check_jobs():
        if job_paths is None:
            raise HTTPException(503, 'Job workspace unavailable. Restart the app.')
        try:
            job_paths.check()
        except PathError:
            raise HTTPException(503, 'Job workspace changed. Restart the app.') from None

    from .diagnostics import DiagnosticStore, support_report
    diagnostics = DiagnosticStore(root, retention=lambda: memory.settings()['retention_days'],
                                  guard=check_jobs)
    jobs = {}
    jobs_lock = threading.Lock()
    active = {'id': None}
    job_threads = []
    stopping = threading.Event()
    sample_installing = threading.Event()
    onboarding = None
    if packaged and ((runtime_context.resource_root.parent / "samples").is_dir() or
                     (runtime_context.resource_root / "resources/sample-library").is_dir()):
        from .onboarding import Onboarding
        onboarding = Onboarding(runtime_context)
    app = FastAPI(title='OFFLINE-KIT', docs_url=None, redoc_url=None)

    @app.exception_handler(CatalogUnavailable)
    async def catalog_error(request, exc):
        return JSONResponse({'detail': exc.detail, 'code': exc.code}, status_code=exc.status_code)
    app.state.runtime_context = runtime_context
    if packaged:
        app.state.packaged_paths = packaged_paths
    app.state.diagnostics = diagnostics
    if launcher_sessions is not None:
        def stop_launcher_jobs():
            stopping.set()
            launcher_sessions.close()
            with jobs_lock:
                for _, cancel in jobs.values():
                    cancel.set()
        app.state.stop_launcher_jobs = stop_launcher_jobs
        def invalidate_launcher_workspace():
            runtime_context.invalidate()
            stop_launcher_jobs()
        app.state.invalidate_launcher_workspace = invalidate_launcher_workspace

        @app.on_event('shutdown')
        async def join_launcher_jobs():
            import asyncio
            stop_launcher_jobs()
            def join():
                deadline = time.monotonic() + 4
                for thread in list(job_threads):
                    thread.join(timeout=max(0, deadline - time.monotonic()))
            await asyncio.to_thread(join)
    app_metadata = (json.loads(runtime_context.resource('config/app-metadata.json').read_text())
                    if packaged else APP_METADATA)
    if packaged:
        @app.middleware('http')
        async def packaged_boundary(request, call_next):
            try:
                packaged_paths.check()
            except (OSError, ValueError, StorageError):
                if launcher_sessions is not None:
                    invalidate_launcher_workspace()
                return JSONResponse({'detail': 'Workspace unavailable; reconnect and restart.',
                                     'code': 'mount_changed'}, status_code=503)
            if stopping.is_set():
                return JSONResponse({'detail': 'The application is stopping.'}, status_code=503)
            if not packaged_route_allowed(request.method, request.url.path):
                return JSONResponse({'detail': 'This capability is unavailable in the packaged first-use runtime.',
                                     'code': 'capability_unavailable'}, status_code=503)
            return await call_next(request)
    if offline_policy is not None:
        from .offline_policy import OfflinePolicy
        if type(offline_policy) is not OfflinePolicy:
            raise ValueError('Offline Mode requires the shared capability policy')

        @app.middleware('http')
        async def offline_boundary(request, call_next):
            if not offline_policy.route_allowed(request.method, request.url.path):
                return JSONResponse({'detail': 'Unavailable in Offline Mode.',
                                     'code': 'offline_capability_unavailable'}, status_code=403)
            return await call_next(request)

    cli_login = None
    if launcher_sessions is None:
        cli_login = protect_browser(app, login_password, login_output_fd, root=root, reader_ports=cli_reader_ports)
    else:
        if not packaged:
            raise ValueError("Launcher sessions require packaged runtime boundaries")
        launcher_sessions.install(app)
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

    def map_previews(rows):
        from .maps.preview import annotate
        fd = _open_root(root, identity)
        try:
            usage = os.fstatvfs(fd)
            free = usage.f_bavail * usage.f_frsize
        except OSError:
            free = None
        finally:
            os.close(fd)
        return annotate(rows, free)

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
            return {'artifacts': map_previews(map_artifacts_for_location(
                location_id, catalog=map_source_catalog()))}
        except (ValueError, MapSourceCatalogError) as exc:
            raise HTTPException(503, 'Map source lookup unavailable') from exc

    @app.get('/api/maps/sources/artifacts/{artifact_id}')
    def map_source_artifact(artifact_id: str):
        catalog = map_source_catalog()
        matches = [item for item in catalog.get('artifacts', [])
                   if isinstance(item, dict) and item.get('id') == artifact_id]
        if len(matches) != 1:
            raise HTTPException(404, 'Map source artifact unavailable')
        return map_previews(matches)[0]

    from .workspace_observations import register_workspace_observations

    def check_observation_session(request):
        # Middleware authenticates before dispatch. Recheck after the worker returns.
        if cli_login is not None and (cli_login.revoked.is_set() or
                                      ('authorization' in request.headers and cli_login.ended())):
            raise HTTPException(403, 'Browser session ended')
        try:
            if packaged:
                if stopping.is_set() or (launcher_sessions is not None and launcher_sessions.closed):
                    raise StorageError('Session ended')
                owner = getattr(app.state, 'check_owner', None)
                if owner is not None:
                    owner()
                packaged_paths.check()
            os.close(_open_root(root, identity))
        except Exception:
            if launcher_sessions is not None:
                invalidate_launcher_workspace()
            raise HTTPException(503, 'Workspace unavailable. Reopen the workspace.') from None

        if launcher_sessions is not None:
            # A bearer can expire or be evicted without closing the launcher.
            scheme, _, token = request.headers.get('authorization', '').partition(' ')
            if scheme.lower() != 'bearer' or not launcher_sessions.valid(token):
                raise HTTPException(401, 'Open library from Offline Kit to sign in',
                                    headers={'X-Offline-Kit-Launcher': '1'})

    register_workspace_observations(app, root, identity, check_observation_session)

    @app.get('/api/health')
    def health():
        try:
            fd = _open_root(root, identity)
        except HTTPException:
            return {'status': 'mount_changed', 'read_only': True}
        result = {'drive_status': 'connected', 'capacity_status': 'unavailable'}
        try:
            try:
                usage = os.fstatvfs(fd)
                result.update(capacity_status='available', free_bytes=usage.f_bavail * usage.f_frsize,
                              total_bytes=usage.f_blocks * usage.f_frsize,
                              used_bytes=(usage.f_blocks - usage.f_bfree) * usage.f_frsize)
            except OSError:
                pass
        finally:
            os.close(fd)
        try:
            with closing(_connect(db)) as con:
                catalog_status = _catalog_status(con)
        except CatalogUnavailable as exc:
            catalog_status = exc.code
        catalog_usable = catalog_status in ('ready', 'catalog_empty')
        state = model_state()
        result.update(status='ready' if catalog_usable else catalog_status, read_only=not catalog_usable,
                      catalog_status=catalog_status, model=state['model'],
                      model_available=state['model_available'], model_service_available=state['service_available'])
        try:
            os.close(_open_root(root, identity))
        except HTTPException:
            return {'status': 'mount_changed', 'read_only': True}
        return result

    @app.get('/api/capabilities')
    def capabilities():
        if offline_policy is not None:
            return {'mode': 'offline', 'enabled': [cap for cap in offline_policy.capabilities
                                                   if not packaged or cap in runtime_context.capabilities],
                    'policy': offline_policy.id, 'browser_enforcement': 'native-integration-required'}
        return {'mode': 'packaged' if packaged else 'cli',
                'enabled': list(runtime_context.capabilities) if packaged else None}

    @app.get('/api/session')
    def session():
        return {'csrf_token': csrf_token, 'reader_origin': reader_origin, 'workspace_size': 1}

    def require_write(request: Request):
        host = request.headers.get('host', '')
        if (request.headers.get('origin') != f'{request.url.scheme}://{host}' or
                request.headers.get('sec-fetch-site', 'same-origin') != 'same-origin' or
                not hmac.compare_digest(request.headers.get('x-csrf-token', ''), csrf_token)):
            raise HTTPException(403, 'Same-origin confirmation and session token required')
        fd = _open_root(root, identity)
        os.close(fd)

    from .workspace_observations import register_workspace_size
    register_workspace_size(app, root, identity, 'packaged' if packaged else 'legacy',
                            require_write, check_observation_session)

    if cli_login is not None:
        @app.post('/api/session/revoke')
        def revoke_browser_session(request: Request):
            require_write(request)
            cli_login.revoke()
            return {'status': 'revoked'}

    if cli_login is not None:
        @app.post('/api/drive/eject')
        def eject_drive(request: Request, payload: dict):
            require_write(request)
            if payload.get('confirm') is not True:
                raise HTTPException(400, 'Confirm drive ejection first.')
            with jobs_lock:
                if active['id'] is not None or sample_installing.is_set() or stopping.is_set():
                    raise HTTPException(409, 'Wait for active work to finish before ejecting the drive.')
                stopping.set()
            from .drive_eject import open_eject_terminal
            try:
                open_eject_terminal(root)
            except ValueError as exc:
                stopping.clear()
                raise HTTPException(409, str(exc)) from None
            except (OSError, subprocess.SubprocessError):
                stopping.clear()
                raise HTTPException(503, 'Could not open safe eject in Terminal. The drive remains connected.') from None
            cli_login.revoke()
            return {'status': 'eject_requested'}

    def onboarding_call(callback):
        if onboarding is None:
            raise HTTPException(404, 'Bundled walkthrough is unavailable in this application')
        try:
            return callback()
        except (ValueError, OSError, StorageError) as exc:
            from .onboarding import OnboardingError
            from .sample_library import SampleError
            from .sqlite_snapshot import SnapshotLimitError
            if isinstance(exc, SnapshotLimitError):
                raise HTTPException(409, {'code':'catalog_too_large', 'message':str(exc)}) from None
            if isinstance(exc, (OnboardingError, SampleError)):
                raise HTTPException(409, str(exc)) from None
            raise HTTPException(503, 'The walkthrough is unavailable. Reconnect the SSD and retry.') from None

    def onboarding_evidence(payload, *, query=None, record=None):
        if onboarding is None:
            return payload
        try:
            evidence = (onboarding.preview_evidence(record, payload['text']) if record is not None else
                        onboarding.search_evidence(query, payload.get('items', [])))
            if evidence:
                payload['onboarding_evidence'] = evidence
        except (ValueError, OSError, StorageError):
            pass  # A normal library response remains usable without walkthrough evidence.
        return payload

    @app.get('/api/onboarding')
    def onboarding_status():
        return {'enabled':False} if onboarding is None else onboarding_call(onboarding.status)

    @app.post('/api/onboarding/events')
    def onboarding_event(data: OnboardingEventRequest, request: Request):
        require_write(request)
        return onboarding_call(lambda:onboarding.event(data.action, data.proof))

    @app.post('/api/onboarding/ask')
    def onboarding_ask(request: Request):
        require_write(request)
        return onboarding_call(lambda: onboarding.ask())

    @app.post('/api/onboarding/install')
    def onboarding_install(request: Request):
        require_write(request)
        with jobs_lock:
            if stopping.is_set() or active['id'] is not None or sample_installing.is_set():
                raise HTTPException(409, 'Wait for the current library operation to finish, then retry.')
            sample_installing.set()
        try:
            return onboarding_call(lambda:onboarding.install(cancelled=stopping.is_set))
        finally:
            sample_installing.clear()

    search_places = register_map_search(app, root, identity, _item_file, require_write=require_write)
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

    from .knowledge_index import register_knowledge_index
    register_knowledge_index(app, root, identity, require_write)

    from .repository_browser import register_repositories
    local_repositories = register_repositories(app, root, guard_map_root, require_write)

    def memory_call(action, *args, **kwargs):
        fd = _open_root(root, identity)
        os.close(fd)
        try:
            return action(*args, **kwargs)
        except MemoryErrorSafe as exc:
            raise HTTPException(503, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get('/api/translation/saved')
    def saved_translations():
        return {'items': memory_call(memory.list_translations)}

    @app.post('/api/translation/saved')
    def save_translation(data: SavedTranslationRequest, request: Request):
        require_write(request)
        return memory_call(memory.save_translation, data.pair, data.source, data.translated)

    @app.delete('/api/translation/saved/{key}')
    def delete_translation(key: str, request: Request):
        require_write(request)
        memory_call(memory.delete_translation, key)
        return {'deleted': True}

    def configured_apps():
        if packaged:
            return {}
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

    # Bind legacy discovery once. Packaged sessions never select checkout models.
    model_paths = None
    if not packaged:
        from scripts.path_bootstrap import read_paths
        try:
            model_paths = read_paths(root)
        except PathError:
            pass

    def check_model_paths():
        try:
            model_paths.check()
        except PathError:
            raise HTTPException(503, 'Model workspace changed. Restart the app.') from None

    def model_relative(role, relative=None):
        # Keep the existing root identity and no-follow descriptor walk for opens.
        target = model_paths.resolve(role, relative)
        return target.relative_to(model_paths.resolve('workspace')).as_posix()

    def model_state():
        if packaged or model_paths is None:
            return {'model': '', 'models': [], 'service_available': False, 'model_available': False}
        try:
            selected = memory_call(memory.runtime_preferences).get('model', '')
        except HTTPException:
            selected = ''
        configured = ''
        ollama_port = 11434
        try:
            with _item_file(root, identity, model_relative('ai_config'), 'config', {'config'}) as (fd, _, st):
                if st.st_size > 1_000_000:
                    raise ValueError('Oversized model configuration')
                rag = json.loads(os.read(fd, 1_000_001))['rag']
            if not isinstance(rag, dict) or rag.get('ollama_host') != '127.0.0.1:11435':
                raise ValueError('Local runtime configuration unavailable')
            ollama_port = int(rag['ollama_host'].rsplit(':', 1)[1])
            model = rag.get('default_model')
            if not isinstance(model, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,199}', model):
                raise ValueError('Local model configuration unavailable')
            configured = model
        except (HTTPException, ValueError, KeyError, TypeError):
            pass
        check_model_paths()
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
                with closing(http.client.HTTPConnection('127.0.0.1', 11435, timeout=.5)) as connection:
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
        check_model_paths()
        return {'model': selected, 'models': models, 'service_available': available,
                'model_available': bool(selected and selected in models)}

    @app.post('/api/runtime/start-chat')
    def start_chat_runtime(request: Request):
        require_write(request)
        state = model_state()
        if state['service_available']:
            return state
        # Untagged local names use latest. Ollama stores unqualified model
        # names under registry.ollama.ai/library.
        name, _, tag = state['model'].rpartition(':')
        if not name:
            name, tag = tag, 'latest'
        parts = name.split('/')
        if len(parts) == 1:
            parts.insert(0, 'library')
        if '.' not in parts[0]:
            parts.insert(0, 'registry.ollama.ai')
        if not all(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', part) for part in [*parts, tag]):
            raise HTTPException(409, 'Choose an installed SSD model in Settings.')
        try:
            manifest = model_relative('models', '/'.join(['ollama/manifests', *parts, tag]))
        except PathError:
            raise HTTPException(409, 'The selected model is missing from this SSD. Check Model settings.') from None
        try:
            with _item_file(root, identity, manifest, 'models', {'models'}) as (fd, _, _):
                # Serialize launches across tabs and app processes sharing this SSD.
                fcntl.flock(fd, fcntl.LOCK_EX)
                if not model_state()['service_available']:
                    if root != ROOT:
                        raise HTTPException(503, 'Chat startup requires the mounted toolkit workspace.')
                    try:
                        subprocess.run(['/bin/bash', str(ROOT / 'bootstrap.sh'), 'start-chat'],
                                       stdin=subprocess.DEVNULL, capture_output=True, timeout=45, check=True)
                    except (OSError, subprocess.SubprocessError) as exc:
                        raise HTTPException(503, 'Ollama could not start. Check the SSD and Ollama installation, then retry.') from exc
                state = model_state()
                if not state['service_available']:
                    raise HTTPException(503, 'Ollama is still unavailable. Retry local startup.')
                return state
        except HTTPException as exc:
            if exc.status_code == 404:
                raise HTTPException(409, 'The selected model is missing from this SSD. Check Model settings.') from exc
            raise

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
            {'id': key, 'name': {'retroarch': 'RetroArch', 'kiwix':'Kiwix', 'vscode':'Visual Studio Code',
                                 'opencode':'OpenCode', 'zed':'Zed',
                                 'word':'Microsoft Word', 'excel':'Microsoft Excel', 'powerpoint':'Microsoft PowerPoint', 'onlyoffice':'ONLYOFFICE', 'libreoffice':'LibreOffice', 'vlc':'VLC', 'calibre':'Calibre E-book Viewer', 'preview':'Preview'}[key],
             'path': str(path), 'available': app_available(path),
             'repository_open': app_metadata['apps'].get(key, {}).get('repository_open') is True}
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

    @app.on_event('startup')
    def start_diagnostics():
        diagnostics.record('backend_started')

    @app.on_event('shutdown')
    def stop_diagnostics():
        diagnostics.record('backend_stopped')

    @app.post('/api/diagnostics/report')
    def preview_support_report(request: Request):
        require_write(request)
        try:
            current = health()
        except Exception:
            current = {}  # A partial report must never include raw exception text.
        return support_report(current, diagnostics.snapshot(), packaged=packaged)

    @app.delete('/api/diagnostics')
    def clear_diagnostics(request: Request):
        require_write(request)
        if not diagnostics.clear():
            raise HTTPException(503, 'Diagnostics could not be cleared. Check the SSD and retry.')
        return {'status': 'cleared'}

    @app.put('/api/settings')
    def put_settings(data: SettingsRequest, request: Request):
        require_write(request)
        changes = data.model_dump(exclude_unset=True)
        result = memory_call(memory.update_settings, **changes)
        diagnostics.snapshot()  # Apply the current retention policy immediately.
        return result

    @app.post('/api/settings/reset')
    def reset_settings(request: Request):
        require_write(request)
        result = memory_call(memory.reset_settings)
        diagnostics.snapshot()
        return result

    def discovery_answer(intent):
        action, category, term = intent
        citations = []
        if action == 'inventory':
            inventory = category_inventory()['categories']
            counts = [f"{row['name']}: {row['count']} tracked · {row['indexed_text_count']} text-searchable"
                      for row in inventory if row['count']]
            answer = '\n'.join(['Sources tracked by Offline Kit', *counts]) if counts else 'Offline Kit has no tracked library sources.'
            return answer, citations
        if action == 'place':
            try:
                result = search_places(term)
            except HTTPException as exc:
                if exc.status_code not in (400, 409, 503):
                    raise
                return f"Maps search: {exc.detail}", citations
            lines = []
            for place in result['results']:
                location = ', '.join(dict.fromkeys(value for value in
                                     (place['name'], place['admin1'], place['country']) if value))
                lines.append(f"{location} ({place['lat']:.4f}, {place['lon']:.4f})")
                citations.append({'kind': 'library_navigation', 'label': location,
                                  'category': 'Maps', 'query': place['name']})
            return '\n'.join(lines) or f'No offline city or country matches “{term}”.', citations
        if category == 'Repos':
            result = local_repositories('all')
            repos = [row['path'] for row in result['items'] if term.casefold() in row['path'].casefold()]
            if repos or not term:
                lines = repos[:12] or ['No local repositories found.']
                citations = [{'kind': 'library_navigation', 'label': path, 'category': 'Repos', 'query': Path(path).name}
                             for path in repos[:12]]
                if len(repos) > 12:
                    lines.append(f'Showing 12 of {len(repos)} repositories. Browse Repos for more.')
                return '\n'.join([*lines, *result['warnings']]), citations

        result = unified_catalog(term, category, limit=12)
        lines = []
        for record in result['items']:
            title = record['name']
            track = record.get('track')
            if track and track.get('artist'):
                title += f" — {track['artist']}"
            lines.append(f"{title} · {record['readiness']}")
            if track:
                citations.append({'kind': 'library_navigation', 'label': title,
                                  'category': 'Music', 'track_id': track['track_id']})
            elif record['entry_type'] == 'file' and isinstance(record['id'], int) and record['size'] is not None:
                citations.append(library_lookup.file_reference(record, record['path']))
        if result['next_offset'] is not None:
            lines.append(f'Browse {category} for more results.')
        if lines:
            return '\n'.join(lines), citations
        if term:
            return f'No tracked {category} results match “{term}”.', citations
        return f'No tracked sources in {category}.', citations

    def library_answer(intent, directories=()):
        def is_current(book):
            if directories and not any(book['path'].startswith(folder + '/') for folder in directories):
                return False
            try:
                with _item_file(root, identity, book['path'], 'knowledge') as (_, _, info):
                    return (info.st_size, info.st_mtime_ns) == (book['size'], book['mtime'])
            except HTTPException as exc:
                if exc.status_code in (403, 404):
                    return False
                raise
        with closing(_connect(db)) as con:
            evidence = Evidence(root, con) if intent[0] in ('author', 'passage') else None
            return library_lookup.lookup(intent, con, app.state.music, evidence, is_current)

    def chat_file_version(record):
        # Bound verification work and use descriptor-confined reads, never client paths.
        with _item_file(root, identity, record['path'], record['kind']) as (fd, _, before):
            if before.st_size > 32 * 1024 * 1024:
                raise HTTPException(413, 'Chat source exceeds the 32 MiB verification limit')
            digest = hashlib.sha256()
            total = 0
            while block := os.read(fd, 65536):
                total += len(block)
                if total > 32 * 1024 * 1024:
                    raise HTTPException(413, 'Chat source exceeded the verification limit while reading')
                digest.update(block)
            after = os.fstat(fd)
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise HTTPException(409, 'Source changed while reading; retry after indexing')
        value = digest.hexdigest()
        with closing(_connect(db)) as con:
            row = con.execute('SELECT sha256 FROM files WHERE id=?', (record['id'],)).fetchone()
        if not row or row[0] != value:
            raise HTTPException(409, 'Source changed or lacks a fingerprint; index it before asking')
        return value

    @app.get('/api/chat/sources')
    def chat_sources(q: str = Query('', max_length=200)):
        # File selection includes archive-backed files; its label names that boundary.
        with closing(_connect(db)) as con:
            rows = con.execute("SELECT id,name,path FROM files WHERE parse_status='indexed' "
                               "AND duplicate_of IS NULL AND length(body)>0 AND path NOT LIKE 'maps/packages/%' "
                               "AND (instr(lower(name),lower(?))>0 OR instr(lower(path),lower(?))>0) "
                               "ORDER BY name,id LIMIT 40", (q, q)).fetchall()
            repos = con.execute("SELECT repository_id,path FROM repo_library WHERE acquisition_status='ready' AND indexing_status='indexed' ORDER BY path LIMIT 40").fetchall() if con.execute("SELECT 1 FROM sqlite_master WHERE name='repo_library'").fetchone() else []
        return {'items': [dict(zip(('id', 'name', 'path'), row)) for row in rows],
                'repositories': [dict(zip(('repository_id', 'path'), row)) for row in repos]}

    @app.post('/api/chat/choose-source')
    def choose_chat_source(request: Request):
        require_write(request)
        if sys.platform != 'darwin':
            raise HTTPException(503, 'Use Browse index on this platform')
        try:
            result = subprocess.run(
                ['/usr/bin/osascript', '-l', 'JavaScript', str(SCRIPTS / 'mac_choose_source.js'), str(root)],
                check=True, capture_output=True, text=True, timeout=180)
        except (OSError, subprocess.SubprocessError):
            raise HTTPException(503, 'The macOS file picker is unavailable') from None
        selected = result.stdout.removesuffix('\n')
        if not selected:
            return None
        try:
            selected_path = Path(selected).resolve(strict=True)
            relative = selected_path.relative_to(root).as_posix()
            folder = selected_path.is_dir()
        except (OSError, ValueError):
            raise HTTPException(400, 'Choose an indexed source on this SSD') from None
        with closing(_connect(db)) as con:
            if folder:
                found = con.execute("SELECT repository_id FROM repo_library WHERE path=? "
                                    "AND acquisition_status='ready' AND indexing_status='indexed'",
                                    (relative,)).fetchone() if con.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='repo_library'").fetchone() else None
            else:
                found = con.execute("SELECT id FROM files WHERE path=? AND parse_status='indexed' "
                                    "AND duplicate_of IS NULL AND length(body)>0 AND path NOT LIKE 'maps/packages/%'",
                                    (relative,)).fetchone()
            if folder and not found:
                prefix = relative.rstrip('/') + '/'
                if relative == '.':
                    prefix = ''
                rows = con.execute(
                    "SELECT id,path FROM files WHERE substr(path,1,?)=? AND parse_status='indexed' "
                    "AND duplicate_of IS NULL AND length(body)>0 AND path NOT LIKE 'maps/packages/%' "
                    "ORDER BY path LIMIT 5", (len(prefix), prefix)).fetchall()
                if len(rows) > 4:
                    raise HTTPException(400, 'This folder contains more than four indexed files. Choose a smaller folder or select files individually.')
                if rows:
                    return {'scope': {'file_ids': [row[0] for row in rows]},
                            'labels': {str(row[0]): row[1] for row in rows}}
        if not found:
            raise HTTPException(400, 'This source has no indexed content')
        selected_scope = {'file_ids': [], 'repository_id': found[0]} if folder else {'file_ids': [found[0]]}
        return {'scope': selected_scope, 'labels': {str(found[0]): relative}}

    @app.get('/api/chat/evidence/{item_id}')
    def chat_evidence(item_id: int, sha256: str = Query(..., pattern=r'^[a-f0-9]{64}$')):
        record = lookup(item_id)
        if chat_file_version(record) != sha256:
            raise HTTPException(409, 'This source has changed since the answer; ask again for current evidence')
        return {'status': 'current'}

    @app.post('/api/chat')
    def chat(data: ChatRequest, request: Request):
        require_write(request)
        fd = _open_root(root, identity)
        os.close(fd)
        saving_enabled = memory_call(memory.settings)['auto_save']
        if data.conversation_id:
            if data.session_context is not None:
                raise HTTPException(400, 'Saved conversations use server-owned context')
            previous = memory_call(memory.get_conversation, data.conversation_id)
            context = ConversationContext.model_validate(previous.get('context') or {})
            # Existing conversations acquire bounded context without rewriting history.
            if not previous.get('context'):
                for message in previous['messages'][-8:]:
                    if message['role'] == 'user':
                        question, _, clarification = resolve_question(message['text'], context)
                        context = next_context(context, message['text'], question, clarification)
        else:
            context = (data.session_context if not saving_enabled else None) or ConversationContext()
        if data.reset_context:
            context = ConversationContext(scope=data.scope or context.scope)
        if data.scope is not None and data.scope != context.scope:
            context = ConversationContext(scope=data.scope)
        file_paths = None
        path_scope = None
        if context.scope.file_ids:
            file_paths = []
            versions = {}
            context.source_labels = {}
            for item_id in context.scope.file_ids:
                record = lookup(item_id)
                if record['parse_status'] != 'indexed':
                    raise HTTPException(409, 'Selected source is not indexed')
                version = chat_file_version(record)
                key = str(item_id)
                # Include identity as well as bytes: catalog rebuilds may reuse IDs.
                versions[key] = hashlib.sha256((record['path'] + version).encode()).hexdigest()
                if context.source_versions.get(key, versions[key]) != versions[key]:
                    raise HTTPException(409, 'Selected source changed; clear and reselect sources to continue')
                file_paths.append(record['path'])
                context.source_labels[key] = record['path']
            context.source_versions = versions
        if context.scope.repository_id:
            from .repository_library import lookup_repository
            record = lookup_repository(root, context.scope.repository_id)
            if record['indexing_status'] != 'indexed':
                raise HTTPException(409, 'Index the selected repository before asking')
            path_scope = record['path'] + '/'
            context.source_labels = {context.scope.repository_id: record['path']}
        if data.requirement_mode and not file_paths:
            raise HTTPException(400, 'Select indexed files for answers by question part')
        question, followup, clarification = resolve_question(data.prompt, context)
        updated = next_context(context, data.prompt, question, clarification)
        selected_model = data.model or memory_call(memory.runtime_preferences).get('model')
        passages = []
        intent = library_lookup.classify(question) if not followup and file_paths is None and not path_scope else None
        discovery = None
        if not clarification and not intent and not followup and file_paths is None and not path_scope:
            from .library_intents import classify
            discovery = classify(question)
        if clarification:
            answer, citations = clarification, []
        elif discovery:
            answer, citations = discovery_answer(discovery)
            selected_model = 'Local catalog'
        elif intent:
            result = library_answer(intent)
            answer, citations = result['answer'], result['citations']
            selected_model = 'Local catalog'
        else:
            if selected_model and selected_model not in model_state()['models']:
                raise HTTPException(503, 'Selected local model unavailable; check runtime settings')
            try:
                answer, citations = local_answer(root, question, selected_model, responder=answer_responder, opener=model_opener,
                    path_scope=path_scope, file_paths=file_paths, followup=followup, evidence_sink=passages, requirement_mode=data.requirement_mode)
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
            except MemoryErrorSafe as exc:
                raise HTTPException(503, str(exc)) from exc
        # Attach the actual extracted passages supplied to inference, not generated quotes.
        enriched = []
        remaining_passages = list(passages)
        for citation in citations:
            ref = dict(citation) if isinstance(citation, dict) else citation
            label = ref.get('label') if isinstance(ref, dict) else ref
            passage = next((p for p in remaining_passages if p['citation'] == label), None)
            if passage is not None:
                # Same-file alternative windows share a label. Consume each in
                # citation order instead of reusing the first window's text.
                remaining_passages.remove(passage)
            if passage and isinstance(ref, dict):
                path = ref.get('path', passage['path']).split('::', 1)[0]
                with closing(_connect(db)) as con:
                    row = con.execute('SELECT id FROM files WHERE path=?', (path,)).fetchone()
                if not row:
                    raise HTTPException(409, 'Source was removed during answering; please ask again')
                if row:
                    record = lookup(row[0])
                    if record['parse_status'] != 'indexed':
                        raise HTTPException(409, 'Source is no longer indexed; please ask again')
                    version = chat_file_version(record)
                    if passage.get('source_sha256') != version:
                        raise HTTPException(409, 'Source changed during answering; please ask again')
                    ref['support'] = {'file_id': row[0], 'sha256': version,
                        'excerpt': passage['excerpt'],
                        'excerpt_sha256': hashlib.sha256(passage['excerpt'].encode()).hexdigest(),
                        'basis': 'retrieved_context'}
            enriched.append(ref)
        if data.conversation_id:
            memory_call(memory.get_conversation, data.conversation_id)
        saved = (memory_call(memory.save_exchange, data.prompt, answer, enriched,
                             selected_model or 'local', data.conversation_id, context=updated.model_dump(),
                             requirement_records=getattr(answer, 'requirement_records', []))
                 if saving_enabled else {'conversation_id': None, 'saved': False})
        return {'answer': answer, 'citations': enriched, 'context': updated.model_dump(),
                'resolved_question': question,
                'outcome': 'needs_clarification' if clarification else getattr(answer, 'outcome', 'answered'),
                'unresolved_parts': getattr(answer, 'unresolved_parts', []),
                'requirement_records': getattr(answer, 'requirement_records', []), **saved}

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
                responder=answer_responder, opener=model_opener, path_scope=record['path'] + '/')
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
        if packaged:
            try:
                return load_catalog(runtime_context.resource('config/library-packs.json'))
            except (OSError, ValueError, ManifestError) as exc:
                raise HTTPException(503, 'Bundled source registry unavailable') from exc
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
        return InstallStore(root, WorkspaceGuard(root, require_mount=(runtime_context.require_mount
                            if packaged else root == ROOT)), expected_identity=identity)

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

    from . import signed_downloads as signed

    @app.get('/api/discover')
    def discover_libraries():
        return signed.discover(content_store(), content_catalog())

    @app.post('/api/discover/preview')
    def preview_library(data: LibrarySelection, request: Request):
        require_write(request)
        from . import library_selection
        plans, doc = signed.available(content_store(), content_catalog())
        if not doc:
            raise HTTPException(409, 'Open Discover offline libraries and update the catalog first.')
        try:
            selection = library_selection.parse(data.selection.encode('utf-8'))
            preview = library_selection.resolve(selection, doc, plans, data.us_use)
            from .content_install import object_path
            store = content_store()
            state = asset_state()
            for item in preview['packs']:
                plan = plans[item['id']]
                item['installed'] = False
                try:
                    sources = legacy_view(plan['catalog'])['sources']
                    if sources and all(state.get(s['id'], {}).get('download_status') == 'VERIFIED' for s in sources):
                        item['installed'] = all(
                            store.hash(object_path(a['sha256'])) == (a['sha256'], a['bytes'])
                            for a in (entry['asset'] for entry in plan['assets']))
                except (OSError, StorageError, ValueError):
                    pass
            return preview
        except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
            raise HTTPException(400, 'Choose a valid Offline Kit library file.') from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post('/api/discover/refresh')
    def refresh_discover(request: Request):
        require_write(request)
        try:
            refreshed = signed.update(content_store())
        except signed.INVALID + (StorageError,) as exc:
            raise HTTPException(409, 'Could not verify the update. Check the connection and try again.') from exc
        return {'profiles_updated': refreshed}

    @app.get('/api/packs')
    def packs():
        catalog = content_catalog()
        try:
            registry = legacy_view(catalog)
        except ValueError as exc:
            raise HTTPException(503, 'Source registry requires explicit edition selection') from exc
        state = asset_state()
        result = []
        managed, _ = signed.available(content_store(), catalog)
        plans = [] if packaged else [(pack, build_plan(catalog, [{'id':pack['id']}]), registry['sources'])
                 for pack in registry['packs']]
        for plan in managed.values():
            view = legacy_view(plan['catalog'])
            plans.append((view['packs'][0], plan, view['sources']))
        for pack, plan, sources in plans:
            assets = []
            content_paths = pack.get('hide_when_content_at', [])
            has_local_content = any(_has_local_content(root, identity, path) for path in content_paths)
            entries = {entry['destination']: entry for entry in plan['assets']}
            estimates = {}
            for source in sources:
                if source['pack'] != pack['id']:
                    continue
                entry = entries[source['destination']]
                asset = entry['asset']
                estimate = asset['bytes'] if asset['bytes'] is not None else source.get('estimated_bytes', source['max_bytes'])
                # Match build_plan's transfer deduplication. Each destination still needs storage.
                token = asset['sha256'] or entry['key']
                estimates[token] = max(estimates.get(token, 0), estimate)
                notices = [plan['documents'][key]['document']['notice'] for key in entry['documents']]
                record = state.get(source['id'], {})
                assets.append({'id': source['id'], 'edition': source.get('edition') or source.get('version'),
                    'connector': source['connector'],
                    'license': source['license'], 'notice': '\n'.join(dict.fromkeys(n for n in notices if n)) or None,
                    'estimated_bytes': estimate,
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
                **({'manual_url': pack['manual_url']} if pack.get('manual_url') else {}),
                'plan_id': plan['id'], 'storage_bytes':plan['storage_bytes'],
                'estimated_bytes': sum(estimates.values()),
                'max_bytes': plan['max_bytes'],
                'has_local_content': has_local_content})
        return {'packs': result}

    @app.put('/api/books/import')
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
        books_only = request.url.path == '/api/books/import'
        if books_only:
            from .reader import EXTENSIONS, MAX_BOOK_BYTES
            category = 'Read'
            max_bytes, limit_label = MAX_BOOK_BYTES, '32 MiB'
        else:
            category = 'Kiwix' if request.url.path.endswith('/zim') else request.headers.get('x-library-category', 'All')
            max_bytes, limit_label = 100_000_000_000, '100 GB'
        if category != 'All' and category not in IMPORT_FORMATS:
            raise HTTPException(400, 'Unknown library category')
        suffix = Path(filename).suffix.lower()
        allowed = EXTENSIONS if books_only else IMPORT_FORMATS.get(category, {ext for values in IMPORT_FORMATS.values() for ext in values})
        if suffix not in allowed:
            raise HTTPException(400, 'Choose an EPUB or MOBI file' if books_only else 'File type is not supported by this category')
        if category == 'All':
            category = next(key for key in dict.fromkeys(('Kiwix', 'Apps', 'Music', 'Movies', 'Games', 'Read', 'Docs', 'Maps', 'Repos', *CATEGORIES)) if suffix in IMPORT_FORMATS[key])
        relative_folder = CATEGORY_FORMATS[category]['directory']
        declared = request.headers.get('content-length')
        try:
            expected = int(declared) if declared is not None else None
        except ValueError as exc:
            raise HTTPException(400, 'Invalid file size') from exc
        if expected is not None and (expected <= 0 or expected > max_bytes):
            raise HTTPException(413, f'Choose a non-empty file up to {limit_label}')
        from .music_import import copy_upload, music_subfolder
        subfolder = request.headers.get('x-music-folder', '')
        if subfolder and category != 'Music':
            raise HTTPException(400, 'Folder imports are supported in Music')
        return await copy_upload(root, identity, relative_folder + music_subfolder(subfolder),
                                 filename, request, expected, max_bytes)

    def default_runner(kind, args, cancel, progress, check):
        if cancel.is_set():
            return False
        if packaged and kind not in ('index', 'download'):
            raise RuntimeError('Job capability unavailable in packaged mode')
        if not packaged and root != ROOT:
            raise RuntimeError('Web jobs require the tracked OFFLINE-KIT root')
        check()
        if kind == 'repository_clone':
            from .repository_library import clone_remote
            return bool(clone_remote(root, args['url'], args['name'], args['job_id'], cancel,
                                     progress, check, args.get('commit'), paths=job_paths))
        version, token = job_paths.handoff()
        if kind in {'index', 'repository_index'}:
            script = job_paths.resolve('scripts', 'index.py')
            if packaged and script != runtime_context.resource('scripts/index.py'):
                raise PathError('conflicting_roots')
            command = [sys.executable, *(['-I', '-B'] if packaged else []), str(script),
                       'run', '--workspace', str(root)]
            if packaged:
                command.extend(['--resource-root', str(runtime_context.resource_root)])
        elif packaged:
            script = runtime_context.resource('scripts/install_signed.py')
            if not args['pack'].startswith(signed.PREFIX):
                raise ValueError('A signed selection is required')
            command = [sys.executable, '-I', '-B', str(script), '--workspace', str(root),
                       '--plan-id', args['plan_id'], '--max-bytes', str(args['max_bytes'])]
        else:
            command = [sys.executable, str(job_paths.resolve('scripts', 'library.py')),
                       'download', '--plan-id', args['plan_id'], '--max-bytes', str(args['max_bytes'])]
            if args.get('enable_kiwix'):
                command.append('--enable-kiwix-download')
        command.extend(['--expected-layout-version', str(version), '--expected-workspace-identity', token])
        process_options = {'cwd': root, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
        if packaged:
            process_options['env'] = {'PATH': '/usr/bin:/bin', 'HOME': str(runtime_context.host_state_root),
                                      'TMPDIR': '/tmp', 'LANG': 'C', 'PYTHONDONTWRITEBYTECODE': '1',
                                      'PYTHONNOUSERSITE': '1'}
        check()
        process = subprocess.Popen(command, **process_options)
        try:
            while process.poll() is None:
                check()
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
        check_jobs()
        with jobs_lock:
            if stopping.is_set():
                raise HTTPException(503, 'The application is stopping')
            if sample_installing.is_set():
                raise HTTPException(409, 'Sample setup is running; retry after it finishes')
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
            directories = []
            indexing = not packaged and kind in {'index', 'repository_index'}

            def check():
                job_paths.check()
                for directory in directories:
                    directory.check()

            def index_status(state, error=None):
                from .repository_library import set_index_status
                check()
                set_index_status(root, args.get('repository_id'), state, error, paths=job_paths)
                check()

            started_at = time.monotonic()
            outcome = 'failed'
            try:
                with ExitStack() as pins:
                    check()
                    if indexing or kind == 'repository_clone':
                        directories.append(pins.enter_context(job_paths.pin('index', create=True)))
                    if kind == 'repository_clone':
                        directories.append(pins.enter_context(job_paths.pin('knowledge_repos', create=True)))
                    if kind == 'download':
                        directories.append(pins.enter_context(job_paths.pin('content')))
                    with jobs_lock:
                        record['state'] = 'running'
                    if indexing:
                        index_status('indexing')
                    def progress(done):
                        check()
                        with jobs_lock:
                            record['done'] = min(done, total)
                            record['progress'] = round(100 * record['done'] / max(total, 1))
                    check()
                    try:
                        success = (job_runner(kind, args, cancel, progress) if job_runner else
                                   default_runner(kind, args, cancel, progress, check))
                    except Exception:
                        if indexing:
                            index_status('failed', 'Indexing did not complete; retry it.')
                        raise
                    check()
                    if kind == 'download' and job_runner is None:
                        operation = content_store().read(f"{CONTENT_STORE}/operations/{args['plan_id']}.json", {})
                        record['installation_state'] = operation.get('state')
                        if operation.get('receipt_id'):
                            record['receipt_id'] = operation['receipt_id']
                    check()
                    if indexing:
                        indexed = success and not cancel.is_set()
                        index_status('indexed' if indexed else 'failed',
                                     None if indexed else 'Indexing did not complete; retry it.')
                with jobs_lock:
                    outcome = 'cancelled' if cancel.is_set() else ('completed' if success else 'failed')
                    if success and not cancel.is_set():
                        record['done'] = total
                        record['progress'] = 100
                    elif not cancel.is_set():
                        record['error'] = ({
                            'partial':'Required files installed; optional files failed. Review and retry the download.',
                            'projection_pending':'Files verified; local publication needs recovery. Retry the saved plan.'
                        }.get(record.get('installation_state')) or
                            'Local job failed; inspect source availability and retry.')
            except Exception as exc:
                with jobs_lock:
                    outcome = 'cancelled' if cancel.is_set() else 'failed'
                    if not cancel.is_set():
                        from .repository_library import CloneFailure
                        record['error'] = str(exc) if isinstance(exc, CloneFailure) else 'Local job failed; check the drive and retry.'
            finally:
                if kind in {'index', 'repository_index'}:
                    diagnostics.record('index_' + outcome,
                                       duration_ms=min(604800000, max(0, round((time.monotonic() - started_at) * 1000))))
                with jobs_lock:
                    # Publish completion only after all job-owned writes finish.
                    record['state'] = outcome
                    active['id'] = None
        thread = threading.Thread(target=run, daemon=True)
        with jobs_lock:
            job_threads.append(thread)
            thread.start()
        return dict(job)

    from .repository_library import register_clone_routes, register_repository_open_route, register_search_route, lookup_repository
    register_clone_routes(app, root, guard_map_root, require_write, start_job)
    register_repository_open_route(app, root, guard_map_root, require_write, file_identity_path,
                                   configured_apps, app_available, app_metadata)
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

    @app.post('/api/jobs/signed-download', status_code=202)
    def signed_download_job(data: DownloadRequest, request: Request):
        require_write(request)
        if not data.pack.startswith(signed.PREFIX) or not data.plan_id or data.enable_kiwix:
            raise HTTPException(400, 'Choose a verified download plan')
        return download_job(data, request)

    @app.post('/api/jobs/download', status_code=202)
    def download_job(data: DownloadRequest, request: Request):
        require_write(request)
        if packaged and not data.pack.startswith(signed.PREFIX):
            raise HTTPException(403, 'Only signed selections are available')
        if not data.confirm:
            raise HTTPException(400, 'Confirm the selected pack and network transfer')

        def stale_plan():
            return JSONResponse({'code': 'stale_plan', 'detail': 'The pack changed. Review its current download plan.'},
                                status_code=409)

        try:
            if data.pack.startswith(signed.PREFIX):
                plans, _ = signed.available(content_store(), content_catalog())
                if not data.plan_id or data.pack not in plans or data.edition or not data.include_optional:
                    return stale_plan()
                plan = plans[data.pack]
            else:
                plan = build_plan(content_catalog(), [{'id':data.pack, **({'edition':data.edition} if data.edition else {})}],
                                  include_optional=data.include_optional)
        except ValueError as exc:
            if data.plan_id is not None:
                return stale_plan()
            raise HTTPException(400, 'Choose a registered downloadable pack and edition') from exc
        if data.plan_id is not None and data.plan_id != plan['id']:
            return stale_plan()
        if not plan['assets']:
            raise HTTPException(400, 'Choose a registered downloadable pack')
        # Catalog validation already enforces HTTPS and mirror rights. A bundled
        # asset is installed by sample setup, never by the network job.
        if any(e['asset']['connector'] == 'bundled' for e in plan['assets']):
            raise HTTPException(400, 'Choose a pack with downloadable sources')
        for document in plan['documents'].values():
            license_text = document['document']['rights']['license']
            if not license_text or any(part.strip().casefold() in ('', 'not recorded', 'unknown', 'missing')
                                       for part in license_text.split(';')):
                raise HTTPException(400, 'Review the missing source license before downloading')
        if any(e['asset']['connector']=='kiwix_zim' for e in plan['assets']) and not data.enable_kiwix:
            raise HTTPException(400, 'Kiwix edition requires separate confirmation')
        budget = data.max_bytes if data.max_bytes is not None else plan['max_bytes']
        if isinstance(budget, bool) or budget < plan['max_bytes'] or budget > 2_000_000_000:
            raise HTTPException(400, 'Transfer budget must cover the selected pack and be at most 2 GB')
        # Recheck the selected volume before persisting a plan or launching a
        # worker. The frozen allowance already includes the installer reserve.
        from .workspace_health import _capacity
        fd = _open_root(root, identity)
        try:
            volume = os.fstatvfs(fd)
            capacity = None if volume.f_flag & os.ST_RDONLY else _capacity(volume)
        except OSError:
            capacity = None
        finally:
            os.close(fd)
        check_jobs()
        if capacity is None:
            return JSONResponse({'code': 'storage_unavailable', 'detail': 'Writable storage could not be verified.'},
                                status_code=409)
        if capacity['free_bytes'] < plan['storage_bytes']:
            return JSONResponse({'code': 'insufficient_storage', 'detail': 'Not enough space for the storage allowance.'},
                                status_code=409)
        return start_job('download', {'pack':data.pack, 'plan_id':plan['id'], 'max_bytes':budget,
                         'source_ids':[e['asset'].get('legacy',{}).get('source_id',e['key']) for e in plan['assets']],
                         'enable_kiwix':data.enable_kiwix}, len(plan['assets']), frozen_plan=plan)

    @app.post('/api/jobs/index', status_code=202)
    def index_job(data: IndexRequest, request: Request, fresh: bool = False):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm the local index update')
        with jobs_lock:
            if not fresh and active['id'] is not None:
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

    def origin_resolver():
        from .library_origin import library_origins
        return library_origins(root, identity, resource_root=runtime_context.resource_root if packaged else None)

    def lookup(item_id: int, *, include_origin=False):
        if item_id < 1:
            raise HTTPException(404, 'Item not found')
        fd = _open_root(root, identity)
        os.close(fd)
        with closing(_connect(db)) as con:
            try:
                fields = _ORIGIN_FIELDS if include_origin else CATALOG_FIELDS
                row = con.execute('SELECT ' + _catalog_select(con, fields) + ' FROM files WHERE id=? AND duplicate_of IS NULL AND visible_catalog_path(path)=1',
                    (item_id,)).fetchone()
            except sqlite3.Error as exc:
                raise HTTPException(503, 'Catalog requires reindexing') from exc
        if not row:
            raise HTTPException(404, 'Item not found')
        record = dict(zip(CATALOG_FIELDS, row))
        if record['path'].lower().startswith('maps/packages/'):
            raise HTTPException(404, 'Item not found')
        if include_origin:
            record['origin'] = origin_resolver()(dict(zip(fields, row)))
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
            return onboarding_evidence({'items': [_record(row) for row in rows]}, query=q)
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
        return onboarding_evidence({'items': [_record(row) for row in rows]}, query=q)

    @app.get('/api/items/{item_id}')
    def item(item_id: int, include_origin: bool = False):
        return enrich(lookup(item_id, include_origin=include_origin))

    def enrich(record):
        record = dict(record)
        name = Path(record['path']).name.lower()
        record['preview_available'] = (record['parse_status'] == 'indexed' and
                                       (Path(name).suffix in PREVIEW_EXTENSIONS or name in PREVIEW_NAMES))
        apps = configured_apps()
        labels = {'retroarch': 'Play in RetroArch', 'kiwix': 'Open in Kiwix', 'vscode': 'Open in VS Code',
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
        if not packaged and record['kind'] in {'knowledge', 'maps', 'datasets'} and not record['path'].startswith('knowledge/repos/'):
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
        record['locate_available'] = not packaged
        record['reader_available'] = (Path(record['path']).suffix.lower() in {'.epub', '.mobi'} and
                                      record['size'] <= 32 * 1024 * 1024 and (static_dir / 'reader.html').is_file())
        handoff_ready = any(value['available'] for value in record['handoffs'])
        record['readiness'] = ('Ready offline' if record.get('reader_available') or record['preview_available'] or handoff_ready else
                               'App needed' if record['handoffs'] else 'Limited support')
        setup_actions = {
            'retroarch': 'Play requires a signed RetroArch app and the kit’s SameBoy core on this Mac.',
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
        if handoff_ready and record['handoffs'][0]['app'] == 'retroarch':
            core_present = verified_core(root, identity) is not None
            record['readiness'] = 'Ready offline' if core_present else 'App needed'
            record['ready_action'] = ('Play with the local SameBoy core' if core_present else
                                      'Install the verified Apple Silicon SameBoy core for this kit.')
            record['handoffs'][0]['available'] = core_present
        if record['readiness'] == 'Limited support' and (Path(name).suffix in PREVIEW_EXTENSIONS or name in PREVIEW_NAMES):
            record['ready_action'] = (
                f'This file exceeds the {PREVIEW_FILE_LIMIT:,}-byte text preview limit. Use Locate to open it in a local text reader.'
                if record['size'] > PREVIEW_FILE_LIMIT else
                'Text preview is unavailable because this file is not indexed as text or contains binary data. Refresh the catalog or use Locate.')
        return record

    def registered_inventory():
        """Known viewer registrations and staged installer records; never install or execute."""
        if packaged:
            return [], []
        fd = _open_root(root, identity)
        os.close(fd)
        records, warnings = [], []
        for key, path in configured_apps().items():
            installed = app_available(path)
            metadata = app_metadata['apps'].get(key, {})
            records.append({'id': 'app:' + key, 'name': {'retroarch': 'RetroArch', 'kiwix': 'Kiwix', 'vscode': 'Visual Studio Code',
                'opencode': 'OpenCode', 'zed': 'Zed',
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
                metadata = app_metadata['installers'].get(key, {})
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
        metadata = app_metadata['apps'].get(key, {})
        url = metadata.get('download_url')
        return {'name': metadata.get('name', key), 'description': metadata.get('description'),
                'license': metadata.get('license'),
                'website_url': metadata.get('website_url'), 'license_url': metadata.get('license_url'),
                'download_url': url if isinstance(url, str) and url.startswith('https://') else None,
                'installers': [record for record in records
                               if record.get('app_id') == key and record.get('locate_available')],
                'warnings': warnings}

    @app.get('/api/registered/{record_id}')
    def registered_item(record_id: str, include_origin: bool = False):
        records, _ = registered_inventory()
        for record in records:
            if record['id'] == record_id:
                # App registrations carry no indexed file or enrollment evidence.
                return {**record, 'origin': 'unknown'} if include_origin else record
        raise HTTPException(404, 'Registered item unavailable')

    @app.get('/api/categories')
    def category_inventory():
        """Global indexed membership; search filters never change category visibility."""
        fd = _open_root(root, identity)
        os.close(fd)
        counts = dict.fromkeys(CATEGORIES, 0)
        indexed = dict.fromkeys(CATEGORIES, 0)
        with closing(_connect(db)) as con:
            try:
                rows = con.execute("SELECT path,kind,parse_status='indexed' AND length(body)>0 FROM files WHERE duplicate_of IS NULL AND visible_catalog_path(path)=1 AND path NOT LIKE 'maps/packages/%'")
                for path, kind, has_text in rows:
                    if _internal_map_glyph(path, kind):
                        continue
                    for category in _categories(path, kind):
                        counts[category] += 1
                        indexed[category] += bool(has_text)
            except sqlite3.Error as exc:
                raise HTTPException(503, 'Catalog requires reindexing') from exc
        return {'categories': [
            {'name': category, 'count': counts[category], 'indexed_text_count': indexed[category],
             'visible': not rule.get('hide_when_empty', False) or counts[category] > 0}
            for category, rule in CATEGORY_FORMATS.items()]}

    def unified_catalog(q, category, source='', kind='', readiness='', sort='relevance', offset=0, limit=24):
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
        return onboarding_evidence({**result, 'warnings': warnings}, query=q)

    @app.get('/api/catalog')
    def catalog(q: str = Query('', max_length=200), category: str = '', readiness: str = '',
                source: str = Query('', max_length=200), kind: str = '', scope: str = 'all',
                music_results: bool = False, unified: bool = False, sort: str = 'relevance',
                origin: str = 'all',
                offset: int = Query(0, ge=0, le=1_000_000), limit: int = Query(24, ge=1, le=48)):
        fd = _open_root(root, identity)
        os.close(fd)
        if category and category not in CATEGORIES:
            raise HTTPException(400, 'Unknown catalog category')
        if origin not in {'all', 'personal', 'downloaded', 'bundled', 'unknown'} or (unified and origin != 'all'):
            raise HTTPException(400, 'Unknown Library origin filter')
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
        intent = library_lookup.classify(q)
        lookup_categories = ('Music',) if intent and intent[0] in ('artists', 'albums') else ('Docs', 'Read')
        if intent and origin == 'all' and not (readiness or source or kind) and (not category or category in lookup_categories):
            folders = _category_directories(category) if scope == 'folder' else ()
            return {'lookup': library_answer(intent, folders), 'items': [], 'registered_items': [],
                    'next_offset': None, 'sources': [], 'warnings': []}
        if unified:
            return unified_catalog(q, category, source, kind, readiness, sort, offset, limit)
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
                fields = CATALOG_FIELDS if origin == 'all' else _ORIGIN_FIELDS
                sql = 'SELECT ' + _catalog_select(con, fields) + ',' + excerpt + ' FROM files' + join + ' WHERE ' + ' AND '.join(clauses) + ' ORDER BY ' + order + ' LIMIT 101 OFFSET ?'
                rows = con.execute(sql, (*params, offset)).fetchall()
                sources = [row[0] for row in con.execute("SELECT DISTINCT COALESCE(source_id,'local') FROM files WHERE duplicate_of IS NULL AND visible_catalog_path(path)=1 AND path NOT LIKE 'maps/packages/%' ORDER BY 1 LIMIT 1000")]
            except sqlite3.Error as exc:
                raise HTTPException(503, 'Catalog requires reindexing') from exc
        # Keep the existing bounded scan cursor. Rejected rows advance the
        # offset but do not consume a result slot, just like Readiness.
        resolve_origin = origin_resolver() if origin != 'all' and rows else None
        items, processed = [], 0
        for row in rows[:100]:
            processed += 1
            if resolve_origin and resolve_origin(dict(zip(fields, row))) != origin:
                continue
            record = enrich(dict(zip(CATALOG_FIELDS, row)))
            if resolve_origin:
                record['origin'] = origin
            record['excerpt'] = row[-1][:500] if record['parse_status'] == 'indexed' else ''
            if readiness and record['readiness'] != readiness:
                continue
            items.append(record)
            if len(items) == limit:
                break
        registered, warnings = registered_inventory()
        if origin == 'unknown':
            registered = [{**record, 'origin': 'unknown'} for record in registered]
        elif origin != 'all':
            registered = []
        registered = [record for record in registered if (scope == 'all' or category == 'Apps') and (not category or (category == 'Apps' or (record.get('path') and _category_accepts(record['path'], category)))) and (not category or category == 'Apps') and not kind
                      and (not source or record['source_id'] == source)
                      and (not readiness or record['readiness'] == readiness)
                      and (not q.strip() or any(token.lower() in (record['name'] + ' ' + (record['path'] or '')).lower() for token in tokens))]
        return onboarding_evidence({'items': items, 'registered_items': registered if offset == 0 else [],
                'next_offset': offset + processed if processed < len(rows) else None,
                'sources': sorted(set(sources) | {'configured-apps', 'provisioning'}), 'warnings': warnings}, query=q)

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
        os.close(_open_root(root, identity))
        with closing(_connect(db)) as con:
            _catalog_status(con)
            try:
                candidates = con.execute("SELECT id FROM files WHERE duplicate_of IS NULL AND visible_catalog_path(path)=1 AND path NOT LIKE 'maps/packages/%' "
                                         'ORDER BY indexed_at DESC,id DESC LIMIT 60').fetchall()
            except sqlite3.Error as exc:
                raise _catalog_sql_error(exc) from exc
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
        os.close(_open_root(root, identity))
        return {'ready': ready, 'recent': recent, 'settings': settings, 'memory_error': memory_error}

    @app.post('/api/items/{item_id}/recent')
    def record_recent(item_id: int, request: Request):
        require_write(request)
        record = home_item(item_id)
        return {'saved': memory_call(memory.record_recent, item_id, record['path'])}

    @app.get('/api/items/{item_id}/preview')
    def preview(item_id: int, q: str = Query('', max_length=200)):
        record = lookup(item_id)
        name = Path(record['path']).name.lower()
        if record['parse_status'] != 'indexed' or (Path(name).suffix not in PREVIEW_EXTENSIONS and name not in PREVIEW_NAMES):
            raise HTTPException(415, 'Preview is not supported for this format')
        with _item_file(root, identity, record['path'], record['kind']) as (fd, _, file_stat):
            if file_stat.st_size > PREVIEW_FILE_LIMIT:
                raise HTTPException(413, 'File is too large to preview')
            raw = os.read(fd, (PREVIEW_FILE_LIMIT if q.strip() else PREVIEW_TEXT_LIMIT) + 1)
            after = os.fstat(fd)
            if (after.st_size, after.st_mtime_ns) != (file_stat.st_size, file_stat.st_mtime_ns):
                raise HTTPException(409, 'File changed while opening. Retry the passage.')
        if b'\x00' in raw[:1024]:
            raise HTTPException(415, 'Binary file preview is not supported')
        if q.strip():
            from .search_navigation import passage_window
            return passage_window(raw.decode('utf-8', errors='replace'), q)
        return onboarding_evidence({'text': raw[:PREVIEW_TEXT_LIMIT].decode('utf-8', errors='replace'),
                'truncated': len(raw) > PREVIEW_TEXT_LIMIT or file_stat.st_size > PREVIEW_TEXT_LIMIT}, record=record)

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
            open_document(handoff.app, fd, Path(record['path']).name)
        return {'status': 'opened', 'app': handoff.app, 'item_id': item_id}

    def open_document(app_name, document_fd, filename=None):
        app_path = configured_apps().get(app_name)
        if not app_available(app_path):
            raise HTTPException(503, 'Requested app is not installed')
        try:
            app_fd = os.open(app_path, os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                app_reference = file_identity_path(app_fd)
                document_reference = file_identity_path(document_fd)
                if app_name == 'retroarch' and launcher is None:
                    native_handoff(app_name, app_reference)
                    launch_game(root, identity, app_reference / 'Contents/MacOS/RetroArch',
                                document_fd, filename, file_identity_path)
                elif launcher is None:
                    native_handoff(app_name, app_reference, document_reference)
                else:
                    launcher(app_reference, document_reference)
            finally:
                os.close(app_fd)
        except (OSError, StorageError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise HTTPException(503, 'App handoff failed') from exc

    from .reader import register_reader
    frame_origin = None
    if launcher_sessions is not None:
        frame_origin = launcher_sessions.origin
    elif cli_reader_ports:
        frame_origin = f'http://127.0.0.1:{cli_reader_ports[0]} http://localhost:{cli_reader_ports[0]}'
    register_reader(app, root, identity, _item_file, lookup, require_write, memory_call, memory, static_dir,
                    frame_origin=frame_origin)
    from .books import register_books
    register_books(app, lambda: _connect(db), lookup,
                   lambda record: _item_file(root, identity, record['path'], record['kind']),
                   lambda: memory_call(memory.reading_progress))

    if not packaged:
        from .translation import register_translation
        register_translation(app, root, identity, _item_file)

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
        # Search previews share the main app. Only the owned listener may render books.
        frame_sources = reader_origin or "'none'"
        return FileResponse(index, headers={'Cache-Control': 'no-store',
            'Content-Security-Policy': f"default-src 'self'; frame-src {frame_sources}; connect-src 'self'; img-src 'self' data: blob:; style-src 'self'; style-src-attr 'unsafe-inline'; worker-src 'self' blob:; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"})

    app.mount('/assets', StaticFiles(directory=static_dir / 'assets', check_dir=False), name='assets')
    return app


def __getattr__(name):
    # Preserve uvicorn offline_kit.web:app without constructing a checkout app
    # when a packaged caller imports only create_app.
    if name != 'app':
        raise AttributeError(name)
    from .legacy_startup import inspect_startup
    readiness = inspect_startup(ROOT)
    for warning in readiness['warnings'][:2]:
        print(warning['message'][:512], file=sys.stderr)
    login_fd = os.environ.pop('OFFLINE_KIT_LOGIN_OUTPUT_FD', None)
    instance = create_app(login_output_fd=int(login_fd) if login_fd is not None else None)
    globals()['app'] = instance
    return instance

#!/usr/bin/env python3
"""Offline, incremental SQLite FTS5 index. No downloads and no external packages."""
import argparse
from contextlib import closing, nullcontext
import datetime as dt
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import zlib
import sys
import time
import zipfile
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'python' / 'index-tools'))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from catalog_visibility import visible_catalog_path
from offline_kit.content_catalog import load_catalog
from offline_kit.content_plans import legacy_view
from offline_kit.content_install import InstallStore, BASE
from offline_kit import content_index
from offline_kit.catalog_writer import open_catalog as _open_catalog
from offline_kit.paths import LAYOUT_VERSION
from scripts.path_bootstrap import PathError, read_paths, checkout_guard, writer_paths
from scripts.storage import StorageError, WorkspaceGuard, identity_token, path_identity

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / 'index/catalog.sqlite'
SOURCES = ('knowledge', 'repositories', 'projects', 'datasets', 'maps', 'media')
OMIT = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', 'dist', 'build', '.next', '.cache', '.pytest_cache'}
from file_types import TEXT_EXTENSIONS as TEXT_EXT, TEXT_NAMES as TEXT_NAME, private_file, private_directory
MAX_BYTES = 512_000
MAX_EXTRACTED_BYTES = 16 * 1024 * 1024
MAX_ARCHIVE_BYTES = 128 * 1024 * 1024
PARSER_TIMEOUT = 10


class ExpectedWorkspaceGuard:
    """Keep the parent's volume identity pinned across process creation and scan."""

    def __init__(self, guard, workspace, expected_identity, version=LAYOUT_VERSION):
        self.guard = guard
        self.root = workspace
        self.expected_identity = expected_identity
        self.version = version
        self.check()

    def check(self):
        self.guard.check()
        if identity_token(path_identity(self.root)) != self.expected_identity:
            raise StorageError('Workspace identity changed since the indexing request')


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as file:
        for block in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


AUDIO_FORMATS = {'.mp3': 'mp3', '.m4a': 'mov', '.flac': 'flac', '.wav': 'wav',
                 '.ogg': 'ogg', '.aac': 'aac', '.aiff': 'aiff'}


MEDIA_FORMATS = {**AUDIO_FORMATS, '.mp4': 'mov', '.mov': 'mov', '.m4v': 'mov',
                '.mkv': 'matroska', '.webm': 'matroska', '.avi': 'avi'}


def media_duration(path):
    """Read local media metadata during indexing so browsing needs no probes."""
    probe = shutil.which('ffprobe')
    if probe:
        try:
            result = subprocess.run([probe, '-v', 'error', '-protocol_whitelist', 'file',
                                     '-f', MEDIA_FORMATS[path.suffix.lower()], '-show_entries',
                                     'format=duration', '-of', 'csv=p=0', str(path)],
                                    capture_output=True, timeout=5)
            if result.returncode == 0 and re.fullmatch(rb'[0-9]+(?:\.[0-9]+)?', result.stdout.strip()):
                return float(result.stdout)
        except (OSError, subprocess.TimeoutExpired):
            pass
    if path.suffix.lower() in AUDIO_FORMATS:
        try:
            result = subprocess.run(['/usr/bin/afinfo', str(path)], capture_output=True, timeout=5)
            match = re.search(rb'^estimated duration:\s*([0-9]+(?:\.[0-9]+)?) sec', result.stdout, re.M)
            if result.returncode == 0 and match:
                return float(match[1])
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def ignored(p):
    n = p.name.lower()
    return n == '.ds_store' or private_file(n)


def _validate_catalog_path(root, db):
    if db != root / 'index/catalog.sqlite':
        raise StorageError('Catalog must be inside the workspace index directory')
    root_stat = root.stat(follow_symlinks=False)
    if not stat.S_ISDIR(root_stat.st_mode):
        raise StorageError('Workspace root is unsafe')
    for path in (db.parent, db, *(Path(str(db) + suffix) for suffix in ('-journal', '-wal', '-shm'))):
        try:
            info = path.stat(follow_symlinks=False)
        except FileNotFoundError:
            continue
        expected = stat.S_ISDIR if path == db.parent else stat.S_ISREG
        if (not expected(info.st_mode) or info.st_dev != root_stat.st_dev or
                (path != db.parent and info.st_nlink != 1)):
            raise StorageError('Catalog path is unsafe; symlinks and other filesystems are not allowed')


def _read_catalog():
    # Retain the indexer's SQLite sidecar checks alongside role validation.
    _validate_catalog_path(ROOT, DB)
    paths = read_paths(ROOT)
    db = paths.resolve('catalog')
    if not db.exists():
        return paths, None
    return paths, sqlite3.connect(f'file:{quote(str(db))}?mode=ro', uri=True)


def db_connect(root=None, *, paths=None):
    db = DB if root is None else root / 'index/catalog.sqlite'
    root = ROOT if root is None else root
    _validate_catalog_path(root, db)
    try:
        paths = paths or writer_paths(root, checkout_guard(root))
        if not os.path.samestat(root.stat(follow_symlinks=False), paths.resolve('workspace').stat()):
            raise StorageError('Catalog workspace mismatch')
        con = _open_catalog(paths, db.name)
        try:
            _initialize_catalog(con, paths)
            con.check()
            return con
        except BaseException:
            con.close()
            raise
    except PathError as exc:
        raise StorageError('Catalog location unavailable') from exc


def _initialize_catalog(con, paths):
    con.execute('PRAGMA busy_timeout=5000')
    had_file_fts = bool(con.execute(
        "SELECT 1 FROM sqlite_master WHERE name='files_fts'").fetchone())
    if con.execute("SELECT 1 FROM sqlite_master WHERE name='files'").fetchone() and not con.execute(
            "SELECT 1 FROM sqlite_master WHERE name='library_passages_fts'").fetchone():
        name = 'catalog.before-receipts-' + str(time.time_ns()) + '.sqlite'
        con.check()
        with closing(_open_catalog(paths, name, backup_of=con)) as target:
            def check_backup(status, remaining, total):
                con.check()
                target.check()

            con.check()
            con.backup(target, pages=256, progress=check_backup)
            target.check()
    con.check()
    con.executescript('BEGIN;\n' + content_index.SCHEMA + '\nCOMMIT;')
    con.executescript('''
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, body TEXT NOT NULL DEFAULT '',
            size INTEGER NOT NULL, modified_ns INTEGER NOT NULL, kind TEXT NOT NULL,
            content_id TEXT, source_id TEXT, source_url TEXT, source_version TEXT,
            license TEXT, sha256 TEXT, indexed_at REAL, extract_adapter TEXT,
            source_published_at TEXT, source_verified_at REAL,
            parse_status TEXT NOT NULL DEFAULT 'unsupported', parse_error TEXT,
            duplicate_of INTEGER REFERENCES files(id), last_verified REAL,
            archive_path TEXT
        );
        CREATE TABLE IF NOT EXISTS book_tags (
            path TEXT PRIMARY KEY, size INTEGER NOT NULL, modified_ns INTEGER NOT NULL,
            title TEXT NOT NULL, authors TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chunks (
            file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
            ordinal INTEGER NOT NULL, start_offset INTEGER NOT NULL,
            end_offset INTEGER NOT NULL, locator TEXT,
            PRIMARY KEY(file_id, ordinal)
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS files_fts USING fts5(
            name, path, body, content='files', content_rowid='id'
        );
        CREATE TRIGGER IF NOT EXISTS file_add AFTER INSERT ON files BEGIN
            INSERT INTO files_fts(rowid,name,path,body) VALUES(new.id,new.name,new.path,new.body);
        END;
        CREATE TRIGGER IF NOT EXISTS file_del AFTER DELETE ON files BEGIN
            INSERT INTO files_fts(files_fts,rowid,name,path,body) VALUES('delete',old.id,old.name,old.path,old.body);
        END;
        CREATE TRIGGER IF NOT EXISTS file_update AFTER UPDATE ON files BEGIN
            INSERT INTO files_fts(files_fts,rowid,name,path,body) VALUES('delete',old.id,old.name,old.path,old.body);
            INSERT INTO files_fts(rowid,name,path,body) VALUES(new.id,new.name,new.path,new.body);
        END;
    ''')
    # Existing v1 catalogues are upgraded in-place inside SQLite's transaction
    # boundary. Derived indexes remain rebuildable if an upgrade is interrupted.
    existing = {row[1] for row in con.execute('PRAGMA table_info(files)')}
    additions = {
        'duration_seconds': 'REAL',
        'content_id': 'TEXT', 'source_id': 'TEXT', 'source_url': 'TEXT',
        'source_version': 'TEXT', 'license': 'TEXT', 'sha256': 'TEXT',
        'indexed_at': 'REAL', 'extract_adapter': 'TEXT',
        'parse_status': "TEXT NOT NULL DEFAULT 'unsupported'", 'parse_error': 'TEXT',
        'duplicate_of': 'INTEGER', 'last_verified': 'REAL', 'archive_path': 'TEXT',
        'source_published_at': 'TEXT', 'source_verified_at': 'REAL',
    }
    for name, declaration in additions.items():
        if name not in existing:
            con.execute(f'ALTER TABLE files ADD COLUMN {name} {declaration}')
    if not had_file_fts:
        # External-content FTS needs the old rows before its first update trigger.
        con.execute("INSERT INTO files_fts(files_fts) VALUES('rebuild')")
        con.commit()


def chunk_rows(body, adapter):
    """Return inspectable text spans for a file or archive member/page."""
    if not body:
        return []
    if adapter in {'zip-text-v1', 'zip-text-v2'}:
        matches = list(re.finditer(r'^\[archive:([^\]]+)\]\n', body, re.M))
    elif adapter in {'pypdf-v1', 'pypdf-v2'}:
        matches = list(re.finditer(r'^\[page ([0-9]+)\]\n', body, re.M))
    else:
        matches = []
    if not matches:
        return [(0, len(body), None)]
    return [(match.start(), matches[i + 1].start() if i + 1 < len(matches) else len(body), match.group(1))
            for i, match in enumerate(matches)]


def replace_chunks(con, file_id, body, adapter):
    con.execute('DELETE FROM chunks WHERE file_id=?', (file_id,))
    con.executemany('INSERT INTO chunks(file_id,ordinal,start_offset,end_offset,locator) VALUES(?,?,?,?,?)',
                    [(file_id, ordinal, start, end, locator)
                     for ordinal, (start, end, locator) in enumerate(chunk_rows(body, adapter))])


def _source_registry_path(root=None, *, resource_root=None):
    workspace = Path(ROOT if root is None else root).absolute()
    resources = Path(resource_root).absolute() if resource_root is not None else workspace
    manifest_path = resources / 'config' / 'library-packs.json'
    if resource_root is not None:
        resolved_resources = resources.resolve(strict=True)
        resolved_workspace = workspace.resolve(strict=True)
        if (resolved_resources.is_relative_to(resolved_workspace) or
                resolved_workspace.is_relative_to(resolved_resources)):
            raise StorageError('Application resources and workspace must be separate')
        for path in (resources, resources / 'config', manifest_path):
            info = path.stat(follow_symlinks=False)
            expected = stat.S_ISREG if path == manifest_path else stat.S_ISDIR
            if not expected(info.st_mode):
                raise StorageError('Bundled source registry is unsafe')
    return manifest_path


def source_registry(root=None, *, resource_root=None, paths=None):
    """Read bundled defaults separately from SSD-owned content and receipts.

    Legacy CLI callers retain checkout-local configuration. Packaged callers
    explicitly supply the immutable backend resource tree; an SSD configuration
    file must not override those defaults.
    """
    manifest_path = (paths.resolve('source_registry') if paths is not None
                     else _source_registry_path(root, resource_root=resource_root))
    if not manifest_path.exists():
        return {}
    manifest = legacy_view(load_catalog(manifest_path))
    return {
        item['destination']: {
            'content_id': item['id'], 'source_id': item['pack'],
            'source_url': item['source_url'], 'source_version': item.get('version') or item.get('edition'),
            'license': item['license'],
            'source_published_at': item.get('published_at'),
            'source_verified_at': dt.datetime.fromisoformat(item['verified_at'].replace('Z', '+00:00')).timestamp() if item.get('verified_at') else None,
        }
        for item in manifest['sources']
    }


class DocumentHTMLParser(HTMLParser):
    """Extract readable blocks without executing HTML or flattening API sections."""
    BLOCKS = {'p', 'div', 'section', 'article', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
              'ul', 'ol', 'li', 'dl', 'dt', 'dd', 'pre', 'table', 'tr', 'blockquote', 'br', 'hr'}
    HIDDEN = {'script', 'style', 'noscript', 'template', 'nav'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        if tag in self.HIDDEN:
            self.hidden.append(tag)
        if not self.hidden and tag in self.BLOCKS:
            self.parts.append('\n\n')

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag in self.BLOCKS:
            self.parts.append('\n\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(re.sub(r'\s+', ' ', data))

    def text(self):
        return '\n\n'.join(block.strip() for block in
                            re.split(r'\n\s*\n', ''.join(self.parts)) if block.strip())


def _parser_rss(pid):
    """macOS does not enforce RLIMIT_AS/DATA; supervise resident memory instead."""
    import ctypes
    import struct
    libproc = ctypes.CDLL('/usr/lib/libproc.dylib', use_errno=True)
    libproc.proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64,
                                   ctypes.c_void_p, ctypes.c_int]
    libproc.proc_pidinfo.restype = ctypes.c_int
    info = ctypes.create_string_buffer(256)
    size = libproc.proc_pidinfo(pid, 4, 0, info, len(info))  # PROC_PIDTASKINFO
    if size < 16:
        import errno
        if ctypes.get_errno() == errno.ESRCH:
            return None
        raise RuntimeError('Cannot supervise parser memory')
    return struct.unpack_from('=QQ', info.raw)[1]  # pti_resident_size


def _run_parser(command, fd):
    # Keep extracted content in memory, not in host temporary files. The trusted
    # worker bounds text before JSON encoding (at most 100 MiB serialized).
    with subprocess.Popen(command, pass_fds=(fd,), stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        deadline = time.monotonic() + PARSER_TIMEOUT
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, PARSER_TIMEOUT)
                if sys.platform == 'darwin' and process.poll() is None:
                    rss = _parser_rss(process.pid)
                    if rss is not None and rss > 512 * 1024 * 1024:
                        raise subprocess.TimeoutExpired(command, PARSER_TIMEOUT)
                try:
                    output, _ = process.communicate(timeout=min(.05, remaining))
                    return subprocess.CompletedProcess(command, process.returncode, output)
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()


def index_book_tags(con, path, relative, st):
    if con.execute('SELECT 1 FROM book_tags WHERE path=? AND size=? AND modified_ns=?',
                   (relative, st.st_size, st.st_mtime_ns)).fetchone():
        return
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        run = _run_parser([sys.executable, str(Path(__file__).with_name('extract_worker.py')),
                           str(fd), str(st.st_size), path.name, '', '--book-tags'], fd)
        if run.returncode:
            return
        title, authors = json.loads(run.stdout)
    except (subprocess.TimeoutExpired, RuntimeError, ValueError):
        return
    finally:
        os.close(fd)
    con.execute('INSERT OR REPLACE INTO book_tags VALUES(?,?,?,?,?)',
                (relative, st.st_size, st.st_mtime_ns, title, json.dumps(authors)))


def extract_text(path, size, filename, *, member=None, file_descriptor=None):
    """Run complex, untrusted parsers outside the catalog process."""
    suffix = Path(filename).suffix.lower()
    if suffix not in {'.zip', '.pdf'}:
        return _extract_text(path, size, filename, file_descriptor=file_descriptor)
    if size > (MAX_ARCHIVE_BYTES if suffix == '.zip' else MAX_BYTES):
        return '', 'size_skipped', None, None
    fd = os.dup(file_descriptor) if file_descriptor is not None else os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError('Parser input is not a regular file')
        try:
            result = _run_parser(
                [sys.executable, str(Path(__file__).with_name('extract_worker.py')),
                 str(fd), str(size), filename] + ([member] if member is not None else []), fd)
        except subprocess.TimeoutExpired:
            return '', 'resource_limited', None, 'parser time or memory budget exceeded'
        except RuntimeError:
            return '', 'parser_error', None, 'parser supervision unavailable'
    finally:
        os.close(fd)
    if result.returncode == 74:
        raise OSError('Parser could not read source file')
    if result.returncode:
        return '', 'parser_error', None, 'parser failed or exceeded resource budget'
    try:
        value = json.loads(result.stdout)
        if (not isinstance(value, list) or len(value) != 4 or
                not isinstance(value[0], str) or
                len(value[0].encode('utf-8')) > MAX_EXTRACTED_BYTES):
            raise ValueError('invalid parser result')
        return tuple(value)
    except (ValueError, UnicodeError):
        return '', 'parser_error', None, 'invalid or oversized parser result'


def _extract_text(path, size, filename, *, member=None, file_descriptor=None):
    """MVP extraction registry: safe, bounded UTF-8-ish plaintext and Markdown."""
    suffix = Path(filename).suffix.lower()
    if suffix == '.zip':
        try:
            with zipfile.ZipFile(path) as archive:
                members = archive.infolist()
                unsafe = any(any(ord(c)<32 or c==']' for c in info.filename) or Path(info.filename).is_absolute() or '..' in Path(info.filename).parts or (info.external_attr >> 16) & 0o170000 == 0o120000 for info in members)
                expanded = sum(info.file_size for info in members)
                if unsafe or len(members) > 10_000 or expanded > 100_000_000:
                    return '', 'archive_unsafe', 'zip-inspect-v1', 'archive limits exceeded'
                if member is not None:
                    matching = [info for info in members if info.filename == member]
                    if len(matching) != 1 or matching[0].is_dir():
                        return '', 'member_missing', 'zip-member-v1', 'member absent or ambiguous'
                    info = matching[0]
                    if info.flag_bits & 1:
                        return '', 'archive_encrypted', 'zip-member-v1', 'encrypted ZIP member'
                    if info.file_size > MAX_BYTES:
                        return '', 'size_skipped', 'zip-member-v1', None
                    if Path(member).suffix.lower() not in TEXT_EXT or ignored(Path(member)):
                        return '', 'unsupported', 'zip-member-v1', None
                    raw = archive.read(info)
                    if b'\0' in raw[:1024]:
                        return '', 'binary_skipped', 'zip-member-v1', None
                    body = raw.decode('utf-8', errors='replace')
                    if Path(member).suffix.lower() == '.html':
                        parser = DocumentHTMLParser(); parser.feed(body); parser.close(); body = parser.text()
                    return body, 'indexed', 'zip-member-v1', None
                text = []
                text_bytes = 0
                for info in members:
                    member = Path(info.filename)
                    if (info.is_dir() or info.file_size > MAX_BYTES or
                            any(part.lower() in OMIT for part in member.parts) or ignored(member) or
                            member.suffix.lower() not in TEXT_EXT):
                        continue
                    if info.flag_bits & 1:
                        return '', 'archive_encrypted', 'zip-inspect-v1', 'encrypted ZIP member'
                    raw = archive.read(info)
                    if b'\0' not in raw[:1024]:
                        segment = f'[archive:{info.filename}]\n' + raw.decode('utf-8', errors='replace').replace('[archive:', '[source text: archive:')
                        text_bytes += len(segment.encode('utf-8')) + 2
                        if text_bytes > MAX_EXTRACTED_BYTES:
                            return '', 'resource_limited', 'zip-inspect-v1', 'extracted text budget exceeded'
                        text.append(segment)
            return '\n\n'.join(text), 'indexed', 'zip-text-v2', None
        except NotImplementedError:
            return '', 'archive_unsupported', 'zip-inspect-v1', 'unsupported ZIP feature'
        except (RuntimeError, EOFError, ValueError, zlib.error):
            return '', 'archive_corrupt', 'zip-inspect-v1', 'unreadable ZIP member'
        except zipfile.BadZipFile:
            return '', 'archive_corrupt', 'zip-inspect-v1', 'invalid zip archive'
    if size > MAX_BYTES:
        return '', 'size_skipped', None, None
    if suffix == '.pdf':
        if PdfReader is None:
            return '', 'pdf_tool_missing', None, 'install pypdf to the SSD-local index tools directory'
        try:
            reader = PdfReader(path)
            if reader.is_encrypted:
                return '', 'pdf_encrypted', 'pypdf-v2', 'encrypted PDF'
            pages = []
            text_bytes = 0
            for number, page in enumerate(reader.pages, start=1):
                text = re.sub(r'\[page (\d+)\]', r'[source text: page \1]', page.extract_text() or '')
                if text:
                    segment = f'[page {number}]\n{text}'
                    text_bytes += len(segment.encode('utf-8')) + 2
                    if text_bytes > MAX_EXTRACTED_BYTES:
                        return '', 'resource_limited', 'pypdf-v2', 'extracted text budget exceeded'
                    pages.append(segment)
            return '\n\n'.join(pages), 'indexed', 'pypdf-v2', None
        except (MemoryError, OSError):
            raise
        except Exception as exc:
            return '', 'pdf_error', 'pypdf-v2', str(exc)[:200]
    if suffix not in TEXT_EXT and filename.lower() not in TEXT_NAME:
        return '', 'unsupported', None, None
    if file_descriptor is None:
        raw = path.read_bytes()
    else:
        # Reopening /dev/fd on macOS can block in a packaged app. Read the
        # already pinned descriptor without moving the caller's file offset.
        if not stat.S_ISREG(os.fstat(file_descriptor).st_mode):
            raise OSError('Parser input is not a regular file')
        parts, offset = [], 0
        while offset <= MAX_BYTES:
            part = os.pread(file_descriptor, min(65536, MAX_BYTES + 1 - offset), offset)
            if not part:
                break
            parts.append(part)
            offset += len(part)
        if offset > MAX_BYTES:
            return '', 'size_skipped', None, None
        raw = b''.join(parts)
    if b'\0' in raw[:1024]:
        return '', 'binary_skipped', None, None
    body = raw.decode('utf-8', errors='replace')
    if suffix == '.html':
        parser = DocumentHTMLParser()
        parser.feed(body)
        parser.close()
        return parser.text(), 'indexed', 'html-v2', None
    adapter = 'markdown-v1' if suffix == '.md' else 'plaintext-v1'
    return body, 'indexed', adapter, None


def scan(guard=None, *, root=None, rebuild=False, resource_root=None):
    # Internal fixture callers still pin the directory; the CLI requires a real volume.
    workspace = ROOT if root is None else root
    guard = guard or checkout_guard(workspace)
    guard.check()
    if resource_root is not None:
        _source_registry_path(workspace, resource_root=resource_root)
    for group in SOURCES:
        base = workspace / group
        try:
            source = base.stat(follow_symlinks=False)
        except FileNotFoundError:
            continue
        if not stat.S_ISDIR(source.st_mode) or source.st_dev != workspace.stat().st_dev:
            raise StorageError(f'Unsafe source directory: {group}')
    try:
        paths = writer_paths(workspace, guard, resources=resource_root)
        if isinstance(guard, ExpectedWorkspaceGuard):
            paths.verify_handoff(guard.version, guard.expected_identity)
        paths.resolve('source_registry')
        managed = paths.resolve('install_registry').exists()
    except PathError as exc:
        raise StorageError(exc.code) from exc
    store = InstallStore(workspace, guard)
    with store.locked() if managed else nullcontext():
        state = content_index.snapshot(store) if managed else None
        con = db_connect(root, paths=paths)
        try:
            if state:
                store.write(f'{BASE}/index.json', {'state':'running', 'fingerprint':state['fingerprint'], 'updated_at':time.time()})
            result = _scan(con, guard, workspace, store=store, receipt_state=state,
                           rebuild=rebuild, resource_root=resource_root, paths=paths)
            if result:
                if state:
                    store.write(f'{BASE}/index.json', {'state':'failed', 'updated_at':time.time()})
                return result
            con.check()
            if state:
                content_index.acknowledge(store, state)
            return result
        except BaseException:
            con.rollback()
            if state:
                con.check()
                store.write(f'{BASE}/index.json', {'state':'failed', 'fingerprint':state['fingerprint'], 'updated_at':time.time()})
            raise
        finally:
            con.close()


def _scan(con, guard, workspace, *, store=None, receipt_state=None, rebuild=False,
          resource_root=None, selected_paths=None, paths=None):
    def walk_error(error):
        raise error

    try:
        registry = source_registry(workspace, resource_root=resource_root, paths=paths) if selected_paths is None else {}
    except PathError as exc:
        raise StorageError('Source registry location changed') from exc
    except ValueError:
        if not receipt_state: raise
        registry = {}
    if receipt_state:
        registry.update(content_index.provenance(receipt_state, store))
    found, count_new, unchanged, errors = set(), 0, 0, 0
    con.check()
    con.execute('BEGIN')
    if rebuild:
        con.execute('UPDATE files SET modified_ns=-1')
    for group in (SOURCES if selected_paths is None else ('knowledge',)):
        guard.check()
        base = workspace / group
        if not base.exists():
            continue
        walked = (os.walk(base, followlinks=False, onerror=walk_error) if selected_paths is None else
                  [(str((workspace / item).parent), [], [(workspace / item).name]) for item in selected_paths])
        for directory, dirs, files in walked:
            guard.check()
            if '.copy-in-progress' in dirs or '.clone-in-progress' in dirs:
                dirs[:] = []
                continue
            dirs[:] = [x for x in dirs if x not in OMIT and not private_directory(x)
                       and not (Path(directory)/x).is_symlink()
                       and not (group == 'maps' and Path(directory) == base and x == 'packages')]
            for filename in files:
                guard.check()
                path = Path(directory)/filename
                if path.is_symlink() or ignored(path) or not visible_catalog_path(path.relative_to(workspace).as_posix()):
                    continue
                try:
                    st = path.stat()
                    if not path.is_file():
                        continue
                    relative = path.relative_to(workspace).as_posix()
                    found.add(relative)
                    provenance = registry.get(relative, {})
                    prev = con.execute('''SELECT size,modified_ns,source_url,source_version,license,
                        source_published_at,source_verified_at,parse_status,extract_adapter,duration_seconds FROM files WHERE path=?''', (relative,)).fetchone()
                    if (group == 'knowledge' and path.suffix.lower() in {'.epub', '.mobi', '.pdf'}
                            and st.st_size <= MAX_ARCHIVE_BYTES):
                        index_book_tags(con, path, relative, st)
                    is_media = path.suffix.lower() in MEDIA_FORMATS
                    duration = None
                    if is_media:
                        if prev and prev[:2] == (st.st_size, st.st_mtime_ns) and prev[9] is not None:
                            duration = prev[9]
                        else:
                            duration = media_duration(path)
                            if prev:
                                con.execute('UPDATE files SET duration_seconds=? WHERE path=?', (duration, relative))
                    if (prev and prev[:8] == (st.st_size, st.st_mtime_ns, provenance.get('source_url'), provenance.get('source_version'),
                                provenance.get('license'), provenance.get('source_published_at'), provenance.get('source_verified_at'), 'indexed') and
                            (path.suffix.lower() != '.html' or prev[8] == 'html-v2') and
                            (path.suffix.lower() != '.pdf' or prev[8] == 'pypdf-v2') and
                            (path.suffix.lower() != '.zip' or prev[8] == 'zip-text-v2')):
                        unchanged += 1
                        continue
                    if (prev and prev[:7] == (st.st_size, st.st_mtime_ns, provenance.get('source_url'),
                            provenance.get('source_version'), provenance.get('license'), provenance.get('source_published_at'),
                            provenance.get('source_verified_at')) and st.st_size > MAX_BYTES and
                            (path.suffix.lower() != '.zip' or prev[8] == 'zip-text-v2')):
                        unchanged += 1
                        continue
                    # Cache stable unsupported files without freezing parser failures
                    # or suppressing extraction when support is added later.
                    if (prev and prev[:8] == (st.st_size, st.st_mtime_ns, provenance.get('source_url'),
                            provenance.get('source_version'), provenance.get('license'),
                            provenance.get('source_published_at'), provenance.get('source_verified_at'), 'unsupported')
                            and prev[8] is None and st.st_size <= MAX_BYTES
                            and path.suffix.lower() not in TEXT_EXT | {'.zip', '.pdf'}
                            and filename.lower() not in TEXT_NAME
                            and provenance.get('index_policy') not in ('metadata_only', 'metadata-only', 'none')):
                        unchanged += 1
                        continue
                    if provenance.get('index_policy') in ('metadata_only', 'metadata-only', 'none'):
                        body, parse_status, adapter, parse_error = '', 'metadata_only', None, None
                    else:
                        body, parse_status, adapter, parse_error = extract_text(path, st.st_size, filename)
                    content_id = provenance.get('content_id', f'path:{relative}')
                    digest = sha256(path)
                    con.check()
                    verified_at = time.time()
                    archive_path = relative if path.suffix.lower() == '.zip' else None
                    canonical = con.execute('SELECT id FROM files WHERE sha256=? AND COALESCE(source_id, "")=COALESCE(?, "") AND path<>? AND duplicate_of IS NULL LIMIT 1',
                                            (digest, provenance.get('source_id'), relative)).fetchone()
                    # A rename retains the stable SQLite/FTS identity when the
                    # same content hash is no longer present at its old path.
                    moved = con.execute('SELECT id,path FROM files WHERE sha256=? AND path<>? LIMIT 1', (digest, relative)).fetchone()
                    if selected_paths is None and moved and moved[1] not in found and not (workspace / moved[1]).exists():
                        con.execute('UPDATE files SET path=?,name=?,body=?,size=?,modified_ns=?,kind=?,content_id=?,source_id=?,source_url=?,source_version=?,license=?,source_published_at=?,source_verified_at=?,indexed_at=?,extract_adapter=?,parse_status=?,parse_error=?,last_verified=?,archive_path=? WHERE id=?',
                                    (relative, filename, body, st.st_size, st.st_mtime_ns, group, content_id, provenance.get('source_id'), provenance.get('source_url'), provenance.get('source_version'), provenance.get('license'), provenance.get('source_published_at'), provenance.get('source_verified_at'), verified_at, adapter, parse_status, parse_error, verified_at, archive_path, moved[0]))
                        con.execute('UPDATE files SET duration_seconds=? WHERE id=?', (duration, moved[0]))
                        replace_chunks(con, moved[0], body, adapter)
                        count_new += 1
                        continue
                    con.execute('''INSERT INTO files(path,name,body,size,modified_ns,kind,content_id,source_id,source_url,
                        source_version,license,sha256,indexed_at,extract_adapter,parse_status,parse_error,duplicate_of,source_published_at,source_verified_at,last_verified,archive_path)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                        ON CONFLICT(path) DO UPDATE SET name=excluded.name,body=excluded.body,size=excluded.size,
                        modified_ns=excluded.modified_ns,kind=excluded.kind,content_id=excluded.content_id,
                        source_id=excluded.source_id,source_url=excluded.source_url,source_version=excluded.source_version,
                        license=excluded.license,sha256=excluded.sha256,indexed_at=excluded.indexed_at,
                        extract_adapter=excluded.extract_adapter,parse_status=excluded.parse_status,parse_error=excluded.parse_error,duplicate_of=excluded.duplicate_of,
                        source_published_at=excluded.source_published_at,source_verified_at=excluded.source_verified_at,
                        last_verified=excluded.last_verified,archive_path=excluded.archive_path''',
                        (relative, filename, body, st.st_size, st.st_mtime_ns, group, content_id,
                         provenance.get('source_id'), provenance.get('source_url'), provenance.get('source_version'),
                         provenance.get('license'), digest, time.time(), adapter, parse_status, parse_error, canonical[0] if canonical else None,
                         provenance.get('source_published_at'), provenance.get('source_verified_at'), verified_at, archive_path))
                    file_id = con.execute('SELECT id FROM files WHERE path=?', (relative,)).fetchone()[0]
                    if is_media:
                        con.execute('UPDATE files SET duration_seconds=? WHERE id=?', (duration, file_id))
                    replace_chunks(con, file_id, body, adapter)
                    count_new += 1
                except (OSError, sqlite3.Error) as ex:
                    errors += 1
                    print(f'Error indexing {path}: {ex}', file=sys.stderr)
    guard.check()
    con.check()
    deleted = 0
    if not errors:
        old = [r[0] for r in con.execute('SELECT path FROM files') if r[0] not in found and
               (selected_paths is None or r[0] in selected_paths)]
        for relative in old:
            con.execute('DELETE FROM files WHERE path=?', (relative,))
        if selected_paths is None:
            con.execute('DELETE FROM book_tags WHERE path NOT IN (SELECT path FROM files)')
        deleted = len(old)
        # A removed or modified canonical file must not hide surviving copies.
        groups = [] if selected_paths is not None else con.execute('''SELECT sha256,COALESCE(source_id,''),MIN(id)
            FROM files WHERE sha256 IS NOT NULL GROUP BY sha256,COALESCE(source_id,'')
            HAVING COUNT(*)>1 OR MAX(duplicate_of IS NOT NULL)''').fetchall()
        for digest, source, canonical_id in groups:
            con.execute('''UPDATE files SET duplicate_of=CASE WHEN id=? THEN NULL ELSE ? END
                WHERE sha256=? AND COALESCE(source_id,'')=? AND
                ((id=? AND duplicate_of IS NOT NULL) OR
                 (id<>? AND (duplicate_of IS NULL OR duplicate_of<>?)))''',
                (canonical_id, canonical_id, digest, source, canonical_id, canonical_id, canonical_id))
    if errors:
        con.rollback()
    else:
        guard.check()
        con.check()
        if receipt_state:
            content_index.project(con, store, receipt_state, extract_text, chunk_rows, partial=selected_paths is not None)
            store.check()
        con.commit()
    total = con.execute('SELECT count(*) FROM files').fetchone()[0]
    print(f'Catalog: total {total}, new/modified {count_new}, unchanged {unchanged}, deleted {deleted}, errors {errors}')
    return bool(errors)


def search(query, source=None, kind=None, after=None, json_output=False):
    tokens = re.findall(r'[^\W_]+', query, re.UNICODE)[:12]
    paths, con = _read_catalog()
    if con is None:
        print('Run make index first.'); return 1
    if not tokens:
        con.close(); print('Enter a search phrase.'); return 1
    sql = ' OR '.join('"' + x + '"' for x in tokens)
    columns = {row[1] for row in con.execute('PRAGMA table_info(files)')}
    if not columns:
        con.close(); print('Run make index first.'); return 1
    clauses, values = ['files_fts MATCH ?', "files.path NOT LIKE 'maps/packages/%'"], [sql]
    if 'duplicate_of' in columns: clauses.append('files.duplicate_of IS NULL')
    if source:
        if 'source_id' not in columns:
            con.close(); print('Source filters require a refreshed catalog.'); return 1
        clauses.append('files.source_id=?'); values.append(source)
    if kind: clauses.append('files.kind=?'); values.append(kind)
    if after:
        if 'indexed_at' not in columns:
            con.close(); print('Date filters require a refreshed catalog.'); return 1
        clauses.append('files.indexed_at>=?'); values.append(float(after))
    source_url = 'files.source_url' if 'source_url' in columns else 'NULL'
    license = 'files.license' if 'license' in columns else 'NULL'
    parse_status = 'files.parse_status' if 'parse_status' in columns else "'legacy_catalog'"
    rows = con.execute(f'''SELECT files.id, files.path, snippet(files_fts,2,'[',']','…',10), {source_url}, {license}, {parse_status}
        FROM files_fts JOIN files ON files.id = files_fts.rowid
        WHERE ''' + ' AND '.join(clauses) + ' ORDER BY bm25(files_fts,5,2,1) LIMIT 20', values).fetchall()
    terms = [term.casefold() for term in tokens]
    results = []
    for file_id, path, snippet, url, license_name, status in rows:
        locations = []
        for start, end, locator in con.execute(
                'SELECT start_offset,end_offset,locator FROM chunks WHERE file_id=? AND locator IS NOT NULL',
                (file_id,)):
            chunk = con.execute('SELECT substr(body,?,?) FROM files WHERE id=?',
                                (start + 1, end - start, file_id)).fetchone()[0]
            if any(re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', chunk, re.IGNORECASE)
                   for term in terms):
                locations.append(locator)
        results.append((path, snippet, url, license_name, status, locations))
    con.close()
    paths.check()
    if json_output:
        print(json.dumps([{'path': path, 'snippet': snippet, 'source_url': url, 'license': license_name,
                           'parse_status': status, 'locations': locations}
                          for path, snippet, url, license_name, status, locations in results], indent=2))
        return 0
    for path, snippet, url, license_name, status, locations in results:
        location_text = f'; locations {", ".join(locations)}' if locations else ''
        print(f'{path}\n    {snippet[:200].replace(chr(10)," ")}\n    {status}{location_text}; {url or "local"}; {license_name or "unregistered"}')
    if not results: print('No results.')
    return 0


def verify():
    paths, con = _read_catalog()
    if con is None: print('No catalog yet.'); return 1
    try:
        columns = {row[1] for row in con.execute('PRAGMA table_info(files)')}
        if 'sha256' not in columns:
            print('Catalog verification requires a refreshed catalog.'); return 1
        failures = 0
        for path, digest in con.execute('SELECT path,sha256 FROM files WHERE sha256 IS NOT NULL'):
            role, _, relative = path.partition('/')
            if role not in SOURCES or not relative:
                failures += 1; print('MISMATCH:', path)
                continue
            target = paths.resolve(role, relative)
            if not target.is_file() or sha256(target) != digest:
                failures += 1; print('MISMATCH:', path)
    finally:
        con.close()
    paths.check()
    print('Catalog verification:', 'failed' if failures else 'OK')
    return int(bool(failures))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['run', 'rebuild', 'stats', 'search', 'verify'])
    ap.add_argument('query', nargs='?', default='')
    ap.add_argument('--workspace', type=Path,
                    help='Mounted SSD workspace for run/rebuild; code remains in this installation')
    ap.add_argument('--resource-root', type=Path,
                    help='Immutable backend resources for run/rebuild source-catalog defaults')
    ap.add_argument('--expected-workspace-identity',
                    help='Parent-pinned volume identity required for packaged indexing')
    ap.add_argument('--expected-layout-version', type=int, default=None,
                    help='Layout generation selected by the parent indexing job')
    ap.add_argument('--source'); ap.add_argument('--type', dest='kind'); ap.add_argument('--after', type=float); ap.add_argument('--json', action='store_true')
    args=ap.parse_args()
    if args.cmd not in ('run', 'rebuild') and any(value is not None for value in
            (args.workspace, args.resource_root, args.expected_workspace_identity, args.expected_layout_version)):
        ap.error('Workspace/resource identity flags apply only to run/rebuild')
    if args.resource_root is not None and args.workspace is None:
        ap.error('--resource-root requires an explicit --workspace')
    if args.resource_root is not None and args.expected_workspace_identity is None:
        ap.error('--resource-root requires --expected-workspace-identity')
    if args.expected_layout_version is not None and args.expected_workspace_identity is None:
        ap.error('--expected-layout-version requires --expected-workspace-identity')
    if args.expected_workspace_identity is not None and args.workspace is None:
        ap.error('--expected-workspace-identity requires an explicit --workspace')
    try:
        if args.cmd in ('run', 'rebuild'):
            workspace = args.workspace.absolute() if args.workspace is not None else ROOT
            guard = WorkspaceGuard(workspace)
            if args.expected_workspace_identity is not None:
                version = LAYOUT_VERSION if args.expected_layout_version is None else args.expected_layout_version
                guard = ExpectedWorkspaceGuard(guard, workspace, args.expected_workspace_identity, version)
            return int(scan(guard, root=workspace,
                            rebuild=args.cmd=='rebuild', resource_root=args.resource_root))
        if args.cmd=='search': return search(args.query, args.source, args.kind, args.after, args.json)
        if args.cmd=='verify': return verify()
        paths, con = _read_catalog()
        if con is None: print('No catalog yet.'); return 0
        try:
            count = con.execute('SELECT count(*) FROM files').fetchone()[0]
            paths.check()
            print('Files indexed:', count)
        finally:
            con.close()
        return 0
    except (StorageError, OSError, sqlite3.Error, ValueError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())

"""Explicit catalog bridge; reads selected metadata/files, never scans a root.

Only identity metadata is persisted. Publishing catalog.json into a selected
content root and browser folder binding remain MOB-03 responsibilities.
"""
import copy
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import uuid

from scripts.manifest import normalize as manifest_normalize
from scripts.recovery import _open_directory, _open_file, _check_directory, _fingerprint
from scripts.storage import WorkspaceGuard
from .contracts import MAX_BYTES, fail, parse, safe_path, validate

IDENTITY_PATH = 'metadata/product/identities.json'
PREVIOUS_PATH = 'metadata/product/identities.previous.json'
_MISSING = object()


def read_bytes(root_fd, relative, limit=MAX_BYTES, missing=_MISSING):
    try:
        with _open_file(root_fd, relative) as fd:
            before = os.fstat(fd)
            if before.st_size > limit:
                fail()
            chunks, size = [], 0
            while block := os.read(fd, min(1024 * 1024, limit + 1 - size)):
                size += len(block)
                if size > limit:
                    fail()
                chunks.append(block)
            if _fingerprint(before) != _fingerprint(os.fstat(fd)):
                fail('conflict')
            return b''.join(chunks)
    except FileNotFoundError:
        if missing is not _MISSING:
            return missing
        raise


def validate_identity(state):
    return validate('identity', state)


def _atomic_json(parent_fd, name, data):
    temp = '.identity-' + uuid.uuid4().hex
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent_fd)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        # Replace the directory entry, never follow an existing destination link.
        os.replace(temp, name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
        os.fsync(parent_fd)
    finally:
        try:
            os.unlink(temp, dir_fd=parent_fd)
        except FileNotFoundError:
            pass


def _persist(root, root_fd, guard, old, state):
    data = (json.dumps(state, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    if len(data) > MAX_BYTES:
        fail()
    parent = os.dup(root_fd)
    try:
        for part in ('metadata', 'product'):
            guard.check(); _check_directory(root, root_fd)
            try:
                os.mkdir(part, 0o700, dir_fd=parent)
            except FileExistsError:
                pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            if os.fstat(child).st_dev != os.fstat(root_fd).st_dev:
                os.close(child); fail()
            os.close(parent); parent = child
        guard.check(); _check_directory(root / 'metadata/product', parent)
        # Even the first generation gets a checkpoint: losing current metadata
        # must never silently mint new identities on the next export.
        _atomic_json(parent, 'identities.previous.json', old if old is not None else data)
        guard.check(); _check_directory(root / 'metadata/product', parent)
        _atomic_json(parent, 'identities.json', data)
        guard.check(); _check_directory(root / 'metadata/product', parent)
    finally:
        os.close(parent)


def _rows(root_fd, paths):
    # Pin and bound a quiescent SQLite file instead of reopening an untrusted
    # pathname. Do not deserialize an incomplete WAL/journal snapshot.
    for suffix in ('-wal', '-journal'):
        if read_bytes(root_fd, 'index/catalog.sqlite' + suffix, missing=b''):
            fail('conflict')
    raw = read_bytes(root_fd, 'index/catalog.sqlite', limit=64 * 1024 * 1024)
    con = sqlite3.connect(':memory:')
    try:
        con.deserialize(raw)
        con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_BYTES)
        con.execute('PRAGMA query_only=ON')
        con.execute('PRAGMA trusted_schema=OFF')
        con.set_authorizer(lambda action, _a, _b, _db, _trigger: sqlite3.SQLITE_DENY
                           if action == sqlite3.SQLITE_FUNCTION else sqlite3.SQLITE_OK)
        definition = con.execute("SELECT sql FROM sqlite_master WHERE name='files' AND type='table'").fetchone()
        if not definition or not definition[0].lstrip().upper().startswith('CREATE TABLE'):
            fail()
        columns = {row[1] for row in con.execute('PRAGMA table_info(files)')}
        if not {'path', 'name', 'content_id'} <= columns:
            fail('incompatible_version')
        # No body text or SQL from the database is executed/interpreted as code.
        con.row_factory = sqlite3.Row
        result = []
        for path in paths:
            row = con.execute('SELECT path,name,content_id FROM files WHERE path=?', (path,)).fetchone()
            if row is None:
                fail('source_unavailable')
            result.append(dict(row))
        return result
    finally:
        con.close()


def export_catalog(root, content_root, selected_paths, *, write_identities=False, guard=None):
    """Return a validated catalog for explicitly approved SSD-relative paths.

    Default is read-only and IDs in an uncommitted preview are provisional.
    A test guard can point to a temporary fake SSD; production requires a mount.
    """
    root = Path(root)
    safe_path(content_root)
    if content_root.split('/')[0] not in ('knowledge', 'maps', 'media', 'datasets'):
        fail()
    if not isinstance(selected_paths, list) or not 1 <= len(selected_paths) <= 10000:
        fail()
    if len(set(selected_paths)) != len(selected_paths):
        fail()
    for path in selected_paths:
        safe_path(path)
        if not path.startswith(content_root + '/'):
            fail()
        # Explicit selection is not permission to export credentials or runtime.
        if any(part.startswith('.') or part in ('runtime', 'cache', 'node_modules', '__pycache__') for part in path.split('/')):
            fail()
        if Path(path).name.lower() in ('credentials.json', 'secrets.json', 'id_rsa', 'id_ed25519') or Path(path).suffix.lower() in ('.pem', '.key', '.p12', '.pfx', '.db', '.sqlite'):
            fail()
    guard = guard or WorkspaceGuard(root)
    guard.check()
    fd = _open_directory(root)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if write_identities else fcntl.LOCK_SH)
        _check_directory(root, fd)
        old = read_bytes(fd, IDENTITY_PATH, missing=None)
        state = validate_identity(parse(old.decode())) if old is not None else {'schema_version': 1, 'libraries': []}
        # An orphan checkpoint means identity loss, not a new library. Recover
        # explicitly from the backup rather than silently generate new IDs.
        if old is None and read_bytes(fd, PREVIOUS_PATH, missing=None) is not None:
            fail('conflict')
        state = copy.deepcopy(state)
        libraries = [lib for lib in state['libraries'] if lib['root'] == content_root]
        library = libraries[0] if libraries else {'root': content_root, 'library_id': str(uuid.uuid4()), 'revision': 0, 'items': []}
        if not libraries:
            state['libraries'].append(library)
        manifest_raw = read_bytes(fd, 'config/library-packs.json', missing=None)
        registry = manifest_normalize(parse(manifest_raw.decode())) if manifest_raw is not None else {'sources': [], 'packs': []}
        sources = {source['destination']: source for source in registry['sources']}
        downloads_raw = read_bytes(fd, 'index/library-state.json', missing=None)
        downloads_state = parse(downloads_raw.decode()) if downloads_raw is not None else {}
        if not isinstance(downloads_state, dict) or not isinstance(downloads_state.get('assets', {}), dict):
            fail()
        downloads = downloads_state.get('assets', {})
        if any(not isinstance(record, dict) for record in downloads.values()):
            fail()
        rows = _rows(fd, selected_paths)
        stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')
        items, membership, observations = [], {}, []
        for row in rows:
            path = row['path']; source = sources.get(path)
            if source is None and row['content_id'] != 'path:' + path:
                fail('conflict')  # Missing registered provenance is not personal.
            key = 'source:' + source['id'] if source else 'path:' + path
            existing = [i for i in library['items'] if i['key'] == key]
            if source and row['content_id'] != source['id']:
                fail('conflict')  # Reindex stale source bindings first.
            with _open_file(fd, path) as file_fd:
                before = os.fstat(file_fd)
                if before.st_dev != os.fstat(fd).st_dev:
                    fail()
                digest = hashlib.sha256(); size = 0
                while block := os.read(file_fd, 1024 * 1024):
                    guard.check(); digest.update(block); size += len(block)
                if size != before.st_size or _fingerprint(before) != _fingerprint(os.fstat(file_fd)):
                    fail('conflict')
                observations.append((path, _fingerprint(before)))
            digest = digest.hexdigest()
            # Never infer personal-file moves from hashes. Flag a possible move
            # for explicit reconciliation; duplicate bytes at extant paths are OK.
            if not existing and not source:
                for prior in library['items']:
                    if prior['sha256'] == digest and prior['key'].startswith('path:'):
                        try:
                            with _open_file(fd, prior['path']):
                                pass
                        except FileNotFoundError:
                            fail('conflict')
            entry = existing[0] if existing else {'key': key, 'path': path, 'id': str(uuid.uuid4()), 'revision': 1, 'sha256': digest}
            if existing and entry['sha256'] != digest:
                entry['revision'] += 1
            entry.update(path=path, sha256=digest)
            if not existing:
                library['items'].append(entry)
            suffix = Path(path).suffix.lower()
            mime = {'.txt': 'text/plain', '.md': 'text/markdown', '.html': 'text/html', '.pdf': 'application/pdf',
                    '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.mp3': 'audio/mpeg',
                    '.mp4': 'video/mp4', '.m4a': 'audio/mp4', '.epub': 'application/epub+zip',
                    '.zim': 'application/octet-stream'}.get(suffix, 'application/octet-stream')
            item = {'id': entry['id'], 'revision': str(entry['revision']), 'title': row['name'],
                    'path': path[len(content_root) + 1:], 'mime_type': mime,
                    'size_bytes': size, 'sha256': digest, 'source_kind': 'registered' if source else 'personal',
                    'integrity_verified_at': stamp, 'publisher_sha256_verified': False}
            if source:
                item.update(source_id=source['id'], source_url=source['source_url'], license=source['license'])
                for dest, value in (('edition', source.get('version') or source.get('edition')),
                                    ('published_at', source.get('published_at')), ('verified_at', source.get('verified_at')),
                                    ('notice', source.get('notice'))):
                    if value is not None:
                        item[dest] = value
                record = downloads.get(source['id'], {})
                publisher = source.get('publisher_sha256')
                if publisher:
                    item['publisher_sha256'] = publisher
                    item['publisher_sha256_verified'] = (publisher == digest and record.get('local_sha256') == digest
                                                        and record.get('publisher_sha256_verified') is True)
                membership.setdefault(source['pack'], []).append(item['id'])
            item['categories'] = (['maps'] if path.startswith('maps/') else ['kiwix', 'read'] if suffix == '.zim'
                                  else ['music'] if item['mime_type'].startswith('audio/') else ['movies'] if item['mime_type'].startswith('video/')
                                  else ['docs', 'read'] if mime.startswith('text/') or suffix in ('.pdf', '.epub') else ['docs'])
            items.append(item)
        library['revision'] += 1
        catalog = {'schema_version': 1, 'library_id': library['library_id'], 'revision': str(library['revision']),
                   'generated_at': stamp, 'items': items,
                   'packs': [{'id': key, 'title': key, 'item_ids': ids} for key, ids in sorted(membership.items())]}
        validate('catalog', catalog); validate_identity(state)
        guard.check(); _check_directory(root, fd)
        for path, fingerprint in observations:
            with _open_file(fd, path) as file_fd:
                if _fingerprint(os.fstat(file_fd)) != fingerprint:
                    fail('conflict')
        if write_identities:
            _persist(root, fd, guard, old, state)
        return {'catalog': catalog, 'identities_persisted': write_identities}
    finally:
        os.close(fd)

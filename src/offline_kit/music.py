"""Offline music discovery, durable identities, paginated browsing and guarded media delivery."""
from contextlib import closing, contextmanager
from collections import Counter
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import threading
import time
import uuid

from fastapi import HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from starlette.background import BackgroundTask
from scripts.storage import WorkspaceGuard, StorageError
from scripts.index import db_connect, StorageError as CatalogStorageError
from .product import bridge
from . import music_metadata as metadata

MUSIC_ROOT = 'knowledge/music'
EXTENSIONS = set(metadata.FORMATS)
LIMIT = 10000


def byte_range(value, size):
    """Single ranges only. Invalid, unsatisfiable and multipart ranges get 416."""
    match = re.fullmatch(r'bytes=(\d*)-(\d*)', value or '')
    if not match or max(map(len, match.groups())) > 20 or not any(match.groups()) or size == 0:
        raise ValueError('Invalid range')
    left, right = match.groups()
    if not left:
        length = int(right)
        if length <= 0:
            raise ValueError('Invalid suffix')
        return max(0, size - length), size - 1
    start, end = int(left), min(int(right), size - 1) if right else size - 1
    if start >= size or end < start:
        raise ValueError('Unsatisfiable range')
    return start, end


class MusicLibrary:
    def __init__(self, root, guard, item_file, identity):
        self.root, self.guard, self.item_file, self.identity = root, guard, item_file, identity
        self.lock = threading.Lock()
        self.schema_lock = threading.Lock()
        self.cancel = threading.Event()
        self.job = {'id': None, 'state': 'idle', 'done': 0, 'errors': []}

    def connect(self):
        self.guard()
        # The first screen opens several endpoints together. Only one connection
        # should initialize either the shared catalog or the Music schema at a time.
        with self.schema_lock:
            try:
                con = db_connect(self.root)
                try:
                    con.row_factory = sqlite3.Row
                    existing = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='music_schema'").fetchone()
                    version = con.execute('SELECT MAX(version) FROM music_schema').fetchone()[0] if existing else 0
                    if version != 3:
                        self.migrate(con)
                except Exception:
                    con.close()
                    raise
            except (OSError, sqlite3.Error, StorageError, CatalogStorageError) as exc:
                raise HTTPException(503, 'Music catalog unavailable or unsafe. Reconnect the drive and retry.') from exc
        return con

    @staticmethod
    def migrate(con):
        with con:
            con.execute('BEGIN IMMEDIATE')
            con.execute('CREATE TABLE IF NOT EXISTS music_schema (version INTEGER PRIMARY KEY)')
            version = con.execute('SELECT COALESCE(MAX(version),0) FROM music_schema').fetchone()[0]
            if version == 3:
                return
            if version == 2:
                con.execute('ALTER TABLE music_tracks ADD COLUMN source_inode INTEGER')
                con.execute('INSERT INTO music_schema VALUES(3)')
                return
            if version not in (0, 1):
                raise HTTPException(503, 'Music catalog version is unsupported. Use a compatible application version.')
            if version == 0:
                con.execute("""CREATE TABLE music_tracks (
                    track_id TEXT PRIMARY KEY, library_id TEXT NOT NULL, relative_path TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL, artist TEXT NOT NULL, album TEXT NOT NULL, album_id TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL, mtime_ns INTEGER NOT NULL, sha256 TEXT NOT NULL,
                    duration_ms INTEGER, mime TEXT NOT NULL, playable INTEGER NOT NULL,
                    reason TEXT NOT NULL, available INTEGER NOT NULL DEFAULT 1)""")
                con.execute('CREATE VIRTUAL TABLE music_fts USING fts5(track_id UNINDEXED,title,artist,album)')
            for definition in ('artists TEXT', 'album_artist TEXT', 'track_number INTEGER', 'disc_number INTEGER',
                               'codec TEXT', 'artwork_id TEXT', 'embedded_artwork_id TEXT', 'added_at REAL',
                               'probe_revision INTEGER DEFAULT 0', 'source_inode INTEGER'):
                con.execute('ALTER TABLE music_tracks ADD COLUMN ' + definition)
            con.execute('CREATE TABLE music_artwork (id TEXT PRIMARY KEY, mime TEXT NOT NULL, content BLOB NOT NULL)')
            con.execute("""CREATE TABLE music_artist_tracks (artist_id TEXT NOT NULL, artist TEXT NOT NULL,
                           track_id TEXT NOT NULL, PRIMARY KEY(artist_id,track_id))""")
            con.execute('CREATE INDEX music_album_order ON music_tracks(album_id,disc_number,track_number)')
            con.execute('CREATE INDEX music_track_title ON music_tracks(title COLLATE NOCASE,track_id)')
            con.execute('INSERT INTO music_schema VALUES(3)')

    # Match the indexed file version before reusing its duration or native action.
    track_select = '''SELECT t.*, f.id AS catalog_id, f.duration_seconds AS indexed_duration
                      FROM music_tracks t LEFT JOIN files f
                      ON f.path=t.relative_path AND f.kind='knowledge'
                      AND f.size=t.size_bytes AND f.modified_ns=t.mtime_ns'''

    def tracks(self, q='', offset=0, limit=24, album_id='', artist_id='', sort='title',
               album_ids=None, artist_ids=None, playlist_track_ids=None, track_ids=None):
        ordering = {
            'title': 't.title COLLATE NOCASE', 'artist': 't.artist COLLATE NOCASE,t.title COLLATE NOCASE',
            'album': 't.album COLLATE NOCASE,t.album_id,t.disc_number,t.track_number,t.title COLLATE NOCASE',
            'added': 't.added_at DESC,t.title COLLATE NOCASE',
            'sequence': 'COALESCE(t.disc_number,1),t.track_number IS NULL,t.track_number,t.title COLLATE NOCASE',
        }
        if sort not in ordering:
            raise HTTPException(400, 'Unknown music sort')
        sql = self.track_select
        clauses, params = [], []
        if q.strip():
            tokens = re.findall(r'[^\W_]+', q, re.UNICODE)[:12]
            if tokens:
                sql += ' JOIN music_fts ON music_fts.track_id=t.track_id'
                clauses.append('music_fts MATCH ?')
                params.append(' AND '.join('"' + token + '"' for token in tokens))
            else:
                clauses.append('0')
        selected_albums = list(dict.fromkeys([*([album_id] if album_id else []), *(album_ids or [])]))
        selected_artists = list(dict.fromkeys([*([artist_id] if artist_id else []), *(artist_ids or [])]))
        if selected_albums:
            clauses.append('t.album_id IN (' + ','.join('?' for _ in selected_albums) + ')')
            params.extend(selected_albums)
        if selected_artists:
            clauses.append('t.track_id IN (SELECT track_id FROM music_artist_tracks WHERE artist_id IN (' +
                            ','.join('?' for _ in selected_artists) + '))')
            params.extend(selected_artists)
        selected_tracks = list(dict.fromkeys(track_ids or []))
        if selected_tracks:
            clauses.append('t.track_id IN (' + ','.join('?' for _ in selected_tracks) + ')')
            params.extend(selected_tracks)
        if clauses:
            sql += ' WHERE ' + ' AND '.join(clauses)
        sql += ' ORDER BY ' + ordering[sort] + ',t.track_id LIMIT ? OFFSET ?'
        with closing(self.connect()) as con:
            if playlist_track_ids is not None:
                con.execute('CREATE TEMP TABLE music_selected_playlist_tracks (track_id TEXT PRIMARY KEY)')
                con.executemany('INSERT OR IGNORE INTO music_selected_playlist_tracks VALUES(?)',
                                ((track_id,) for track_id in playlist_track_ids))
                if playlist_track_ids:
                    # Add playlist membership to the same AND-combined filter set.
                    where = ' WHERE ' if ' WHERE ' not in sql else ' AND '
                    sql = sql.replace(' ORDER BY ', where +
                                      't.track_id IN (SELECT track_id FROM music_selected_playlist_tracks) ORDER BY ', 1)
                else:
                    where = ' WHERE ' if ' WHERE ' not in sql else ' AND '
                    sql = sql.replace(' ORDER BY ', where + '0 ORDER BY ', 1)
            rows = [self.public(row) for row in con.execute(sql, [*params, limit + 1, offset])]
        return self.page(rows, offset, limit)

    @staticmethod
    def page(rows, offset, limit):
        return {'items': rows[:limit], 'next_offset': offset + limit if len(rows) > limit else None}

    def collections(self, kind, q, offset, limit, artist_id='', album_ids=None,
                    artist_ids=None, playlist_track_ids=None):
        params = [q.strip().casefold()]
        if kind == 'albums':
            sql = """SELECT album_id,album,COALESCE(album_artist,artist) AS album_artist,
                     MIN(artwork_id) AS artwork_id,COUNT(*) AS track_count FROM music_tracks
                     WHERE instr(casefold(album||' '||COALESCE(album_artist,artist)),?)>0"""
            if artist_id:
                sql += """ AND album_id IN (SELECT t.album_id FROM music_tracks t
                          JOIN music_artist_tracks c USING(track_id) WHERE c.artist_id=?)"""
                params.append(artist_id)
            selected_albums = list(dict.fromkeys(album_ids or []))
            if selected_albums:
                sql += ' AND album_id IN (' + ','.join('?' for _ in selected_albums) + ')'
                params.extend(selected_albums)
            selected_artists = list(dict.fromkeys(artist_ids or []))
            if selected_artists:
                sql += (
                    """ AND album_id IN (SELECT t.album_id FROM music_tracks t
                          JOIN music_artist_tracks c USING(track_id) WHERE c.artist_id IN ("""
                    + ','.join('?' for _ in selected_artists) + '))'
                )
                params.extend(selected_artists)
            if playlist_track_ids is not None:
                if playlist_track_ids:
                    sql += """ AND album_id IN (SELECT DISTINCT album_id FROM music_tracks
                              WHERE track_id IN (SELECT track_id FROM music_selected_playlist_tracks))"""
                else:
                    sql += ' AND 0'
            sql += ' GROUP BY album_id ORDER BY album COLLATE NOCASE,album_id'
        else:
            sql = """SELECT c.artist_id,MIN(c.artist) AS artist,MIN(t.artwork_id) AS artwork_id,
                     COUNT(*) AS track_count FROM music_artist_tracks c JOIN music_tracks t USING(track_id)
                     WHERE instr(casefold(c.artist),?)>0"""
            selected_artists = list(dict.fromkeys(artist_ids or []))
            if selected_artists:
                sql += ' AND c.artist_id IN (' + ','.join('?' for _ in selected_artists) + ')'
                params.extend(selected_artists)
            sql += ' GROUP BY c.artist_id ORDER BY artist COLLATE NOCASE,c.artist_id'
        with closing(self.connect()) as con:
            con.create_function('casefold', 1, str.casefold, deterministic=True)
            if kind == 'albums' and playlist_track_ids is not None:
                con.execute('CREATE TEMP TABLE music_selected_playlist_tracks (track_id TEXT PRIMARY KEY)')
                con.executemany('INSERT OR IGNORE INTO music_selected_playlist_tracks VALUES(?)',
                                ((track_id,) for track_id in playlist_track_ids))
            rows = [dict(row) for row in con.execute(sql + ' LIMIT ? OFFSET ?', (*params, limit+1, offset))]
        return self.page(rows, offset, limit)

    @staticmethod
    def public(row):
        result = {key: (bool(row[key]) if key in {'playable', 'available'} else row[key])
                for key in ('track_id', 'library_id', 'title', 'artist', 'album', 'album_id',
                            'duration_ms', 'mime', 'playable', 'available', 'reason')}

        result.update(relative_path=row['relative_path'], artists=json.loads(row['artists']) if row['artists'] else [row['artist']],
                      album_artist=row['album_artist'] or row['artist'], codec=row['codec'] or '',
                      artwork_id=row['artwork_id'], track_number=row['track_number'], disc_number=row['disc_number'],
                      added_at=row['added_at'] or 0, catalog_id=row['catalog_id'])
        if result['duration_ms'] is None and row['indexed_duration'] is not None:
            result['duration_ms'] = round(row['indexed_duration'] * 1000)
        return result

    def lookup(self, track_id):
        with closing(self.connect()) as con:
            row = con.execute(self.track_select + ' WHERE t.track_id=?', (track_id,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Music track not found. Scan the library first.')
        return row

    @contextmanager
    def open_track(self, track_id):
        row = self.lookup(track_id)
        path = row['relative_path']
        if not row['available'] or not path.startswith(MUSIC_ROOT + '/'):
            raise HTTPException(404, 'Track unavailable. Reconnect the drive and scan the library.')
        with self.item_file(self.root, self.identity, path, 'knowledge') as (fd, source, info):
            changed = (info.st_size, info.st_mtime_ns) != (row['size_bytes'], row['mtime_ns'])
            if changed or (row['source_inode'] is not None and info.st_ino != row['source_inode']):
                raise HTTPException(409, 'Track changed. Scan the library before opening it.')
            yield row, fd, source, info

    def identities(self, records):
        # Share the bridge's lock, schema, checkpoint and atomic persistence.
        guard = WorkspaceGuard(self.root, require_mount=False)
        root_fd = bridge._open_directory(self.root)
        try:
            fcntl.flock(root_fd, fcntl.LOCK_EX)
            self.guard()
            old = bridge.read_bytes(root_fd, bridge.IDENTITY_PATH, missing=None)
            if old is None and bridge.read_bytes(root_fd, bridge.PREVIOUS_PATH, missing=None) is not None:
                raise ValueError('Identity checkpoint requires recovery')
            state = bridge.validate_identity(bridge.parse(old.decode())) if old else {'schema_version': 1, 'libraries': []}
            library = next((lib for lib in state['libraries'] if lib['root'] == MUSIC_ROOT), None)
            changed = library is None
            if library is None:
                library = {'root': MUSIC_ROOT, 'library_id': str(uuid.uuid4()), 'revision': 1, 'items': []}
                state['libraries'].append(library)
            by_path = {entry['path']: entry for entry in library['items']}
            manifest = bridge.read_bytes(root_fd, 'config/library-packs.json', missing=None)
            sources = {source['destination']: source for source in bridge.manifest_normalize(bridge.parse(manifest.decode()))['sources']} if manifest else {}
            observed = {record['relative_path'] for record in records}
            old_counts = Counter(entry['sha256'] for entry in by_path.values())
            new_counts = Counter(record['sha256'] for record in records)
            missing = {entry['sha256']: entry for entry in by_path.values()
                       if entry['path'] not in observed and entry['key'].startswith('path:')}
            with closing(self.connect()) as con:
                prior = {row['track_id']: row for row in con.execute(
                    'SELECT track_id,source_inode,added_at FROM music_tracks WHERE available=1')}
            ambiguous = 0
            for record in records:
                path, digest = record['relative_path'], record['sha256']
                entry = by_path.get(path)
                key = 'source:' + sources[path]['id'] if path in sources else 'path:' + path
                if entry is not None and entry['key'] != key:
                    raise ValueError('Source identity requires reconciliation')
                if entry is None and path not in sources and digest in missing:
                    candidate = missing[digest]
                    former = prior.get(candidate['id'])
                    if (old_counts[digest] == 1 and new_counts[digest] == 1 and former is not None
                            and former['source_inode'] == record['source_inode']):
                        entry = candidate
                        record['added_at'] = former['added_at'] or record['added_at']
                        entry.update(path=path, key=key, revision=entry['revision']+1)
                        changed = True
                    else:
                        ambiguous += 1
                if entry is None:
                    changed = True
                    entry = {'key': key, 'path': path, 'id': str(uuid.uuid4()),
                             'revision': 1, 'sha256': digest}
                    library['items'].append(entry)
                    by_path[path] = entry
                elif entry['sha256'] != digest:
                    changed = True
                    entry.update(sha256=digest, revision=entry['revision'] + 1)
                record.update(track_id=entry['id'], library_id=library['library_id'])
            if ambiguous:
                self.job = {**self.job, 'warnings': [f'{ambiguous} possible moves could not be identified uniquely. Separate identities were preserved.']}
            if not changed:
                return
            library['revision'] += 1
            bridge.validate_identity(state)
            self.guard()
            bridge._persist(self.root, root_fd, guard, old, state)
        finally:
            os.close(root_fd)

    @staticmethod
    def store_artwork(con, data):
        mime = metadata.cover_type(data)
        if mime is None:
            return None
        identifier = hashlib.sha256(data).hexdigest()
        # Artwork is immutable and content-addressed. Rows left by interrupted
        # scans are reclaimed on the next successful track transaction.
        with con:
            con.execute('INSERT OR IGNORE INTO music_artwork VALUES(?,?,?)', (identifier, mime, data))
        return identifier

    def folder_artwork(self, con, directory_fd, names):
        for expected in metadata.COVERS:
            name = next((value for value in names if value.casefold() == expected), None)
            if not name:
                continue
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
            except OSError:
                continue
            with os.fdopen(fd, 'rb') as stream:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_dev != self.identity[0] or info.st_size > metadata.ART_LIMIT:
                    continue
                identifier = self.store_artwork(con, stream.read(metadata.ART_LIMIT + 1))
                if identifier:
                    return identifier
        return None

    def scan(self):
        from scripts.storage import PinnedDirectory
        try:
            self.guard()
            with PinnedDirectory(self.root, MUSIC_ROOT) as directory, closing(self.connect()) as con:
                fcntl.flock(directory.fds[-1], fcntl.LOCK_EX | fcntl.LOCK_NB)
                records = self.discover(con, directory)
                directory.check()
                self.check_scan()
                self.identities(records)
                with con:
                    con.execute('UPDATE music_tracks SET available=0')
                    for record in records:
                        columns = list(record)
                        con.execute('INSERT OR REPLACE INTO music_tracks (' + ','.join(columns) + ') VALUES (' +
                                    ','.join('?' for _ in columns) + ')', tuple(record.values()))
                    con.execute('DELETE FROM music_artist_tracks')
                    for track_id, artists in con.execute('SELECT track_id,artists FROM music_tracks WHERE artists IS NOT NULL'):
                        con.executemany('INSERT OR IGNORE INTO music_artist_tracks VALUES(?,?,?)',
                                        ((metadata.name_id(artist), artist, track_id) for artist in json.loads(artists)))
                    con.execute('DELETE FROM music_fts')
                    con.execute("""INSERT INTO music_fts SELECT track_id,title,artist||' '||COALESCE(album_artist,''),album
                                   FROM music_tracks""")
                    con.execute("""DELETE FROM music_artwork WHERE id NOT IN
                                   (SELECT artwork_id FROM music_tracks WHERE artwork_id IS NOT NULL)""")
                    directory.check()
                    self.check_scan()
            self.job = {**self.job, 'state': 'completed'}
        except InterruptedError:
            self.job = {**self.job, 'state': 'cancelled'}
        except BlockingIOError:
            self.job = {**self.job, 'state': 'failed', 'errors': ['Another music scanner is active. Retry after it finishes.']}
        except Exception:
            self.job = {**self.job, 'state': 'failed', 'errors': ['Scan could not finish safely. Reconnect the drive or check the music folder, then retry. Existing records were preserved.']}
        finally:
            self.lock.release()

    def check_scan(self):
        self.guard()
        if self.cancel.is_set():
            raise InterruptedError()

    def discover(self, con, directory):
        probe = metadata.local_tool('ffprobe')
        extractor = metadata.local_tool('ffmpeg')
        revision = metadata.PROBE_REVISION * 4 + 2 * bool(probe) + bool(extractor)
        records = []
        previous = {row['relative_path']: dict(row) for row in con.execute('SELECT * FROM music_tracks')}
        def walk_error(error):
            raise error
        for folder, dirs, files, directory_fd in os.fwalk('.', dir_fd=directory.fds[-1], follow_symlinks=False, onerror=walk_error):
            self.check_scan()
            directory.check()
            dirs[:] = [name for name in dirs if not name.startswith('.') and
                       stat.S_ISDIR(os.stat(name, dir_fd=directory_fd, follow_symlinks=False).st_mode)]
            cover = self.folder_artwork(con, directory_fd, files)
            for name in files:
                self.check_scan()
                if name.startswith('.') or Path(name).suffix.lower() not in EXTENSIONS:
                    continue
                if not stat.S_ISREG(os.stat(name, dir_fd=directory_fd, follow_symlinks=False).st_mode):
                    continue
                if len(records) >= LIMIT:
                    raise ValueError('Library exceeds the 10,000-file scan limit')
                relative = (Path(MUSIC_ROOT) / folder / name).as_posix()
                with self.item_file(self.root, self.identity, relative, 'knowledge') as (fd, _, info):
                    prior = previous.get(relative)
                    if (prior and prior['probe_revision'] == revision and prior['source_inode'] == info.st_ino and
                            (prior['size_bytes'], prior['mtime_ns']) == (info.st_size, info.st_mtime_ns)):
                        record = {**prior, 'available': 1}
                    else:
                        record, art = self.inspect(fd, relative, info, probe, extractor)
                        record['probe_revision'] = revision
                        record['added_at'] = (prior or {}).get('added_at') or time.time()
                        record['embedded_artwork_id'] = self.store_artwork(con, art)
                    record['artwork_id'] = record['embedded_artwork_id'] or cover
                    records.append(record)
                self.job = {**self.job, 'done': len(records)}
        return records

    def inspect(self, fd, relative, info, probe, extractor):
        digest = hashlib.sha256()
        while block := os.read(fd, 1024 * 1024):
            self.check_scan()
            digest.update(block)
        record, art = metadata.inspect_audio(fd, relative, info, probe, extractor)
        after = os.fstat(fd)
        if (after.st_size, after.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
            raise ValueError('File changed during scan')
        record.update(relative_path=relative, size_bytes=info.st_size, mtime_ns=info.st_mtime_ns, source_inode=info.st_ino,
                      sha256=digest.hexdigest(), available=1)
        return record, art


def register_music(app, root, identity, item_file, guard, require_write):
    library = MusicLibrary(root, guard, item_file, identity)
    app.state.music = library

    @app.get('/api/music/tracks')
    def tracks(request: Request, q: str = Query('', max_length=200), offset: int = Query(0, ge=0, le=10000),
               limit: int = Query(24, ge=1, le=48), album_id: str = Query('', max_length=64),
               artist_id: str = Query('', max_length=64), sort: str = Query('title', max_length=16),
               album_ids: list[str] = Query(default=[], max_length=25),
               artist_ids: list[str] = Query(default=[], max_length=25),
               playlist_ids: list[str] = Query(default=[], max_length=25),
               track_ids: list[str] = Query(default=[], max_length=25)):
        playlist_track_ids = None
        if playlist_ids:
            try:
                playlist_ids = list(dict.fromkeys(str(uuid.UUID(value)) for value in playlist_ids))
            except ValueError as exc:
                raise HTTPException(422, 'Playlist IDs are invalid') from exc
            store = getattr(request.app.state, 'music_personal', None)
            if store is None:
                raise HTTPException(503, 'Music playlists are unavailable')
            playlist_track_ids = store.playlist_track_ids(playlist_ids)
        return library.tracks(q, offset, limit, album_id, artist_id, sort,
                              album_ids, artist_ids, playlist_track_ids, track_ids)

    @app.get('/api/music/tracks/by-id')
    def batch(ids: str = Query(..., min_length=1, max_length=48*37)):
        values = ids.split(',')
        if len(values) > 48 or not all(re.fullmatch(r'[A-Za-z0-9-]{1,36}', v) for v in values):
            raise HTTPException(400, 'Expected up to 48 music track IDs')
        sql = library.track_select + ' WHERE t.track_id IN (' + ','.join('?' for _ in values) + ')'
        with closing(library.connect()) as con:
            return {'items': [library.public(row) for row in con.execute(sql, values)]}

    @app.get('/api/music/albums')
    def albums(request: Request, q: str = Query('', max_length=200), offset: int = Query(0, ge=0, le=10000),
               limit: int = Query(24, ge=1, le=48), artist_id: str = Query('', max_length=64),
               album_ids: list[str] = Query(default=[], max_length=25),
               artist_ids: list[str] = Query(default=[], max_length=25),
               playlist_ids: list[str] = Query(default=[], max_length=25)):
        playlist_track_ids = None
        if playlist_ids:
            try:
                playlist_ids = list(dict.fromkeys(str(uuid.UUID(value)) for value in playlist_ids))
            except ValueError as exc:
                raise HTTPException(422, 'Playlist IDs are invalid') from exc
            store = getattr(request.app.state, 'music_personal', None)
            if store is None:
                raise HTTPException(503, 'Music playlists are unavailable')
            playlist_track_ids = store.playlist_track_ids(playlist_ids)
        return library.collections('albums', q, offset, limit, artist_id,
                                   album_ids, artist_ids, playlist_track_ids)

    @app.get('/api/music/artists')
    def artists(q: str = Query('', max_length=200), offset: int = Query(0, ge=0, le=10000),
                limit: int = Query(24, ge=1, le=48), artist_ids: list[str] = Query(default=[], max_length=25)):
        return library.collections('artists', q, offset, limit, artist_ids=artist_ids)

    @app.get('/api/music/artwork/{artwork_id}')
    def artwork(artwork_id: str):
        if not re.fullmatch(r'[0-9a-f]{64}', artwork_id):
            raise HTTPException(404, 'Artwork unavailable')
        with closing(library.connect()) as con:
            row = con.execute('SELECT mime,content FROM music_artwork WHERE id=? AND length(content)<=?',
                              (artwork_id, metadata.ART_LIMIT)).fetchone()
        if not row or metadata.cover_type(row['content']) != row['mime']:
            raise HTTPException(404, 'Artwork unavailable')
        return Response(content=row['content'], media_type=row['mime'],
                        headers={'X-Content-Type-Options':'nosniff','Cache-Control':'no-store'})

    @app.get('/api/music/tracks/{track_id}')
    def track(track_id: str):
        return library.public(library.lookup(track_id))

    @app.get('/api/music/scan')
    def scan_status():
        guard()
        return library.job

    @app.post('/api/music/scan', status_code=202)
    def start_scan(request: Request):
        require_write(request)
        if not library.lock.acquire(blocking=False):
            raise HTTPException(409, 'A music scan is already running')
        library.cancel.clear()
        library.job = {'id': str(uuid.uuid4()), 'state': 'running', 'done': 0, 'errors': []}
        threading.Thread(target=library.scan, daemon=True).start()
        return library.job

    @app.post('/api/music/scan/cancel')
    def cancel_scan(request: Request):
        require_write(request)
        library.cancel.set()
        return library.job

    @app.api_route('/api/music/tracks/{track_id}/audio', methods=['GET', 'HEAD'])
    def audio(track_id: str, request: Request):
        with library.open_track(track_id) as (row, source_fd, _, info):
            if not row['playable']:
                raise HTTPException(415, row['reason'])
            size = info.st_size
            start, end, status = 0, size - 1, 200
            headers = {'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store'}
            if request.headers.get('range'):
                try:
                    start, end = byte_range(request.headers['range'], size)
                except ValueError:
                    return Response(status_code=416, headers={**headers, 'Content-Range': f'bytes */{size}'})
                status = 206
                headers['Content-Range'] = f'bytes {start}-{end}/{size}'
            headers['Content-Length'] = str(end - start + 1)
            if request.method == 'HEAD':
                return Response(status_code=status, media_type=row['mime'], headers=headers)
            stream = os.fdopen(os.dup(source_fd), 'rb')
        def chunks():
            try:
                stream.seek(start)
                remaining = end - start + 1
                while remaining:
                    guard()
                    block = stream.read(min(64 * 1024, remaining))
                    if not block:
                        raise OSError('Audio file ended during playback')
                    remaining -= len(block)
                    yield block
            finally:
                stream.close()
        return StreamingResponse(chunks(), status_code=status, media_type=row['mime'], headers=headers,
                                 background=BackgroundTask(stream.close))

"""Playlists, explicit favorites and private playback activity in the SSD UI store."""
from contextlib import closing, contextmanager
from datetime import timedelta
import json
import sqlite3
from typing import Annotated, Literal
from uuid import UUID

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .ui_memory import MemoryErrorSafe, _stamp


MAX_ENTRIES = 1000
Identifier = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', min_length=36, max_length=36)]
Revision = Annotated[int, Field(strict=True, ge=0, le=2**53-1)]
Seconds = Annotated[float, Field(ge=0, le=31_536_000, allow_inf_nan=False)]


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Entry(Input):
    id: Identifier
    track_id: Identifier


class Playlist(Input):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    revision: Revision
    items: list[Entry] = Field(max_length=MAX_ENTRIES)

    @model_validator(mode='after')
    def check_entries(self):
        if len({entry.id for entry in self.items}) != len(self.items):
            raise ValueError('Every playlist entry must have its own ID')
        if any(ord(ch) < 32 for ch in self.name):
            raise ValueError('Playlist names cannot contain control characters')
        return self


class Playback(Input):
    queue: list[Entry] = Field(max_length=MAX_ENTRIES)
    active_id: Identifier | None
    position: Seconds
    volume: float = Field(ge=0, le=1, allow_inf_nan=False)
    muted: bool
    shuffle: bool
    repeat: Literal['off', 'one', 'all']
    order: list[Identifier] = Field(max_length=MAX_ENTRIES)
    previous: list[Identifier] = Field(max_length=MAX_ENTRIES)

    @model_validator(mode='after')
    def check_references(self):
        ids = {entry.id for entry in self.queue}
        if len(ids) != len(self.queue):
            raise ValueError('Every queue entry must have its own ID')
        if self.active_id is not None and self.active_id not in ids:
            raise ValueError('Active entry must be in the queue')
        if self.shuffle:
            if len(self.order) != len(ids) or set(self.order) != ids:
                raise ValueError('Shuffle order must contain every queue entry exactly once')
        elif self.order:
            raise ValueError('Turn on shuffle before providing a shuffle order')
        if not set(self.previous).issubset(ids):
            raise ValueError('Previous entries must belong to the queue')
        return self


class Checkpoint(Input):
    revision: Revision
    state: Playback | None


class Favorite(Input):
    favorite: bool


class Listen(Input):
    session_id: Identifier
    track_id: Identifier
    listened_seconds: Seconds
    history_revision: Revision


def _installed(con):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='music_private'").fetchone() is not None


def expire_music_history(con, limit):
    """Participate in UIMemory's retention transaction, including pre-Music DBs."""
    if _installed(con):
        removed = con.execute('DELETE FROM music_history WHERE played_at <= ?', (limit,)).rowcount
        if removed:
            # An offline client must not replay a pruned listening session.
            con.execute('UPDATE music_private SET history_revision=history_revision+1 WHERE id=1')


def clear_music_memory(con):
    """Participate in Delete memory; invalidate writes that raced with deletion."""
    if _installed(con):
        con.execute('DELETE FROM music_history')
        con.execute('UPDATE music_private SET state=NULL,revision=revision+1,history_revision=history_revision+1 WHERE id=1')


class MusicPersonal:
    def __init__(self, memory, library):
        self.memory = memory
        self.library = library

    @contextmanager
    def transaction(self):
        # The volume guard, SQLite file, locks and settings are owned by UIMemory.
        with self.memory._lock:
            try:
                with closing(self.memory._connect()) as con, con:
                    con.execute('BEGIN IMMEDIATE')
                    if not _installed(con):
                        con.execute('''CREATE TABLE music_private (
                            id INTEGER PRIMARY KEY CHECK(id=1), schema_version INTEGER NOT NULL,
                            revision INTEGER NOT NULL, state TEXT, history_revision INTEGER NOT NULL)''')
                        con.execute('INSERT INTO music_private VALUES(1,1,0,NULL,0)')
                        con.execute('''CREATE TABLE music_playlists (
                            id TEXT PRIMARY KEY, name TEXT, revision INTEGER NOT NULL,
                            items TEXT, item_count INTEGER NOT NULL)''')
                        con.execute('CREATE TABLE music_favorites (track_id TEXT PRIMARY KEY)')
                        con.execute('''CREATE TABLE music_history (
                            session_id TEXT PRIMARY KEY, track_id TEXT NOT NULL, played_at TEXT NOT NULL)''')
                        con.execute('CREATE INDEX music_history_time ON music_history(played_at)')
                    version = con.execute('SELECT schema_version FROM music_private WHERE id=1').fetchone()
                    if not version or version[0] != 1:
                        raise MemoryErrorSafe('Music state version is unsupported. Restart with a compatible application.')
                    yield con
                    self.memory._check()
            except sqlite3.Error as exc:
                raise MemoryErrorSafe('Music state is unavailable. Reconnect the drive and retry.') from exc

    def check_tracks(self, ids):
        """Only newly added references need resolving. Retained entries can be offline."""
        ids = list(set(ids))
        if not ids:
            return
        with closing(self.library.connect()) as con:
            for index in range(0, len(ids), 400):
                batch = ids[index:index + 400]
                marks = ','.join('?' for _ in batch)
                count = con.execute(f'SELECT COUNT(*) FROM music_tracks WHERE track_id IN ({marks})', batch).fetchone()[0]
                if count != len(batch):
                    raise HTTPException(404, 'Track not found. Scan the music library and retry.')

    def playlists(self):
        with self.transaction() as con:
            rows = con.execute('SELECT id,name,revision,item_count AS count FROM music_playlists WHERE name IS NOT NULL ORDER BY name COLLATE NOCASE,id')
            return {'items': [dict(row) for row in rows]}

    def playlist_track_ids(self, ids):
        """Return the union of track IDs in selected, currently available playlists."""
        with self.transaction() as con:
            result = set()
            for uid in ids:
                row = con.execute('SELECT items FROM music_playlists WHERE id=? AND name IS NOT NULL', (uid,)).fetchone()
                if row is not None:
                    result.update(entry['track_id'] for entry in json.loads(row['items']))
            return result

    @staticmethod
    def playlist_record(row):
        return {'id': row['id'], 'name': row['name'], 'revision': row['revision'], 'items': json.loads(row['items'])}

    def playlist(self, uid):
        with self.transaction() as con:
            row = con.execute('SELECT * FROM music_playlists WHERE id=? AND name IS NOT NULL', (uid,)).fetchone()
            if row is None:
                raise HTTPException(404, 'Playlist unavailable')
            return self.playlist_record(row)

    def save_playlist(self, uid, data):
        with self.transaction() as con:
            row = con.execute('SELECT * FROM music_playlists WHERE id=?', (uid,)).fetchone()
            items = [entry.model_dump() for entry in data.items]
            if row and row['name'] is None:
                raise HTTPException(409, 'This playlist was deleted. Refresh playlists.')
            current = row['revision'] if row else 0
            prior = json.loads(row['items']) if row else []
            if row and data.revision in (current-1, current) and row['name'] == data.name and items == prior:
                return self.playlist_record(row)
            if current != data.revision:
                raise HTTPException(409, 'Playlist changed. Reload it before editing.')
            if row is None and con.execute('SELECT COUNT(*) FROM music_playlists WHERE name IS NOT NULL').fetchone()[0] >= 250:
                raise HTTPException(409, 'Playlist limit reached (250)')
            old_tracks = {entry['track_id'] for entry in prior}
            self.check_tracks({entry.track_id for entry in data.items} - old_tracks)
            con.execute('''INSERT INTO music_playlists VALUES(?,?,?,?,?)
                           ON CONFLICT(id) DO UPDATE SET name=excluded.name,revision=excluded.revision,
                           items=excluded.items,item_count=excluded.item_count''',
                        (uid, data.name, current+1, json.dumps(items), len(items)))
            return {'id': uid, 'name': data.name, 'revision': current+1, 'items': items}

    def delete_playlist(self, uid, revision):
        with self.transaction() as con:
            row = con.execute('SELECT name,revision FROM music_playlists WHERE id=?', (uid,)).fetchone()
            if row is None:
                raise HTTPException(404, 'Playlist unavailable')
            if row['name'] is None and revision == row['revision']-1:
                return {'deleted': True}
            if row['name'] is None or row['revision'] != revision:
                raise HTTPException(409, 'Playlist changed. Refresh before deleting.')
            con.execute('UPDATE music_playlists SET name=NULL,items=NULL,item_count=0,revision=revision+1 WHERE id=?', (uid,))
            return {'deleted': True}

    def favorites(self):
        with self.transaction() as con:
            return {'items': [row[0] for row in con.execute('SELECT track_id FROM music_favorites ORDER BY rowid DESC')]}

    def favorite(self, track_id, value):
        with self.transaction() as con:
            if value:
                exists = con.execute('SELECT 1 FROM music_favorites WHERE track_id=?', (track_id,)).fetchone()
                if not exists:
                    self.check_tracks([track_id])
                    if con.execute('SELECT COUNT(*) FROM music_favorites').fetchone()[0] >= 10_000:
                        raise HTTPException(409, 'Favorite limit reached')
                    con.execute('INSERT INTO music_favorites VALUES(?)', (track_id,))
            else:
                con.execute('DELETE FROM music_favorites WHERE track_id=?', (track_id,))
            return {'favorite': value}

    def history(self, offset, limit):
        with self.transaction() as con:
            settings = con.execute('SELECT retention_days FROM settings WHERE id=1').fetchone()
            expire_music_history(con, _stamp(self.memory._now() - timedelta(days=settings[0])))
            revision = con.execute('SELECT history_revision FROM music_private').fetchone()[0]
            rows = con.execute('SELECT * FROM music_history ORDER BY played_at DESC,rowid DESC LIMIT ? OFFSET ?',
                               (limit+1, offset)).fetchall()
            return {'items': [dict(row) for row in rows[:limit]], 'next_offset': offset+limit if len(rows)>limit else None,
                    'history_revision': revision}

    def record(self, data):
        with self.transaction() as con:
            if not con.execute('SELECT auto_save FROM settings WHERE id=1').fetchone()[0]:
                return {'saved': False}
            revision = con.execute('SELECT history_revision FROM music_private').fetchone()[0]
            if data.history_revision != revision:
                raise HTTPException(409, 'Listening history was cleared. Start a new listening session.')
            existing = con.execute('SELECT track_id FROM music_history WHERE session_id=?', (data.session_id,)).fetchone()
            if existing:
                if existing[0] != data.track_id:
                    raise HTTPException(409, 'Session already belongs to another track')
                return {'saved': True}
            track = self.library.public(self.library.lookup(data.track_id))
            duration = track['duration_ms']
            threshold = min(30, duration / 2000) if duration and duration > 0 else 30
            if data.listened_seconds < threshold:
                return {'saved': False}
            con.execute('INSERT INTO music_history VALUES(?,?,?)', (data.session_id, data.track_id, _stamp(self.memory._now())))
            return {'saved': True}

    def clear_history(self):
        with self.transaction() as con:
            con.execute('DELETE FROM music_history')
            con.execute('UPDATE music_private SET history_revision=history_revision+1')
            return {'cleared': True, 'history_revision': con.execute('SELECT history_revision FROM music_private').fetchone()[0]}

    @staticmethod
    def snapshot(con):
        revision, state, history_revision = con.execute('SELECT revision,state,history_revision FROM music_private').fetchone()
        return {'revision': revision, 'state': json.loads(state) if state else None, 'history_revision': history_revision}

    def playback(self):
        with self.transaction() as con:
            return self.snapshot(con)

    def checkpoint(self, data):
        with self.transaction() as con:
            current = self.snapshot(con)
            if not con.execute('SELECT auto_save FROM settings WHERE id=1').fetchone()[0]:
                return {**current, 'saved': False}
            state = data.state.model_dump() if data.state else None
            if data.revision in (current['revision'], current['revision']-1) and current['state'] == state:
                return {**current, 'saved': True}
            if data.revision != current['revision']:
                raise HTTPException(409, 'Playback was changed or cleared in another tab. Reload before saving.')
            prior = current['state']['queue'] if current['state'] else []
            entries = state['queue'] if state else []
            self.check_tracks({entry['track_id'] for entry in entries} - {entry['track_id'] for entry in prior})
            con.execute('UPDATE music_private SET state=?,revision=revision+1 WHERE id=1',
                        (json.dumps(state) if state else None,))
            return {**self.snapshot(con), 'saved': True}


def register_music_personal(app, memory, memory_call, require_write, library):
    store = MusicPersonal(memory, library)
    app.state.music_personal = store

    @app.get('/api/music/playlists')
    def playlists():
        return memory_call(store.playlists)

    @app.get('/api/music/playlists/{playlist_id}')
    def playlist(playlist_id: UUID):
        return memory_call(store.playlist, str(playlist_id))

    @app.put('/api/music/playlists/{playlist_id}')
    def save_playlist(playlist_id: UUID, data: Playlist, request: Request):
        require_write(request)
        return memory_call(store.save_playlist, str(playlist_id), data)

    @app.delete('/api/music/playlists/{playlist_id}')
    def delete_playlist(playlist_id: UUID, request: Request, revision: int = Query(ge=1, le=2**53-1)):
        require_write(request)
        return memory_call(store.delete_playlist, str(playlist_id), revision)

    @app.get('/api/music/favorites')
    def favorites():
        return memory_call(store.favorites)

    @app.put('/api/music/favorites/{track_id}')
    def favorite(track_id: UUID, data: Favorite, request: Request):
        require_write(request)
        return memory_call(store.favorite, str(track_id), data.favorite)

    @app.get('/api/music/history')
    def history(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)):
        return memory_call(store.history, offset, limit)

    @app.post('/api/music/history')
    def add_history(data: Listen, request: Request):
        require_write(request)
        return memory_call(store.record, data)

    @app.delete('/api/music/history')
    def clear_history(request: Request):
        require_write(request)
        return memory_call(store.clear_history)

    @app.get('/api/music/playback')
    def playback():
        return memory_call(store.playback)

    @app.put('/api/music/playback')
    def checkpoint(data: Checkpoint, request: Request):
        require_write(request)
        return memory_call(store.checkpoint, data)

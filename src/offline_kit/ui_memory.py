"""SSD-local UI memory. Source files and catalog data are never owned here."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
import importlib.util
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import stat
from threading import RLock


class MemoryErrorSafe(RuntimeError):
    """The local UI state cannot be accessed safely."""


def _utc_now():
    return datetime.now(timezone.utc)


def _stamp(value):
    return value.isoformat(timespec='seconds')


class UIMemory:
    """A single-process, serialized store for UI-owned records on the mounted SSD.

    Construct with the validated checkout root. The recorded root device/inode must
    remain stable for the lifetime of the service. Session-only chat belongs to the
    caller and is deliberately never accepted into this persistent store.
    """

    def __init__(self, root: Path, *, now=None):
        self.root = Path(root).absolute()
        self._now = now or _utc_now
        self._lock = RLock()
        try:
            st = os.lstat(self.root)
        except OSError as exc:
            raise MemoryErrorSafe('SSD mount unavailable') from exc
        if not stat.S_ISDIR(st.st_mode):
            raise MemoryErrorSafe('SSD root must be a directory')
        self.identity = (st.st_dev, st.st_ino)
        self.base = self.root / 'runtime' / 'ui'
        self.db = self.base / 'state.sqlite'

    def _check(self, create=False):
        try:
            st = os.lstat(self.root)
            if (st.st_dev, st.st_ino) != self.identity or not stat.S_ISDIR(st.st_mode):
                raise MemoryErrorSafe('SSD mount changed; restart service')
            node = self.root
            for name in ('runtime', 'ui'):
                node = node / name
                if node.is_symlink():
                    raise MemoryErrorSafe('UI state path is unsafe')
                if create and not node.exists() and not node.is_symlink():
                    node.mkdir(mode=0o700)
                if not node.exists():
                    return False
                child = os.lstat(node)
                if not stat.S_ISDIR(child.st_mode) or child.st_dev != self.identity[0]:
                    raise MemoryErrorSafe('UI state path is unsafe')
            if self.db.exists() or self.db.is_symlink():
                state = os.lstat(self.db)
                if not stat.S_ISREG(state.st_mode) or state.st_dev != self.identity[0]:
                    raise MemoryErrorSafe('UI state database is unsafe')
        except OSError as exc:
            raise MemoryErrorSafe('SSD UI state unavailable') from exc
        return True

    def _connect(self):
        self._check(create=True)
        con = sqlite3.connect(self.db, timeout=5)
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA foreign_keys=ON')
        con.executescript('''
            CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK(id=1),
                auto_save INTEGER NOT NULL, retention_days INTEGER NOT NULL,
                display_name TEXT, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS reading_state (version TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS runtime_preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY,
                title TEXT NOT NULL, model TEXT NOT NULL, created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                deleted INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL, text TEXT NOT NULL, citations TEXT NOT NULL,
                model TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS conversation_artifacts (id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                relative_path TEXT NOT NULL, kind TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS recent_activity (id TEXT PRIMARY KEY,
                item_id INTEGER, action TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS user_activity (id TEXT PRIMARY KEY,
                action TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS pending_deletions (conversation_id TEXT PRIMARY KEY);
            INSERT OR IGNORE INTO settings VALUES (1,1,90,NULL,'1970-01-01T00:00:00+00:00');
        ''')
        return con

    def reading_state(self, version):
        with self._lock, closing(self._connect()) as con:
            self._cleanup(con)
            row = con.execute('SELECT value FROM reading_state WHERE version=?', (version,)).fetchone()
            return json.loads(row['value']) if row else None

    def save_reading_state(self, version, value):
        with self._lock, closing(self._connect()) as con:
            with con:
                con.execute('INSERT OR REPLACE INTO reading_state VALUES (?,?,?)',
                            (version, json.dumps(value), _stamp(self._now())))

    def settings(self):
        with self._lock, closing(self._connect()) as con:
            row = con.execute('SELECT auto_save,retention_days,display_name FROM settings WHERE id=1').fetchone()
            return {'auto_save': bool(row['auto_save']), 'retention_days': row['retention_days'],
                    'display_name': row['display_name']}

    def update_settings(self, *, auto_save=None, retention_days=None, display_name=...):
        with self._lock, closing(self._connect()) as con:
            current = self.settings()
            if auto_save is not None and not isinstance(auto_save, bool):
                raise ValueError('auto_save must be boolean')
            if retention_days is not None and (type(retention_days) is not int or not 1 <= retention_days <= 3650):
                raise ValueError('retention_days must be an integer from 1 through 3650')
            if display_name is not ... and display_name is not None and (not isinstance(display_name, str) or len(display_name) > 120):
                raise ValueError('display_name must be at most 120 characters')
            values = (current['auto_save'] if auto_save is None else auto_save,
                      current['retention_days'] if retention_days is None else retention_days,
                      current['display_name'] if display_name is ... else display_name)
            with con:
                con.execute('UPDATE settings SET auto_save=?,retention_days=?,display_name=?,updated_at=? WHERE id=1',
                            (*values, _stamp(self._now())))
                if retention_days is not None:
                    now = self._now()
                    rows = con.execute('SELECT id,updated_at FROM conversations WHERE deleted=0').fetchall()
                    for row in rows:
                        expiry = datetime.fromisoformat(row['updated_at']) + timedelta(days=retention_days)
                        con.execute('UPDATE conversations SET expires_at=? WHERE id=?', (_stamp(expiry), row['id']))
                        if expiry <= now:
                            self._mark_delete(con, row['id'])
            self._cleanup(con)
            return {'auto_save': bool(values[0]), 'retention_days': values[1], 'display_name': values[2]}

    def runtime_preferences(self):
        with self._lock, closing(self._connect()) as con:
            return {row['key']: json.loads(row['value']) for row in
                    con.execute('SELECT key,value FROM runtime_preferences')}

    def update_runtime_preferences(self, changes):
        # API validates the installed model and named app paths before persisting.
        if set(changes) - {'model', 'app_paths'}:
            raise ValueError('Unknown runtime preference')
        with self._lock, closing(self._connect()) as con:
            current = self.runtime_preferences()
            if 'app_paths' in changes:
                changes = {**changes, 'app_paths': {**current.get('app_paths', {}), **changes['app_paths']}}
            with con:
                for key, value in changes.items():
                    con.execute('INSERT OR REPLACE INTO runtime_preferences VALUES (?,?)',
                                (key, json.dumps(value)))
            return self.runtime_preferences()

    @staticmethod
    def item_key(path):
        return hashlib.sha256(path.encode('utf-8')).hexdigest()

    def record_recent(self, item_id, path):
        """Record a validated catalog selection, never source content or ownership."""
        with self._lock, closing(self._connect()) as con:
            self._cleanup(con)
            if not self.settings()['auto_save']:
                return False
            with con:
                con.execute('INSERT OR REPLACE INTO recent_activity VALUES (?,?,?,?)',
                            (self.item_key(path), item_id, 'viewed', _stamp(self._now())))
            return True

    def list_recent(self):
        with self._lock, closing(self._connect()) as con:
            self._cleanup(con)
            return [dict(row) for row in con.execute(
                'SELECT id,item_id,created_at FROM recent_activity ORDER BY created_at DESC, rowid DESC LIMIT 24')]

    def save_exchange(self, prompt: str, answer: str, citations: list, model: str,
                      conversation_id: str | None = None):
        with self._lock, closing(self._connect()) as con:
            if not self.settings()['auto_save']:
                return {'conversation_id': None, 'saved': False}
            now = self._now()
            settings = self.settings()
            cid = conversation_id or secrets.token_urlsafe(18)
            with con:
                if conversation_id:
                    row = con.execute('SELECT id FROM conversations WHERE id=? AND deleted=0 AND expires_at>?',
                                      (cid, _stamp(now))).fetchone()
                    if row is None:
                        raise ValueError('Conversation unavailable')
                else:
                    con.execute('INSERT INTO conversations VALUES (?,?,?,?,?,?,0)',
                                (cid, prompt[:80].strip() or 'Conversation', model, _stamp(now),
                                 _stamp(now), _stamp(now + timedelta(days=settings['retention_days']))))
                con.execute('UPDATE conversations SET updated_at=?,expires_at=? WHERE id=?',
                            (_stamp(now), _stamp(now + timedelta(days=settings['retention_days'])), cid))
                for role, body, refs in (('user', prompt, []), ('assistant', answer, citations)):
                    con.execute('INSERT INTO messages VALUES (?,?,?,?,?,?,?)',
                                (secrets.token_urlsafe(18), cid, role, body, json.dumps(refs), model, _stamp(now)))
            return {'conversation_id': cid, 'saved': True}

    def list_conversations(self):
        with self._lock, closing(self._connect()) as con:
            self._cleanup(con)
            rows = con.execute('SELECT id,title,model,created_at,updated_at,expires_at FROM conversations '
                               'WHERE deleted=0 ORDER BY updated_at DESC').fetchall()
            return [dict(row) for row in rows]

    def get_conversation(self, cid):
        with self._lock, closing(self._connect()) as con:
            self._cleanup(con)
            row = con.execute('SELECT id,title,model,created_at,updated_at,expires_at FROM conversations '
                              'WHERE id=? AND deleted=0', (cid,)).fetchone()
            if row is None:
                raise ValueError('Conversation unavailable')
            messages = con.execute('SELECT id,role,text,citations,model,created_at FROM messages '
                                   'WHERE conversation_id=? ORDER BY rowid', (cid,)).fetchall()
            result = dict(row)
            result['messages'] = [{**dict(msg), 'citations': json.loads(msg['citations'])} for msg in messages]
            return result

    @staticmethod
    def _mark_delete(con, cid):
        con.execute('UPDATE conversations SET deleted=1 WHERE id=?', (cid,))
        con.execute('INSERT OR IGNORE INTO pending_deletions VALUES (?)', (cid,))

    def delete_conversation(self, cid):
        with self._lock, closing(self._connect()) as con:
            with con:
                if con.execute('SELECT 1 FROM conversations WHERE id=? AND deleted=0', (cid,)).fetchone() is None:
                    raise ValueError('Conversation unavailable')
                self._mark_delete(con, cid)
            self._finish_deletions(con)

    def delete_memory(self):
        with self._lock, closing(self._connect()) as con:
            with con:
                for row in con.execute('SELECT id FROM conversations WHERE deleted=0'):
                    self._mark_delete(con, row['id'])
                from .music_personal import clear_music_memory
                clear_music_memory(con)
                con.execute('DELETE FROM recent_activity')
                con.execute('DELETE FROM user_activity')
                con.execute('DELETE FROM reading_state')
            self._finish_deletions(con)

    def reset_settings(self):
        with self._lock, closing(self._connect()) as con:
            with con:
                con.execute('DELETE FROM runtime_preferences')
                con.execute('UPDATE settings SET auto_save=1,retention_days=90,display_name=NULL,updated_at=? WHERE id=1',
                            (_stamp(self._now()),))
            return self.settings()

    def cleanup(self):
        with self._lock, closing(self._connect()) as con:
            self._cleanup(con)

    def _cleanup(self, con):
        now = self._now()
        limit = _stamp(now - timedelta(days=self.settings()['retention_days']))
        with con:
            for row in con.execute('SELECT id FROM conversations WHERE expires_at<=? AND deleted=0', (_stamp(now),)):
                self._mark_delete(con, row['id'])
            from .music_personal import expire_music_history
            expire_music_history(con, limit)
            con.execute('DELETE FROM recent_activity WHERE created_at<=?', (limit,))
            con.execute('DELETE FROM user_activity WHERE created_at<=?', (limit,))
            con.execute('DELETE FROM reading_state WHERE updated_at<=?', (limit,))
        self._finish_deletions(con)

    def _finish_deletions(self, con):
        for row in con.execute('SELECT conversation_id FROM pending_deletions').fetchall():
            cid = row['conversation_id']
            # Opaque IDs originate in this module. Reject anything outside this set
            # before touching the only deletable artifact directory.
            if not cid or any(ch not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for ch in cid):
                raise MemoryErrorSafe('Unsafe conversation ID')
            parent = self.base / 'conversations'
            if parent.exists() or parent.is_symlink():
                pst = os.lstat(parent)
                if not stat.S_ISDIR(pst.st_mode) or pst.st_dev != self.identity[0]:
                    raise MemoryErrorSafe('Conversation artifact path is unsafe')
                target = parent / cid
                if target.exists() or target.is_symlink():
                    for walk_root, dirs, files in os.walk(target, followlinks=False):
                        for name in dirs + files:
                            child = Path(walk_root) / name
                            st = os.lstat(child)
                            if stat.S_ISLNK(st.st_mode) or st.st_dev != self.identity[0]:
                                raise MemoryErrorSafe('Conversation artifact path is unsafe')
                    st = os.lstat(target)
                    if not stat.S_ISDIR(st.st_mode) or st.st_dev != self.identity[0]:
                        raise MemoryErrorSafe('Conversation artifact path is unsafe')
                    shutil.rmtree(target)
            with con:
                con.execute('DELETE FROM conversations WHERE id=? AND deleted=1', (cid,))
                con.execute('DELETE FROM pending_deletions WHERE conversation_id=?', (cid,))


def local_answer(root: Path, prompt: str, model: str | None = None, responder=None, *, path_scope=None):
    """Use the existing grounded M5 adapter with a root-scoped catalog.

    `responder` is an injectable function for temporary-root tests. The default
    adapter permits only the fixed loopback Ollama URL defined in scripts/ai.py.
    """
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 2000:
        raise ValueError('Prompt must contain 1 to 2000 characters')
    if responder is not None:
        if path_scope:
            raise MemoryErrorSafe('Repository-scoped local chat is unavailable with the configured test adapter')
        return responder(prompt, model)
    if path_scope and (not isinstance(path_scope, str) or path_scope.startswith('/') or
                       '..' in Path(path_scope).parts or not path_scope.endswith('/')):
        raise ValueError('Repository chat scope is invalid')
    root = Path(root).absolute()
    script = root / 'scripts' / 'ai.py'
    if not script.is_file():
        raise MemoryErrorSafe('Local answer adapter unavailable')
    spec = importlib.util.spec_from_file_location('offline_kit_ui_ai_adapter', script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = root
    module.DB = root / 'index' / 'catalog.sqlite'
    module.CONFIG = root / 'config' / 'ai.json'
    try:
        return module.ask(prompt, model=model, structured=True, path_scope=path_scope)
    except module.NoMatchingContent as exc:
        raise MemoryErrorSafe(
            'No matching catalog content found. Search the library for relevant text, '
            'or add and index suitable documents, then ask about that content.'
        ) from exc
    except module.IncompleteAnswer as exc:
        raise MemoryErrorSafe(
            'The local model reached its answer limit. No partial answer was saved. '
            'Try a narrower question.'
        ) from exc
    except module.AIError as exc:
        # The M5 adapter's transport exception can contain sensitive details.
        raise MemoryErrorSafe('Local answer unavailable; check the catalog and Ollama service') from exc

"""Version guards and atomic additive migrations on disposable UI databases."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import hashlib
import os
import subprocess
import sys
from uuid import uuid4
import tempfile
import unittest
from unittest.mock import patch

from src.offline_kit import ui_memory


class MemoryMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.memory = ui_memory.UIMemory(Path(self.temp.name), now=lambda: datetime(2026, 12, 16, tzinfo=timezone.utc))
        self.memory._check(create=True)

    def test_legacy_upgrade_preserves_records_and_settings_on_reopen(self):
        saved = self.memory.save_exchange('synthetic question', 'synthetic answer', [], 'fixture')['conversation_id']
        self.memory.update_settings(auto_save=False, retention_days=30, display_name='Fixture')
        with closing(sqlite3.connect(self.memory.db)) as con:
            con.execute('DROP TABLE runtime_preferences')
            con.execute('PRAGMA user_version=0')
            before = con.execute('SELECT * FROM messages ORDER BY id').fetchall()
            con.commit()
        for _ in range(2):
            reopened = ui_memory.UIMemory(self.memory.root, now=self.memory._now)
            self.assertFalse(reopened.settings()['auto_save'])
            self.assertEqual(reopened.settings()['display_name'], 'Fixture')
            self.assertEqual(len(reopened.get_conversation(saved)['messages']), 2)
        with closing(sqlite3.connect(self.memory.db)) as con:
            self.assertEqual(con.execute('PRAGMA user_version').fetchone()[0], 1)
            self.assertEqual(con.execute('SELECT * FROM messages ORDER BY id').fetchall(), before)

    def test_future_or_negative_version_rejected_without_changes(self):
        for version in (2, -1, 2147483647):
            with self.subTest(version=version):
                with closing(sqlite3.connect(self.memory.db)) as con:
                    con.execute(f'PRAGMA user_version={version}')
                    con.commit()
                before = self.memory.db.read_bytes()
                with patch.object(ui_memory.sqlite3, 'connect', side_effect=AssertionError('SQLite must not open')):
                    with self.assertRaisesRegex(ui_memory.MemoryErrorSafe, 'unsupported version'):
                        self.memory.settings()
                self.assertEqual(self.memory.db.read_bytes(), before)
                self.assertEqual([p.name for p in self.memory.base.iterdir()], ['state.sqlite'])

    def test_interrupted_schema_change_rolls_back_then_retries(self):
        original = sqlite3.connect
        class Interrupted(sqlite3.Connection):
            def execute(self, sql, *args, **kwargs):
                if 'CREATE TABLE IF NOT EXISTS runtime_preferences' in sql:
                    raise sqlite3.OperationalError('synthetic full disk')
                return super().execute(sql, *args, **kwargs)
        with patch.object(ui_memory.sqlite3, 'connect', side_effect=lambda *a, **k: original(*a, **k, factory=Interrupted)):
            with self.assertRaisesRegex(sqlite3.OperationalError, 'synthetic full disk'):
                self.memory.settings()
        with closing(original(self.memory.db)) as con:
            self.assertEqual(con.execute('PRAGMA user_version').fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(), [])
        self.assertTrue(self.memory.settings()['auto_save'])
        with closing(original(self.memory.db)) as con:
            self.assertEqual(con.execute('PRAGMA user_version').fetchone()[0], 1)

    def snapshot(self):
        return {path.name:hashlib.sha256(path.read_bytes()).hexdigest()
                for path in self.memory.base.iterdir() if path.is_file() and not path.is_symlink()}

    def test_crashed_future_wal_database_is_untouched(self):
        code = """import sqlite3, sys, os
con = sqlite3.connect(sys.argv[1])
con.execute('PRAGMA journal_mode=WAL')
con.execute('PRAGMA user_version=2')
con.execute('CREATE TABLE future_data(value TEXT)')
con.execute("INSERT INTO future_data VALUES('synthetic retained record')")
con.commit()
os._exit(0)
"""
        subprocess.run([sys.executable, '-c', code, str(self.memory.db)], check=True)
        before = self.snapshot()
        self.assertIn('state.sqlite-wal', before)
        with patch.object(ui_memory.sqlite3, 'connect', side_effect=AssertionError('SQLite must not open')):
            with self.assertRaisesRegex(ui_memory.MemoryErrorSafe, 'needs recovery'):
                self.memory.settings()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual({p.name for p in self.memory.base.iterdir()}, set(before))

    def test_hot_rollback_journal_is_preserved(self):
        code = """import sqlite3, sys, os
con = sqlite3.connect(sys.argv[1])
con.execute('CREATE TABLE fixture(value TEXT)')
con.execute("INSERT INTO fixture VALUES('before')")
con.commit()
con.execute('PRAGMA cache_size=1')
con.execute('BEGIN IMMEDIATE')
con.execute('UPDATE fixture SET value=?', ('x' * 100000,))
os._exit(0)
"""
        subprocess.run([sys.executable, '-c', code, str(self.memory.db)], check=True)
        before = self.snapshot()
        self.assertIn('state.sqlite-journal', before)
        self.assertEqual((self.memory.base / 'state.sqlite-journal').read_bytes()[:8],
                         bytes.fromhex('d9d505f920a163d7'))
        with patch.object(ui_memory.sqlite3, 'connect', side_effect=AssertionError('SQLite must not open')):
            with self.assertRaisesRegex(ui_memory.MemoryErrorSafe, 'needs recovery'):
                self.memory.settings()
        self.assertEqual(self.snapshot(), before)

    def test_unsafe_sidecars_are_not_opened_or_removed(self):
        self.memory.settings()
        outside = Path(self.temp.name) / 'outside'
        outside.write_bytes(b'preserve synthetic file')
        for suffix in ('-wal', '-shm', '-journal'):
            sidecar = self.memory.db.with_name(self.memory.db.name + suffix)
            for kind in ('symlink', 'fifo', 'directory', 'hardlink'):
                with self.subTest(suffix=suffix, kind=kind):
                    if kind == 'symlink':
                        sidecar.symlink_to(outside)
                    elif kind == 'fifo':
                        os.mkfifo(sidecar)
                    elif kind == 'directory':
                        sidecar.mkdir()
                    else:
                        os.link(outside, sidecar)
                    try:
                        with patch.object(ui_memory.sqlite3, 'connect', side_effect=AssertionError('SQLite must not open')):
                            with self.assertRaisesRegex(ui_memory.MemoryErrorSafe, 'needs recovery'):
                                self.memory.settings()
                        self.assertTrue(sidecar.exists())
                        self.assertEqual(outside.read_bytes(), b'preserve synthetic file')
                    finally:
                        sidecar.rmdir() if kind == 'directory' else sidecar.unlink()

    def test_new_empty_and_malformed_databases(self):
        self.memory.db.touch()
        self.assertTrue(self.memory.settings()['auto_save'])
        for raw in (b'short', b'X' * 100):
            self.memory.db.write_bytes(raw)
            with patch.object(ui_memory.sqlite3, 'connect', side_effect=AssertionError('SQLite must not open')):
                with self.assertRaisesRegex(ui_memory.MemoryErrorSafe, 'could not be verified'):
                    self.memory.settings()
            self.assertEqual(self.memory.db.read_bytes(), raw)

    def test_deleted_and_expired_records_stay_absent_across_migration_and_reopen(self):
        from src.offline_kit.music_personal import MusicPersonal, Playlist
        clock = datetime(2026, 12, 1, tzinfo=timezone.utc)
        self.memory._now = lambda: clock
        self.memory.update_settings(retention_days=5, display_name='Fixture')
        deleted = self.memory.save_exchange('deleted fixture', 'answer', [], 'fixture')['conversation_id']
        self.memory.delete_conversation(deleted)
        expired = self.memory.save_exchange('expired fixture', 'answer', [], 'fixture')['conversation_id']
        self.memory.record_recent(1, 'knowledge/expired.txt')
        music = MusicPersonal(self.memory, None)
        playlist_id = str(uuid4())
        playlist = music.save_playlist(playlist_id, Playlist(name='Keep fixture playlist', revision=0, items=[]))
        with music.transaction() as con:
            con.execute('INSERT INTO music_history VALUES(?,?,?)',
                        (str(uuid4()), str(uuid4()), clock.isoformat()))
        clock += timedelta(days=10)
        self.memory.cleanup()
        self.memory.update_settings(auto_save=False)
        with closing(sqlite3.connect(self.memory.db)) as con:
            con.execute('DROP TABLE runtime_preferences')
            con.execute('PRAGMA user_version=0')
            con.commit()
        for _ in range(2):
            reopened = ui_memory.UIMemory(self.memory.root, now=lambda: clock)
            self.assertEqual(reopened.list_conversations(), [])
            self.assertEqual(reopened.list_recent(), [])
            for identifier in (deleted, expired):
                with self.assertRaises(ValueError):
                    reopened.get_conversation(identifier)
            self.assertEqual(reopened.settings(), {'auto_save':False, 'retention_days':5, 'display_name':'Fixture'})
            preserved_music = MusicPersonal(reopened, None)
            self.assertEqual(preserved_music.playlist(playlist_id), playlist)
            with preserved_music.transaction() as con:
                self.assertEqual(con.execute('SELECT COUNT(*) FROM music_history').fetchone()[0], 0)
                self.assertEqual(con.execute('SELECT COUNT(*) FROM messages').fetchone()[0], 0)
                self.assertEqual(con.execute('PRAGMA user_version').fetchone()[0], 1)

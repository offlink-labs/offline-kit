"""Synthetic privacy canaries across retention, failed deletion and restart.

These assert logical deletion only, never forensic erasure or external-backup
cleanup. All source files and private markers are disposable fixtures.
"""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from src.offline_kit.ui_memory import UIMemory


class PrivacyLifecycleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.now = datetime(2026, 12, 1, tzinfo=timezone.utc)
        self.memory = UIMemory(self.root, now=lambda: self.now)
        self.source = self.root / 'knowledge' / 'SYNTHETIC_FILENAME.txt'
        self.source.parent.mkdir()
        self.source.write_text('SYNTHETIC_SOURCE_CONTENT')

    def save(self):
        return self.memory.save_exchange(
            'SYNTHETIC_PROMPT', 'SYNTHETIC_ANSWER', [str(self.source)],
            'SYNTHETIC_MODEL', context={'query': 'SYNTHETIC_CONTEXT'},
            requirement_records=[{'evidence': 'SYNTHETIC_EVIDENCE'}])['conversation_id']

    def restart(self):
        self.memory = UIMemory(self.root, now=lambda: self.now)
        self.memory.cleanup()

    def assert_deleted(self, cid):
        self.assertEqual(self.memory.list_conversations(), [])
        with self.assertRaisesRegex(ValueError, '^Conversation unavailable$'):
            self.memory.get_conversation(cid)
        with self.assertRaisesRegex(ValueError, '^Conversation unavailable$'):
            self.memory.save_exchange('retry', 'retry', [], 'local', cid)
        with sqlite3.connect(self.memory.db) as con:
            for table in ('conversations', 'messages', 'conversation_context',
                          'message_evidence_records', 'conversation_artifacts', 'pending_deletions'):
                self.assertEqual(con.execute(f'SELECT count(*) FROM {table}').fetchone()[0], 0, table)
        self.assertEqual(self.source.read_text(), 'SYNTHETIC_SOURCE_CONTENT')

    def test_autosave_off_never_persists_chat_markers_across_restart(self):
        self.memory.update_settings(auto_save=False)
        self.assertIsNone(self.save())
        self.assertFalse(self.memory.record_recent(42, 'SYNTHETIC_RECENT_PATH'))
        self.restart()
        self.assertFalse(self.memory.settings()['auto_save'])
        self.assertEqual(self.memory.list_conversations(), [])
        self.assertEqual(self.memory.list_recent(), [])
        for path in self.memory.base.rglob('*'):
            if path.is_file():
                data = path.read_bytes()
                for marker in (b'SYNTHETIC_PROMPT', b'SYNTHETIC_ANSWER', b'SYNTHETIC_MODEL',
                               b'SYNTHETIC_CONTEXT', b'SYNTHETIC_EVIDENCE', b'SYNTHETIC_RECENT_PATH'):
                    self.assertNotIn(marker, data)

    def test_exact_retention_boundary_and_increase_cannot_resurrect_history(self):
        self.memory.update_settings(retention_days=1)
        cid = self.save()
        self.now += timedelta(days=1, seconds=-1)
        self.assertEqual(self.memory.get_conversation(cid)['id'], cid)
        self.now += timedelta(seconds=1)
        self.restart()
        self.assert_deleted(cid)
        self.memory.update_settings(retention_days=3650)
        self.restart()
        self.assert_deleted(cid)

    def test_delete_removes_owned_copies_and_remains_deleted_on_schema_reopen(self):
        cid = self.save()
        copies = self.memory.base / 'conversations' / cid
        copies.mkdir(parents=True)
        (copies / 'copy.txt').write_text('SYNTHETIC_OWNED_COPY')
        with closing(self.memory._connect()) as con, con:
            con.execute('INSERT INTO conversation_artifacts VALUES (?,?,?,?,?)',
                        ('synthetic-artifact', cid, str(copies.relative_to(self.root) / 'copy.txt'),
                         'copy', self.now.isoformat()))
        self.memory.delete_conversation(cid)
        self.assertFalse(copies.exists())
        self.restart()
        self.assert_deleted(cid)

    def test_interrupted_delete_stays_inaccessible_and_retries_on_restart(self):
        cid = self.save()
        copies = self.memory.base / 'conversations' / cid
        copies.mkdir(parents=True)
        (copies / 'copy.txt').write_text('SYNTHETIC_OWNED_COPY')
        with patch('src.offline_kit.ui_memory.shutil.rmtree', side_effect=OSError('synthetic interruption')):
            with self.assertRaises(OSError):
                self.memory.delete_conversation(cid)
        with sqlite3.connect(self.memory.db) as con:
            self.assertEqual(con.execute('SELECT deleted FROM conversations WHERE id=?', (cid,)).fetchone()[0], 1)
            self.assertEqual(con.execute('SELECT count(*) FROM pending_deletions').fetchone()[0], 1)
        self.restart()
        self.assertFalse(copies.exists())
        self.assert_deleted(cid)

    def test_memory_clear_preserves_preferences_but_not_private_records_after_restart(self):
        self.memory.update_settings(display_name='Synthetic local preference')
        cid = self.save()
        self.memory.record_recent(42, str(self.source))
        self.memory.save_translation('en-es', 'synthetic source', 'synthetic translation')
        self.memory.delete_memory()
        self.restart()
        self.assert_deleted(cid)
        self.assertEqual(self.memory.list_recent(), [])
        self.assertEqual(self.memory.list_translations(), [])
        self.assertEqual(self.memory.settings()['display_name'], 'Synthetic local preference')


if __name__ == '__main__':
    unittest.main()

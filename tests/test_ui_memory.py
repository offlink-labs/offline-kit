"""Temporary-SSD checks for local UI memory boundaries."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import shutil
import tempfile
import unittest

from src.offline_kit.ui_memory import MemoryErrorSafe, UIMemory, local_answer


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.clock = datetime(2026, 11, 12, tzinfo=timezone.utc)
        self.memory = UIMemory(self.root, now=lambda: self.clock)

    def tearDown(self):
        self.temp.cleanup()

    def test_default_save_and_session_only(self):
        self.assertEqual(self.memory.settings()['retention_days'], 90)
        saved = self.memory.save_exchange('Where is it?', 'In a local file.', ['knowledge/a.txt'], 'gemma3:1b')
        self.assertTrue(saved['saved'])
        self.assertEqual(len(self.memory.get_conversation(saved['conversation_id'])['messages']), 2)
        self.memory.update_settings(auto_save=False)
        transient = self.memory.save_exchange('Private?', 'Yes.', [], 'gemma3:1b')
        self.assertEqual(transient, {'conversation_id': None, 'saved': False})
        self.assertEqual(len(self.memory.list_conversations()), 1)
        with sqlite3.connect(self.memory.db) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM messages').fetchone()[0], 2)

    def test_recent_history_respects_retention_auto_save_and_delete(self):
        self.memory.record_recent(1, 'knowledge/first.txt')
        self.clock += timedelta(days=10)
        self.memory.record_recent(2, 'knowledge/second.txt')
        self.memory.record_recent(2, 'knowledge/second.txt')
        self.assertEqual(len(self.memory.list_recent()), 2)
        self.memory.update_settings(auto_save=False)
        self.assertFalse(self.memory.record_recent(3, 'knowledge/private.txt'))
        self.assertEqual(len(self.memory.list_recent()), 2)
        self.memory.update_settings(retention_days=5)
        with sqlite3.connect(self.memory.db) as con:
            self.assertEqual(con.execute('SELECT item_id FROM recent_activity').fetchall(), [(2,)])
        self.memory.delete_memory()
        self.assertEqual(self.memory.list_recent(), [])

    def test_retention_and_delete_preserve_sources(self):
        source = self.root / 'knowledge' / 'source.txt'
        source.parent.mkdir()
        source.write_text('valuable original')
        first = self.memory.save_exchange('first', 'answer', [str(source)], 'local')['conversation_id']
        self.clock += timedelta(days=10)
        second = self.memory.save_exchange('second', 'answer', [], 'local')['conversation_id']
        self.memory.update_settings(retention_days=5)
        self.assertEqual([row['id'] for row in self.memory.list_conversations()], [second])
        self.memory.delete_conversation(second)
        self.assertEqual(self.memory.list_conversations(), [])
        self.assertEqual(source.read_text(), 'valuable original')
        with self.assertRaises(ValueError):
            self.memory.get_conversation(first)

    def test_delete_memory_and_reset_settings(self):
        self.memory.update_settings(display_name='Local', retention_days=30)
        self.memory.save_exchange('hello', 'world', [], 'local')
        self.memory.delete_memory()
        self.assertEqual(self.memory.list_conversations(), [])
        self.assertEqual(self.memory.settings()['display_name'], 'Local')
        self.memory.reset_settings()
        self.assertEqual(self.memory.settings(), {'auto_save': True, 'retention_days': 90, 'display_name': None})

    def test_unsafe_state_path_and_bad_retention(self):
        (self.root / 'runtime').symlink_to(self.root / 'outside')
        with self.assertRaises(MemoryErrorSafe):
            self.memory.settings()
        (self.root / 'runtime').unlink()
        with self.assertRaises(ValueError):
            self.memory.update_settings(retention_days=0)
        with self.assertRaises(ValueError):
            self.memory.update_settings(retention_days=True)

    def test_missing_sources_are_distinct_from_other_adapter_errors(self):
        (self.root / 'scripts').mkdir()
        (self.root / 'config').mkdir()
        repo = Path(__file__).resolve().parents[1]
        shutil.copy2(repo / 'scripts/ai.py', self.root / 'scripts/ai.py')
        shutil.copy2(repo / 'config/ai.json', self.root / 'config/ai.json')
        with self.assertRaisesRegex(MemoryErrorSafe, 'No matching catalog content found'):
            local_answer(self.root, 'unmatched question')
        (self.root / 'config/ai.json').write_text('invalid private configuration')
        with self.assertRaisesRegex(MemoryErrorSafe, '^Local answer unavailable; check the catalog and Ollama service$'):
            local_answer(self.root, 'unmatched question')

    def test_incomplete_answer_has_safe_specific_message(self):
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/ai.py').write_text(
            'class AIError(Exception): pass\n'
            'class NoMatchingContent(AIError): pass\n'
            'class IncompleteAnswer(AIError): pass\n'
            'def ask(*args, **kwargs): raise IncompleteAnswer("private partial text")\n')
        with self.assertRaisesRegex(MemoryErrorSafe, '^The local model reached its answer limit. No partial answer was saved. Try a narrower question.$'):
            local_answer(self.root, 'fixture question')
        self.assertEqual(self.memory.list_conversations(), [])

    def test_explicit_model_transport_reaches_grounded_adapter(self):
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/ai.py').write_text(
            'def ask(prompt, *, opener=None, **kwargs):\n'
            '    return opener(prompt), []\n')
        seen=[]
        def transport(prompt):
            seen.append(prompt)
            return 'owned endpoint reply'
        self.assertEqual(local_answer(self.root, 'fixture question', opener=transport),
                         ('owned endpoint reply', []))
        self.assertEqual(seen,['fixture question'])

    def test_local_answer_injectable(self):
        self.assertEqual(local_answer(self.root, 'hello', responder=lambda prompt, model: ('answer', ['local'])),
                         ('answer', ['local']))
        with self.assertRaises(ValueError):
            local_answer(self.root, '')

    def test_interrupted_deletion_marker_retries_without_following_symlink(self):
        cid = self.memory.save_exchange('question', 'answer', [], 'local')['conversation_id']
        artifact_root = self.memory.base / 'conversations'
        artifact_root.mkdir()
        outside = self.root / 'source.txt'
        outside.write_text('original')
        (artifact_root / cid).symlink_to(outside)
        with self.assertRaises(MemoryErrorSafe):
            self.memory.delete_conversation(cid)
        with sqlite3.connect(self.memory.db) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM pending_deletions').fetchone()[0], 1)
        (artifact_root / cid).unlink()
        self.memory.cleanup()
        self.assertEqual(outside.read_text(), 'original')
        self.assertEqual(self.memory.list_conversations(), [])

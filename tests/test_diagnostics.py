"""Diagnostics never accept private payloads; all storage is disposable."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.diagnostics import DiagnosticStore, MAX_EVENTS, MAX_BYTES


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.now = datetime(2026, 12, 1, tzinfo=timezone.utc)
        self.days = 90
        self.store = DiagnosticStore(self.root, retention=lambda: self.days, now=lambda: self.now)

    def test_allowlist_and_tampered_disk_cannot_export_private_text(self):
        for code in ('/private/document', 'secret@example.test', 'prompt text'):
            self.assertFalse(self.store.record(code))
        self.assertFalse(self.store.record('backend_started', duration_ms='private'))
        self.assertFalse(self.store.record('backend_started', duration_ms=True))
        self.assertTrue(self.store.record('backend_started'))
        path = self.root / 'runtime/ui/diagnostics/events.json'
        rows = json.loads(path.read_text())
        rows.append({**rows[0], 'prompt': 'private'})
        path.write_text(json.dumps(rows))
        result = self.store.snapshot()
        self.assertEqual(result['status'], 'unavailable')
        self.assertNotIn('private', json.dumps(result))
        self.assertTrue(self.store.clear())
        self.assertEqual(self.store.snapshot()['events'], [])

    def test_retention_limits_and_clear(self):
        self.assertTrue(self.store.record('backend_started'))
        self.now += timedelta(days=2)
        self.days = 1
        self.assertEqual(self.store.snapshot()['events'], [])
        self.days = 90
        self.assertEqual(self.store.snapshot()['events'], [])
        with patch('offline_kit.diagnostics.MAX_EVENTS', 3):
            for code in ('backend_started', 'index_completed', 'index_failed', 'backend_stopped'):
                self.store.record(code)
            self.assertEqual(len(self.store.snapshot()['events']), 3)
        self.assertLess((self.root / 'runtime/ui/diagnostics/events.json').stat().st_size, MAX_BYTES)
        self.assertTrue(self.store.clear())
        self.assertEqual(self.store.snapshot()['events'], [])

    def test_symlinks_hardlinks_and_replaced_workspace_fail_closed(self):
        self.store.record('backend_started')
        path = self.root / 'runtime/ui/diagnostics/events.json'
        outside = self.root / 'private.txt'
        outside.write_text('private')
        path.unlink()
        path.symlink_to(outside)
        self.assertFalse(self.store.record('backend_stopped'))
        self.assertEqual(outside.read_text(), 'private')
        path.unlink()
        os.link(outside, path)
        self.assertFalse(self.store.record('backend_stopped'))
        self.assertEqual(outside.read_text(), 'private')
        runtime = self.root / 'runtime'
        runtime.rename(self.root / 'old-runtime')
        runtime.symlink_to(self.root / 'old-runtime', target_is_directory=True)
        self.assertFalse(self.store.record('backend_stopped'))
        self.assertEqual(self.store.snapshot()['status'], 'unavailable')

    def test_read_only_full_disk_and_busy_store_are_best_effort(self):
        with patch('offline_kit.diagnostics.PinnedDirectory', side_effect=OSError('private disk error')):
            self.assertFalse(self.store.record('backend_started'))
            self.assertEqual(self.store.snapshot()['status'], 'unavailable')
            self.assertFalse(self.store.clear())

    def test_concurrency_keeps_valid_bounded_records(self):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _: self.store.record('index_completed', duration_ms=12), range(40)))
        result = self.store.snapshot()
        self.assertEqual(result['status'], 'available')
        self.assertTrue(result['events'])
        self.assertLessEqual(len(result['events']), MAX_EVENTS)

    def test_replaced_workspace_never_receives_diagnostic_writes(self):
        root = self.root / 'workspace'
        root.mkdir()
        store = DiagnosticStore(root)
        store.record('backend_started')
        root.rename(self.root / 'disconnected')
        root.mkdir()
        self.assertFalse(store.record('backend_stopped'))
        self.assertFalse(store.clear())
        self.assertEqual(store.snapshot()['status'], 'unavailable')
        self.assertEqual(list(root.iterdir()), [])

    def test_atomic_write_failure_preserves_previous_events_and_byte_cap(self):
        self.store.record('backend_started')
        with patch('offline_kit.diagnostics.PinnedDirectory.replace', side_effect=OSError('disk full')):
            self.assertFalse(self.store.record('backend_stopped'))
        self.assertEqual([row['code'] for row in self.store.snapshot()['events']], ['backend_started'])
        self.assertFalse((self.root / 'runtime/ui/diagnostics/events.next').exists())
        with patch('offline_kit.diagnostics.MAX_BYTES', 400):
            for _ in range(10):
                self.assertTrue(self.store.record('index_completed', duration_ms=5))
            path = self.root / 'runtime/ui/diagnostics/events.json'
            self.assertLessEqual(path.stat().st_size, 400)
            self.assertLess(len(self.store.snapshot()['events']), 10)


if __name__ == '__main__':
    unittest.main()

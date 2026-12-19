"""Negative controls for the disposable observer, without model or external traffic."""
import copy
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.trace_data_journeys import ROOT, Trace
from scripts.check_data_inventory import validate


class JourneyTraceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.inventory = json.loads((ROOT / 'config/data-ownership.json').read_text())
        self.trace = Trace(self.base, self.inventory['fixture_trace_rules'])
        sys.addaudithook(self.trace.audit)

    def test_transient_unclassified_write_is_not_hidden_by_snapshot(self):
        def action():
            p = self.base / 'unknown.secret'
            p.write_text('synthetic')
            p.unlink()
            return {}
        result = self.trace.run('chat', action, self.inventory)
        self.assertEqual(result['persistent_changes'], [])
        self.assertEqual(result['unclassified_paths'], ['unknown.secret'])

    def test_directory_descriptor_write_has_full_path(self):
        (self.base / 'sub').mkdir()
        fd = os.open(self.base / 'sub', os.O_RDONLY)
        try:
            with self.trace.capture():
                out = os.open('fixture', os.O_CREAT | os.O_WRONLY, 0o600, dir_fd=fd)
                os.close(out)
        finally:
            os.close(fd)
        self.assertEqual(self.trace.events[0]['path'], 'sub/fixture')

    def test_write_outside_fixture_is_blocked_before_creation(self):
        with tempfile.TemporaryDirectory() as other:
            p = Path(other) / 'must-not-exist'
            with self.assertRaisesRegex(RuntimeError, 'outside'), self.trace.capture():
                p.write_text('synthetic')
            self.assertFalse(p.exists())

    def test_external_connect_is_blocked_before_connect(self):
        with socket.socket() as sock:
            with self.assertRaisesRegex(RuntimeError, 'network'), self.trace.capture():
                sock.connect(('192.0.2.1', 443))
        self.assertFalse(self.trace.network[0]['allowed'])

    def test_swallowed_network_violation_still_fails_journey(self):
        def action():
            with socket.socket() as sock:
                try:
                    sock.connect(('192.0.2.1', 443))
                except RuntimeError:
                    pass
            return {}
        with self.assertRaisesRegex(RuntimeError, 'even if the application caught it'):
            self.trace.run('chat', action, self.inventory)

    def test_child_process_is_blocked(self):
        import subprocess
        with self.assertRaisesRegex(RuntimeError, 'Child processes'), self.trace.capture():
            subprocess.run([sys.executable, '-c', 'pass'], check=True)

    def test_missing_store_and_invalid_rule_fail_inventory(self):
        changed = copy.deepcopy(self.inventory)
        changed['fixture_trace_rules'][0]['store'] = 'unknown'
        self.assertIn('Unclassified fixture trace rule', validate(changed, ROOT))
        changed = copy.deepcopy(self.inventory)
        changed['fixture_trace_rules'][0]['pattern'] = '['
        self.assertIn('Invalid fixture trace pattern', validate(changed, ROOT))

    def test_new_side_file_does_not_inherit_directory_classification(self):
        self.assertIsNone(self.trace.classify('ssd/Kit/runtime/new-secret.json'))
        self.assertIsNone(self.trace.classify('ssd/Kit.alpha4-backup/runtime/new-secret.json'))

    def test_direct_index_scan_rejects_even_transient_diagnostics(self):
        self.assertIn('diagnostics', self.inventory['journeys']['indexing']['stores'])
        path = self.base / 'ssd/Kit/runtime/ui/diagnostics/events.next'
        path.parent.mkdir(parents=True)

        def action():
            path.write_text('[]')
            path.unlink()
            return {}

        with self.assertRaisesRegex(RuntimeError, 'Direct index scan wrote diagnostics'):
            self.trace.run('indexing', action, self.inventory)

    def test_changed_journey_membership_is_reported(self):
        self.inventory['journeys']['export']['stores'] = []
        (self.base / 'exports').mkdir()
        result = self.trace.run('export', lambda: (self.base / 'exports/offline-kit-support-report.json').write_text('{}'), self.inventory)
        self.assertEqual(result['stores_missing_from_journey'], ['exports'])


if __name__ == '__main__':
    unittest.main()

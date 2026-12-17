"""Synthetic observations exercise rejection, never claim a real host capture."""
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_network_observations as capture


class NetworkObservationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.inventory = json.loads((capture.ROOT / 'config/data-ownership.json').read_text())
        self.tree = [{'id': 'app-1', 'pid': 100, 'parent': None, 'executable': 'fixture-backend'},
                     {'id': 'child-1', 'pid': 101, 'parent': 'app-1', 'executable': 'fixture-child'}]
        self.app = [{'timestamp': 105, 'process_id': 'child-1', 'address': '127.0.0.1',
                     'port': 8000, 'action': 'connect', 'transport': 'tcp'}]
        self.control = [dict(self.app[0], timestamp=15, process_id='host-1', address='203.0.113.7')]
        self.har = {'log': {'entries': [{'startedDateTime': '1970-01-01T00:01:45Z',
                                        'request': {'url': 'http://localhost:8000/api/search?q=fixture'}}]}}
        self.manifest = {'schema': 1, 'journey': 'search', 'source_revision': 'a' * 40,
                         'archive_sha256': None, 'connectivity': 'disconnected',
                         'collector': 'synthetic unit-test fixture; no OS capture',
                         'application_window': [100, 110], 'control_window': [10, 20],
                         'root_processes': ['app-1'], 'captures': {}}
        self.save()

    def put(self, name, raw):
        path = self.root / name
        path.write_bytes(raw)
        return {'path': name, 'sha256': hashlib.sha256(raw).hexdigest()}

    def save(self):
        self.manifest['captures'] = {
            'processes': self.put('processes.json', json.dumps(self.tree).encode()),
            'application': self.put('application.jsonl', ('\n'.join(json.dumps(r) for r in self.app) + '\n').encode()),
            'host_control': self.put('control.jsonl', ('\n'.join(json.dumps(r) for r in self.control) + '\n').encode()),
            'browser': self.put('browser.har', json.dumps(self.har).encode())}

    def run_check(self):
        return capture.validate(self.manifest, self.root, self.inventory)

    def test_consistent_fixture_still_requires_capture_review(self):
        report = self.run_check()
        self.assertEqual(report['status'], 'capture-review-required')
        self.assertTrue(report['required_review'])
        self.assertEqual(report['external_attempts'], [])

    def test_synthetic_external_child_attempt_fails_even_if_control_matches(self):
        self.app[0]['address'] = self.control[0]['address']
        self.save()
        report = self.run_check()
        self.assertEqual(report['status'], 'contradiction-found')
        self.assertEqual(len(report['external_attempts']), 1)

    def test_connected_offline_use_still_rejects_external_attempt(self):
        self.manifest['connectivity'] = 'connected'
        self.app[0]['address'] = '203.0.113.8'
        self.save()
        self.assertEqual(self.run_check()['status'], 'contradiction-found')

    def test_failed_udp_attempt_cannot_be_ignored(self):
        self.app[0].update(address='203.0.113.8', action='sendto', transport='udp', port=53, outcome='blocked')
        self.save()
        self.assertEqual(self.run_check()['status'], 'contradiction-found')

    def test_browser_request_fails_and_report_omits_url_payload(self):
        self.har['log']['entries'][0]['request']['url'] = 'https://example.test/a?secret=do-not-export'
        self.save()
        report = self.run_check()
        self.assertEqual(report['status'], 'contradiction-found')
        self.assertNotIn('do-not-export', json.dumps(report))

    def test_remote_file_url_is_external(self):
        self.har['log']['entries'][0]['request']['url'] = 'file://remote-host/share/file'
        self.save()
        self.assertEqual(self.run_check()['status'], 'contradiction-found')

    def test_online_inventory_operation_never_auto_approves_destinations(self):
        self.manifest.update(connectivity='connected', operation='pack-download')
        self.app[0]['address'] = '203.0.113.8'
        self.save()
        report = self.run_check()
        self.assertEqual(report['status'], 'capture-review-required')
        self.assertEqual(len(report['external_attempts']), 1)
        self.assertIn('Range', report['inventory_payload_contract'])

    def test_explicit_operation_does_not_waive_disconnected_egress(self):
        self.manifest['operation'] = 'pack-download'
        self.app[0]['address'] = '203.0.113.8'
        self.save()
        self.assertEqual(self.run_check()['status'], 'contradiction-found')

    def test_unknown_inventory_operation_rejected(self):
        self.manifest['operation'] = 'caller-says-approved'
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.run_check()

    def test_missing_control_cannot_produce_report(self):
        del self.manifest['captures']['host_control']
        with self.assertRaisesRegex(ValueError, 'Require'):
            self.run_check()

    def test_empty_browser_capture_rejected(self):
        self.har['log']['entries'] = []
        self.save()
        with self.assertRaisesRegex(ValueError, 'no requests'):
            self.run_check()

    def test_digest_mismatch_rejected(self):
        (self.root / 'application.jsonl').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            self.run_check()

    def test_unknown_process_rejected(self):
        self.app[0]['process_id'] = 'missing'
        self.save()
        with self.assertRaisesRegex(ValueError, 'Unattributed'):
            self.run_check()

    def test_cyclic_child_ancestry_rejected(self):
        self.tree[1]['parent'] = 'child-1'
        self.save()
        with self.assertRaisesRegex(ValueError, 'ancestry'):
            self.run_check()

    def test_nominated_root_cannot_hide_broken_or_cyclic_ancestry(self):
        for parent in ('missing-parent', 'app-1', 'child-1'):
            with self.subTest(parent=parent):
                self.tree[0]['parent'] = parent
                self.save()
                with self.assertRaisesRegex(ValueError, 'ancestry'):
                    self.run_check()

    def test_nominated_root_with_complete_host_ancestry_is_in_scope(self):
        self.tree[0]['parent'] = 'host-parent'
        self.tree.append({'id': 'host-parent', 'pid': 99, 'parent': None, 'executable': 'fixture-host'})
        self.app[0]['address'] = '203.0.113.8'
        self.save()
        self.assertEqual(self.run_check()['status'], 'contradiction-found')

    def test_observation_outside_window_rejected(self):
        self.app[0]['timestamp'] = 111
        self.save()
        with self.assertRaisesRegex(ValueError, 'outside'):
            self.run_check()

    def test_control_cannot_be_application_window(self):
        self.manifest['control_window'] = [100, 110]
        with self.assertRaisesRegex(ValueError, 'separate'):
            self.run_check()

    def test_ipv6_loopback_and_mapped_loopback_are_local(self):
        self.assertTrue(capture.loopback('::1'))
        self.assertTrue(capture.loopback('::ffff:127.0.0.1'))
        self.assertFalse(capture.loopback('::ffff:203.0.113.1'))

    def test_cli_never_returns_acceptance_success_or_overwrites_report(self):
        manifest = self.root / 'manifest.json'
        manifest.write_text(json.dumps(self.manifest))
        output = self.root / 'report.json'
        command = [sys.executable, str(capture.ROOT / 'scripts/check_network_observations.py'),
                   str(manifest), '--output', str(output)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        original = output.read_bytes()
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(output.read_bytes(), original)

    def test_nonfinite_time_window_rejected(self):
        self.manifest['application_window'] = [100, float('inf')]
        with self.assertRaisesRegex(ValueError, 'window'):
            self.run_check()

    def test_symlink_escape_rejected(self):
        outside = self.root / 'outside'
        outside.symlink_to(capture.ROOT / 'config/data-ownership.json')
        with self.assertRaisesRegex(ValueError, 'unsafe'):
            capture.evidence(self.root, {'path': 'outside', 'sha256': 'a' * 64})


if __name__ == '__main__':
    unittest.main()

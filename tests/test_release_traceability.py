"""Traceability must never turn incomplete acceptance into a release approval."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import release_traceability as trace


class ReleaseTraceabilityTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(trace.CONFIG.read_text())
        self.record = json.loads((trace.ROOT / self.config['record']).read_text())
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        refs = set(self.config['reader_procedures'])
        for row in self.config['requirements']:
            refs.update(row['tests'] + row['procedures'])
        for ref in refs:
            filename, _, anchor = ref.partition('#')
            path = self.root / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('a') as handle:
                handle.write(f'<a id="{anchor}"></a>\n' if anchor else 'fixture\n')
        self.save()

    def save(self):
        path = self.root / self.config['record']
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.record))

    def test_blocked_candidate_remains_blocked_and_reader_gate_open(self):
        record = trace.load(self.config, self.root)
        page = trace.render(self.config, record)
        self.assertIn('Recorded decision: **reject**', page)
        self.assertIn('Pending attribution', page)
        self.assertIn('Open. No independent reader observations', page)
        self.assertIn(self.record['build']['sha256'], page)
        self.assertIn('licenses | deferred', page)
        self.assertIn('beta-updater (ubuntu-24.04) | missing', page)
        self.assertIn('beta-updater (macos-15) | missing', page)
        self.assertIn('Packaged browser session tests | missing', page)
        self.assertIn('No new archive inspection', page)

    def test_empty_collector_reviewer_stays_pending_in_rejected_record(self):
        for row in self.record['checks'].values():
            row['reviewer'] = ''
        self.save()
        record = trace.load(self.config, self.root)
        self.assertIn('Pending attribution', trace.render(self.config, record))
        self.assertEqual(record['decision'], 'reject')

    def test_every_roadmap_requirement_has_existing_routes(self):
        trace.load(json.loads(trace.CONFIG.read_text()))

    def test_stale_digest_or_revision_rejected(self):
        for key in ('sha256', 'build_sha', 'tag'):
            with self.subTest(key=key):
                config = copy.deepcopy(self.config)
                config['candidate'][key] = 'stale'
                with self.assertRaisesRegex(ValueError, 'Stale candidate'):
                    trace.load(config, self.root)

    def test_missing_local_reference_rejected(self):
        self.config['requirements'][0]['tests'] = ['tests/missing.py']
        with self.assertRaisesRegex(ValueError, 'Missing or unsafe'):
            trace.load(self.config, self.root)

    def test_missing_procedure_anchor_rejected(self):
        self.config['requirements'][0]['procedures'] = ['docs/testing.md#missing-task']
        with self.assertRaisesRegex(ValueError, 'Missing reference anchor'):
            trace.load(self.config, self.root)

    def test_symlink_escape_rejected(self):
        (self.root / 'outside').symlink_to(trace.CONFIG)
        with self.assertRaisesRegex(ValueError, 'unsafe'):
            trace.local_file(self.root, 'outside')

    def test_missing_duplicate_or_unknown_requirement_rejected(self):
        for rows in (self.config['requirements'][:-1], self.config['requirements'] + [self.config['requirements'][0]]):
            config = dict(self.config, requirements=rows)
            with self.assertRaisesRegex(ValueError, 'roadmap IDs'):
                trace.load(config, self.root)

    def test_unknown_acceptance_reference_rejected(self):
        self.config['requirements'][0]['checks'] = ['invented']
        with self.assertRaisesRegex(ValueError, 'Unknown acceptance'):
            trace.load(self.config, self.root)

    def test_rejection_cannot_carry_approval(self):
        self.record['approval'] = {'role': 'reviewer'}
        self.save()
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            trace.load(self.config, self.root)

    def test_pending_gates_cannot_be_accepted(self):
        self.record['decision'] = 'accept'
        self.save()
        with self.assertRaisesRegex(ValueError, 'Unsubstantiated approval'):
            trace.load(self.config, self.root)

    def test_passing_evidence_required(self):
        self.record['checks']['privacy'].update(status='pass', observed='fixture', evidence='')
        self.save()
        with self.assertRaisesRegex(ValueError, 'Missing passing evidence'):
            trace.load(self.config, self.root)

    def test_malformed_reviewer_rejected_even_while_blocked(self):
        for value in ([], {}, 123, True, '   '):
            with self.subTest(value=value):
                self.record['checks']['privacy']['reviewer'] = value
                self.save()
                with self.assertRaisesRegex(ValueError, 'Invalid reviewer'):
                    trace.load(self.config, self.root)

    def test_malformed_evidence_url_rejected(self):
        for value in ('https:///missing-host', 'http://example.test/evidence', 'https://example.test/a b', ['https://example.test/a']):
            with self.subTest(value=value):
                self.record['checks']['licenses']['evidence'] = value
                self.save()
                with self.assertRaisesRegex(ValueError, 'Invalid evidence URL'):
                    trace.load(self.config, self.root)

    def test_malformed_optional_inventory_pin_rejected(self):
        self.record['build']['package_inventory_sha256'] = 'not-a-digest'
        self.save()
        with self.assertRaisesRegex(ValueError, 'Invalid versioned inventory digest'):
            trace.load(self.config, self.root)

    def test_changed_policy_rejected(self):
        self.record['build']['policy_sha256'] = '0' * 64
        self.save()
        with self.assertRaisesRegex(ValueError, 'policy'):
            trace.load(self.config, self.root)

    def test_check_rejects_stale_generated_page(self):
        output = self.root / 'status.md'
        output.write_text('Old decision')
        with patch.object(trace, 'OUTPUT', output), patch.object(sys, 'argv', ['trace', '--check']):
            with self.assertRaises(SystemExit) as result:
                trace.main()
        self.assertEqual(result.exception.code, 1)


if __name__ == '__main__':
    unittest.main()

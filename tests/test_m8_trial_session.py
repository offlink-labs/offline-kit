"""Tests for the guided M8 target-device session recorder."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import m8_trial
import m8_trial_session


class M8TrialSessionTests(unittest.TestCase):
    def test_guided_run_adds_operator_data_to_exact_private_sampler_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime = root / 'runtime' / 'm8-trial-fixture'
            runtime.mkdir(parents=True)
            report_path = runtime / 'report.json'
            report_path.write_text(json.dumps({'status': 'captured', 'samples': []}))
            old_root = m8_trial.ROOT
            m8_trial.ROOT = root
            answers = iter([
                'yes', '5', '3', '2', '1', '12 items',
                'pass', 'pass', 'pass', 'pass',
                '0.15', '0.12', '1.2', '0.8',
                'pass', 'pass', 'pass', 'pass', '',
            ])
            try:
                output = io.StringIO()
                with mock.patch('builtins.input', side_effect=lambda _prompt: next(answers)), \
                        mock.patch.object(m8_trial, 'main', side_effect=lambda: print(f'Private report: {report_path}') or 0), \
                        contextlib.redirect_stdout(output):
                    self.assertEqual(m8_trial_session.main(['--confirm-offline']), 0)
                result = json.loads(report_path.read_text())
                record = result['operator_record']
                self.assertEqual(record['task_counts']['searches'], 5)
                self.assertEqual(record['functional_checks']['cited_chat'], 'pass')
                self.assertEqual(record['safari_request_seconds']['chat_first_observed'], 1.2)
                self.assertEqual(record['operations']['safe_eject'], 'pass')
                self.assertEqual(os.stat(report_path).st_mode & 0o777, 0o600)
                self.assertIn(str(report_path), output.getvalue())
            finally:
                m8_trial.ROOT = old_root

    def test_report_writer_refuses_path_outside_private_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old_root = m8_trial.ROOT
            m8_trial.ROOT = root
            outside = root / 'report.json'
            outside.write_text('{}')
            try:
                with self.assertRaisesRegex(RuntimeError, 'outside its private runtime'):
                    m8_trial_session.save_record(outside, {})
            finally:
                m8_trial.ROOT = old_root


if __name__ == '__main__':
    unittest.main()

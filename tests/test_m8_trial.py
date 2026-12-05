import sys
import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import m8_trial


class M8TrialTests(unittest.TestCase):
    def test_development_run_does_not_claim_or_require_disconnection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'config').mkdir()
            (root / 'config/ai.json').write_text('{}')
            (root / 'scripts').mkdir()
            (root / 'scripts/ai.py').write_text('# fixture\n')
            old_root = m8_trial.ROOT
            m8_trial.ROOT = root
            try:
                with mock.patch.object(sys, 'argv', ['m8_trial.py', '--development',
                                                      '--active-seconds', '1',
                                                      '--recovery-seconds', '1']), \
                     mock.patch.object(m8_trial, 'WorkspaceGuard'), \
                     mock.patch.object(m8_trial, 'command', return_value='Apple M5'), \
                     mock.patch.object(m8_trial, 'system_sample', return_value={
                         'swap_used_bytes': 0, 'pressure_level': 1}), \
                     mock.patch.object(m8_trial.platform, 'system', return_value='Darwin'), \
                     mock.patch.object(m8_trial.platform, 'mac_ver', return_value=('26.4.1', '', '')):
                    self.assertEqual(m8_trial.main(), 0)
                report_path = next((root / 'runtime').glob('m8-trial-*/report.json'))
                report = json.loads(report_path.read_text())
                self.assertFalse(report['target_m1'])
                self.assertEqual(report['network'], 'development run; physical disconnection not asserted')
                self.assertEqual(report['status'], 'captured')
            finally:
                m8_trial.ROOT = old_root

    def test_acceptance_run_still_requires_offline_attestation(self):
        with mock.patch.object(sys, 'argv', ['m8_trial.py']):
            with self.assertRaises(SystemExit) as raised:
                m8_trial.main()
        self.assertEqual(raised.exception.code, 2)

    def test_process_inspection_failure_preserves_system_counters_and_marks_partial(self):
        with mock.patch.object(m8_trial, 'system_sample', return_value={'swap_used_bytes': 42, 'pressure_level': 2}), mock.patch.object(m8_trial, 'command', side_effect=PermissionError()):
            result = m8_trial.sample()
        self.assertEqual(result['swap_used_bytes'], 42)
        self.assertEqual(result['pressure_level'], 2)
        self.assertEqual(result['process_sampling_error'], 'PermissionError')
        self.assertEqual(result['groups'], {})

    def test_group_peaks_do_not_treat_missing_footprints_as_zero(self):
        result = m8_trial.summarize([
            {'swap_used_bytes':0,'pressure_level':1,'groups':{'fixture':{'rss_bytes':10,'physical_footprint_bytes':20}}},
            {'swap_used_bytes':0,'pressure_level':1,'groups':{'fixture':{'rss_bytes':30,'physical_footprint_bytes':None}}}])
        self.assertEqual(result['sampled_group_peaks']['fixture']['rss_bytes'], 30)
        self.assertIsNone(result['sampled_group_peaks']['fixture']['physical_footprint_bytes'])

    def test_process_filter_does_not_return_unrelated_private_commands(self):
        result = m8_trial.classify_processes('12 10 /Applications/Ollama.app/Contents/Resources/ollama\n13 20 /System/Applications/Safari.app/Contents/MacOS/Safari\n14 99 /private/personal-document\ninvalid')
        self.assertEqual(result, [(12, 'all_visible_ollama', 10240), (13, 'safari_and_shared_webkit', 20480)])

    def test_summary_preserves_warning_at_end_and_swap_growth(self):
        result = m8_trial.summarize([{'swap_used_bytes':10,'pressure_level':1},
                                     {'swap_used_bytes':30,'pressure_level':2},
                                     {'swap_used_bytes':25,'pressure_level':2}])
        self.assertEqual(result['swap_growth_bytes'],15)
        self.assertEqual(result['swap_peak_bytes'],30)
        self.assertEqual(result['pressure_end'],2)
        self.assertEqual(result['pressure_levels_observed'],[1,2])

    def test_no_samples_cannot_be_reported_as_capture(self):
        self.assertEqual(m8_trial.summarize([]), {'status':'no_samples'})


if __name__ == '__main__': unittest.main()

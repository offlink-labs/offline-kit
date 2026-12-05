import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('guide', Path(__file__).parents[1] / 'scripts/map03_guided_acceptance.py')
guide = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guide)


class GuideTests(unittest.TestCase):
    def test_bootstrap_uses_r7_for_runner_and_default_python(self):
        code = guide.runner_bootstrap() + "a=m.parse_args(['--phase','run','--package-id','portugal-area-candidate','--edition','2026-11-16-z11']); print(json.dumps([str(m.ROOT),str(a.python)]))"
        result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, check=True)
        root, python = json.loads(result.stdout)
        self.assertEqual(root, '/Volumes/OFFLINE-KIT/M1-maps-r7/checkout')
        self.assertEqual(python, str((guide.ROOT / 'projects/offline-lab/.venv/bin/python').resolve()))
        self.assertEqual(guide.base_command()[2], '-c')

    def report(self):
        return {'technical_passed': True, 'phase_status': guide.PENDING,
                'candidate': {'id': guide.PACKAGE, 'edition': guide.EDITION}}

    def test_failed_or_wrong_candidate_cannot_eject(self):
        for change in ({'technical_passed': False}, {'cleanup_pending': {'id': 'x'}},
                       {'candidate': {'id': 'other', 'edition': guide.EDITION}},
                       {'phase_status': 'incomplete'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                guide.require_run_passed({**self.report(), **change})

    def test_still_mounted_cannot_record_absence(self):
        with tempfile.TemporaryDirectory() as tmp:
            mount = Path(tmp) / 'mount'; mount.mkdir()
            state = {}
            with patch.object(guide, 'MOUNT', mount), patch('builtins.input', return_value=''):
                with self.assertRaises(ValueError):
                    guide.remount(state, Path(tmp) / 'state.json')
            self.assertNotIn('absence_observed', state)

    def test_absence_checkpoint_survives_wait_for_reconnect(self):
        with tempfile.TemporaryDirectory() as tmp:
            mount = Path(tmp) / 'mount'; state_path = Path(tmp) / 'state.json'
            state = {}
            with patch.object(guide, 'MOUNT', mount), patch('builtins.input', return_value=''):
                with self.assertRaises(ValueError):
                    guide.remount(state, state_path)
                self.assertTrue(json.loads(state_path.read_text())['absence_observed'])
                mount.mkdir()
                guide.remount(state, state_path)

    def test_symlink_report_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / 'real.json'; report.write_text('{}')
            link = Path(tmp) / 'linked.json'; link.symlink_to(report)
            with self.assertRaises(ValueError):
                guide.read_report(link)

    def test_interrupted_phase_recovers_only_unique_passed_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'checkout'
            report_dir = root / 'docs/evidence/maps/map03/m1/run-one'
            report_dir.mkdir(parents=True)
            (report_dir / 'evaluation.json').write_text(json.dumps(self.report()))
            state_path = Path(tmp) / 'state.json'
            guide.save_state(state_path, {'status': 'running', 'previous_reports': []})
            with patch.object(guide, '__file__', str(Path(tmp) / 'host-guide.py')), \
                    patch('sys.executable', '/usr/bin/python3'), patch.object(guide, 'ROOT', root), patch('sys.stdin.isatty', return_value=True), \
                    patch.object(guide, 'remount', side_effect=EOFError), patch('os.chdir'):
                with self.assertRaises(EOFError):
                    guide.main(['--state', str(state_path)])
            self.assertEqual(json.loads(state_path.read_text())['status'], 'awaiting_remount')

    def test_incomplete_finished_attempt_stays_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'state.json'
            guide.save_state(path, {'status': 'finished', 'accepted': False})
            with patch.object(guide, '__file__', str(Path(tmp) / 'host-guide.py')), \
                    patch('sys.executable', '/usr/bin/python3'), patch('sys.stdin.isatty', return_value=True), patch('os.chdir'):
                self.assertEqual(guide.main(['--state', str(path)]), 1)

    def test_removable_script_rejected_before_preflight(self):
        with patch('sys.executable', '/usr/bin/python3'), \
                patch.object(guide, '__file__', '/Volumes/OFFLINE-KIT/guide.py'), \
                patch.object(guide, 'preflight') as preflight:
            with self.assertRaises(ValueError):
                guide.main(['--preflight', '--state', '/private/tmp/synthetic-guide-state.json'])
            preflight.assert_not_called()

    def test_removable_interpreter_rejected_before_preflight(self):
        with patch('sys.executable', '/Volumes/OFFLINE-KIT/python'), \
                patch.object(guide, 'preflight') as preflight:
            with self.assertRaises(ValueError):
                guide.main(['--preflight'])
            preflight.assert_not_called()


if __name__ == '__main__':
    unittest.main()

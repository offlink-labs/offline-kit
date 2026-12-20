"""Exercise delayed launchd teardown without launching or signalling processes."""
import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

PATH = Path(__file__).parent/'ui/native_fixture_cleanup.py'
spec = importlib.util.spec_from_file_location('native_fixture_cleanup', PATH)
cleanup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleanup)
TARGET = 'gui/501/org.offlink.lifecycle.' + 'a'*32


def result(code=0, error=''):
    return subprocess.CompletedProcess([], code, stdout='', stderr=error)


class NativeFixtureCleanupTests(unittest.TestCase):
    def test_delayed_removal_is_polled_until_missing_service(self):
        with patch.object(cleanup.subprocess, 'run', side_effect=[result(), result(), result(),
                result(113, 'Could not find service "fixture"')]) as run, \
             patch.object(cleanup.time, 'sleep') as sleep:
            cleanup.remove_fixture_service(TARGET)
        self.assertEqual([call.args[0][1] for call in run.call_args_list], ['bootout','print','print','print'])
        self.assertEqual(sleep.call_count, 2)

    def test_lingering_service_fails_at_deadline(self):
        now = [0.0]
        def sleep(seconds):
            now[0] += seconds
        with patch.object(cleanup.subprocess, 'run', return_value=result()) as run, \
             patch.object(cleanup.time, 'monotonic', side_effect=lambda: now[0]), \
             patch.object(cleanup.time, 'sleep', side_effect=sleep):
            with self.assertRaisesRegex(AssertionError, 'remained registered'):
                cleanup.remove_fixture_service(TARGET, timeout=.11)
        self.assertEqual(run.call_count, 4)
        self.assertEqual(now[0], .11)

    def test_other_errors_are_not_treated_as_removal(self):
        for failure in [result(1, 'Operation not permitted'), result(113, 'Could not find domain')]:
            with self.subTest(error=failure.stderr), \
                 patch.object(cleanup.subprocess, 'run', side_effect=[result(), failure]):
                with self.assertRaisesRegex(AssertionError, 'Unable to verify'):
                    cleanup.remove_fixture_service(TARGET)

    def test_bootout_failure_is_not_ignored(self):
        with patch.object(cleanup.subprocess, 'run', side_effect=subprocess.CalledProcessError(5, ['launchctl'])) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                cleanup.remove_fixture_service(TARGET)
            self.assertEqual(run.call_count, 1)

    def test_hung_probe_is_bounded(self):
        with patch.object(cleanup.subprocess, 'run', side_effect=[result(), subprocess.TimeoutExpired(['launchctl'], .1)]) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                cleanup.remove_fixture_service(TARGET, timeout=.1)
            self.assertLessEqual(run.call_args.kwargs['timeout'], .1)

    def test_nonfixture_targets_are_rejected_before_commands(self):
        for target in ['system/com.apple.example', 'gui/501/org.offlink.lifecycle.', TARGET+'extra']:
            with self.subTest(target=target), patch.object(cleanup.subprocess, 'run') as run:
                with self.assertRaises(ValueError):
                    cleanup.remove_fixture_service(target)
                run.assert_not_called()

    def test_invalid_timeout_is_rejected_before_commands(self):
        for timeout in [0, -1, float('inf'), float('nan')]:
            with self.subTest(timeout=timeout), patch.object(cleanup.subprocess, 'run') as run:
                with self.assertRaises(ValueError):
                    cleanup.remove_fixture_service(TARGET, timeout=timeout)
                run.assert_not_called()

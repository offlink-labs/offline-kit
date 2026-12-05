"""CI must fail when optional UI tests would silently disappear."""
import contextlib
import io
import unittest
from unittest import mock
from scripts import run_ci_tests


class CIRunnerTests(unittest.TestCase):
    def test_missing_web_dependency_fails_preflight_before_running_tests(self):
        def unavailable(name):
            if name == 'httpx':
                raise ImportError('fixture missing HTTPX')
            return object()
        with mock.patch.object(run_ci_tests.importlib, 'import_module', side_effect=unavailable):
            with mock.patch.object(run_ci_tests.unittest.defaultTestLoader, 'discover') as discover:
                with contextlib.redirect_stderr(io.StringIO()) as output:
                    self.assertEqual(run_ci_tests.main(['--check-only']), 1)
                self.assertIn('httpx', output.getvalue())
                discover.assert_not_called()

    def test_only_explicit_native_tests_can_skip_on_linux(self):
        native = mock.Mock()
        native.id.return_value = next(iter(run_ci_tests.MAC_ONLY_TESTS))
        web = mock.Mock()
        web.id.return_value = 'test_web.WebTests.test_search'
        skipped = [(native, 'native macOS test'), (web, 'missing dependency')]
        self.assertEqual(run_ci_tests.unexpected_skips(skipped, 'linux'),
                         [('test_web.WebTests.test_search', 'missing dependency')])
        self.assertEqual(len(run_ci_tests.unexpected_skips(skipped, 'darwin')), 2)

    def test_native_music_skip_is_platform_specific(self):
        native = mock.Mock()
        native.id.return_value = 'test_music_catalog.MusicCatalogTests.test_native_scanning_without_ffmpeg_runtime'
        skipped = [(native, 'macOS and a fixture encoder required')]
        self.assertEqual(run_ci_tests.unexpected_skips(skipped, 'linux'), [])
        self.assertEqual(len(run_ci_tests.unexpected_skips(skipped, 'darwin')), 1)


if __name__ == '__main__':
    unittest.main()

"""The offline UI launcher starts only a staged local runtime, from any cwd."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


LAUNCHER = Path(__file__).resolve().parents[1] / 'scripts' / 'serve_ui_offline.sh'


class OfflineUILauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'fake kit'
        (self.root / 'scripts').mkdir(parents=True)
        shutil.copy2(LAUNCHER, self.root / 'scripts/serve_ui_offline.sh')
        (self.root / 'src/offline_kit').mkdir(parents=True)
        (self.root / 'src/offline_kit/web.py').write_text('fixture only\n')
        (self.root / 'frontend/dist').mkdir(parents=True)
        (self.root / 'frontend/dist/index.html').write_text('fixture only\n')
        python = self.root / 'projects/offline-lab/.venv/bin/python'
        python.parent.mkdir(parents=True)
        python.write_text('#!/bin/sh\n'
                          'if [ "$1" = "-c" ]; then exit 0; fi\n'
                          'printf "%s\\n" "$PWD" "$PYTHONPATH" "$@" > "$FAKE_LAUNCH_LOG"\n')
        python.chmod(0o755)
        self.log = Path(self.temp.name) / 'launch.log'
        self.start_log = Path(self.temp.name) / 'start.log'
        (self.root / 'bootstrap.sh').write_text(
            '#!/bin/bash\n'
            'if [ "$1" = "storage-check" ]; then exit "${FAKE_STORAGE_EXIT:-0}"; fi\n'
            'printf "%s" "$1" > "$FAKE_START_LOG"\n'
            'exit "${FAKE_START_EXIT:-0}"\n')

    def tearDown(self):
        self.temp.cleanup()

    def run_launcher(self, **environment):
        return subprocess.run(
            ['/bin/bash', str(self.root / 'scripts/serve_ui_offline.sh')],
            cwd=self.temp.name,
            env={**os.environ, 'FAKE_LAUNCH_LOG': str(self.log), 'FAKE_START_LOG': str(self.start_log), **environment},
            capture_output=True, text=True, timeout=5,
        )

    def test_starts_local_server_from_another_directory(self):
        result = self.run_launcher(OFFLINE_KIT_UI_PORT='8123')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.start_log.read_text(), 'start')
        self.assertIn('http://127.0.0.1:8123/', result.stdout)
        self.assertEqual(self.log.read_text().splitlines(), [
            str(self.root.resolve()), str((self.root / 'src').resolve()), '-m', 'offline_kit.cli_server', '--port', '8123'])

    def test_missing_bundle_or_runtime_fails_before_start(self):
        (self.root / 'frontend/dist/index.html').unlink()
        result = self.run_launcher()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Compiled UI is missing', result.stderr)
        self.assertFalse(self.log.exists())
        (self.root / 'frontend/dist/index.html').write_text('fixture only\n')
        (self.root / 'projects/offline-lab/.venv/bin/python').unlink()
        result = self.run_launcher()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('SSD Python environment is missing', result.stderr)
        self.assertFalse(self.log.exists())

    def test_storage_failure_stops_before_ollama_or_ui(self):
        result = self.run_launcher(FAKE_STORAGE_EXIT='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Storage compatibility check failed', result.stderr)
        self.assertFalse(self.start_log.exists())
        self.assertFalse(self.log.exists())

    def test_ollama_start_failure_still_launches_ui(self):
        result = self.run_launcher(FAKE_START_EXIT='1')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Local chat unavailable', result.stderr)
        self.assertTrue(self.log.exists())

    def test_invalid_port_fails_before_start(self):
        result = self.run_launcher(OFFLINE_KIT_UI_PORT='8123;curl example.invalid')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Port must contain', result.stderr)
        self.assertFalse(self.log.exists())

    def test_relocated_checkout_uses_new_paths_from_alternate_home(self):
        previous = self.root
        self.root = previous.parent / 'Remounted Kit Ω'
        previous.rename(self.root)
        home = previous.parent / 'Different User'
        home.mkdir()
        result = self.run_launcher(HOME=str(home))
        self.assertEqual(result.returncode, 0, result.stderr)
        args = self.log.read_text().splitlines()
        self.assertEqual(args[:2], [str(self.root.resolve()), str((self.root / 'src').resolve())])
        self.assertEqual(list(home.iterdir()), [])
        self.assertFalse(previous.exists())


if __name__ == '__main__':
    unittest.main()

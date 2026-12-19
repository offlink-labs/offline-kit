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
                          'if [ "$1" = "-m" ] && [ "$2" = "offline_kit.legacy_startup" ]; then\n'
                          '  [ -f "$PWD/frontend/dist/index.html" ] || { echo "Compiled UI is missing" >&2; exit 1; }\n'
                          '  exit "${FAKE_PREFLIGHT_EXIT:-0}"\n'
                          'fi\n'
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

    def moved_runtime(self, direct=False):
        shutil.copy2(LAUNCHER.with_name('relocate_venv.py'), self.root / 'scripts')
        venv = self.root / 'projects/offline-lab/.venv'
        runtime = Path('python/cpython-3.12.16-macos-aarch64-none/bin/python3.12')
        staged = self.root / runtime
        staged.parent.mkdir(parents=True)
        python = venv / 'bin/python'
        python.rename(staged)
        staged.write_text('#!/bin/sh\nif [ "$1" = "-I" ]; then exec python3 "$@"; fi\n'
                          + staged.read_text())
        old = self.root.resolve()
        (venv / 'pyvenv.cfg').write_text(f'home = {old / runtime.parent}\nversion = 3.12.16\n')
        if direct:
            python.symlink_to(old / runtime)
        else:
            python.symlink_to('python3.12')
            (venv / 'bin/python3.12').symlink_to(old / runtime)
        self.root = self.root.rename(self.root.parent / 'Kit Ω 1')
        return old / runtime, self.root / runtime, self.root / 'projects/offline-lab/.venv'

    def test_rebinds_chain_across_two_moves(self):
        old, staged, venv = self.moved_runtime()
        result = self.run_launcher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((venv / 'bin/python').resolve(), staged.resolve())
        self.assertFalse(Path(os.readlink(venv / 'bin/python3.12')).is_absolute())
        self.assertFalse(old.exists())
        self.root = self.root.rename(self.root.parent / 'Kit 2')
        result = self.run_launcher()
        self.assertEqual(result.returncode, 0, result.stderr)
        config = (self.root / 'projects/offline-lab/.venv/pyvenv.cfg').read_text()
        self.assertIn(str(self.root.resolve()), config)
        self.assertNotIn('Kit Ω 1', config)

    def test_occupied_previous_mount_never_runs_old_python(self):
        old, staged, venv = self.moved_runtime(direct=True)
        old.parent.mkdir(parents=True)
        old.write_text('#!/bin/sh\nexit 42\n')
        old.chmod(0o755)
        result = self.run_launcher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((venv / 'bin/python').resolve(), staged.resolve())
        self.assertEqual(old.read_text(), '#!/bin/sh\nexit 42\n')

    def test_storage_failure_prevents_repair(self):
        old, _, venv = self.moved_runtime(direct=True)
        self.assertNotEqual(self.run_launcher(FAKE_STORAGE_EXIT='1').returncode, 0)
        self.assertEqual(os.readlink(venv / 'bin/python'), str(old))

    def test_rejects_external_runtime_link(self):
        old, staged, venv = self.moved_runtime(direct=True)
        staged.unlink()
        staged.symlink_to('/bin/sh')
        self.assertNotEqual(self.run_launcher().returncode, 0)
        self.assertEqual(os.readlink(venv / 'bin/python'), str(old))
        self.assertFalse(self.start_log.exists())

    def test_rejects_unrelated_interpreter_target(self):
        _, _, venv = self.moved_runtime(direct=True)
        (venv / 'bin/python').unlink()
        (venv / 'bin/python').symlink_to('/bin/sh')
        self.assertNotEqual(self.run_launcher().returncode, 0)
        self.assertFalse(self.start_log.exists())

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

    def test_shared_preflight_failure_stops_before_ollama_or_ui(self):
        result = self.run_launcher(FAKE_PREFLIGHT_EXIT='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Startup checks failed', result.stderr)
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

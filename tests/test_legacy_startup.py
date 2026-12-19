"""Legacy startup parity without running services, installing tools or using a drive."""
import contextlib
import io
import json
import os
from pathlib import Path
import socket
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offline_kit import legacy_startup, cli_server
from offline_kit.paths import PathError


class LegacyStartupTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / 'fixture'
        (self.root / 'frontend/dist').mkdir(parents=True)
        (self.root / 'frontend/dist/index.html').write_text('<html>fixture</html>')

    def snapshot(self):
        return {str(p.relative_to(self.root)):p.read_bytes()
                for p in self.root.rglob('*') if p.is_file() and not p.is_symlink()}

    def cli(self):
        with mock.patch.object(sys, 'argv', ['cli_server', '--no-browser']), \
             mock.patch.object(cli_server, 'ROOT', self.root), \
             mock.patch.object(cli_server, 'run') as run:
            cli_server.main()
            return run

    def test_missing_optional_assets_still_allow_offline_recovery_ui(self):
        before = self.snapshot()
        with mock.patch.object(socket.socket, 'connect', side_effect=AssertionError('No network')):
            result = legacy_startup.inspect_startup(self.root)
            self.assertEqual(result['status'], 'degraded')
            self.assertEqual({w['code'] for w in result['warnings']}, {'catalog_missing', 'models_missing'})
            self.cli().assert_called_once()
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / 'runtime').exists())
        self.assertEqual(result['automatic_download_bytes'], 0)

    def test_ready_assets_and_shell_module_use_same_decision(self):
        (self.root / 'index').mkdir()
        (self.root / 'index/catalog.sqlite').write_bytes(b'presence fixture, not catalog validation')
        (self.root / 'models/ollama/manifests').mkdir(parents=True)
        expected = legacy_startup.inspect_startup(self.root)
        self.assertEqual(expected['status'], 'ready')
        output = io.StringIO()
        with mock.patch.object(sys, 'argv', ['preflight', '--root', str(self.root), '--json']), \
             contextlib.redirect_stdout(output):
            self.assertEqual(legacy_startup.main(), 0)
        self.assertEqual(json.loads(output.getvalue()), expected)
        self.cli().assert_called_once()

    def test_missing_ui_rejects_both_entrypoints_without_writes(self):
        (self.root / 'frontend/dist/index.html').unlink()
        before = self.snapshot()
        with self.assertRaises(legacy_startup.StartupError) as error:
            legacy_startup.inspect_startup(self.root)
        self.assertEqual(error.exception.code, 'ui_missing')
        with mock.patch.object(sys, 'argv', ['cli_server', '--no-browser']), \
             mock.patch.object(cli_server, 'ROOT', self.root), \
             mock.patch.object(cli_server, 'run') as run:
            with self.assertRaises(SystemExit):
                cli_server.main()
            run.assert_not_called()
        self.assertEqual(self.snapshot(), before)

    def test_runtime_failure_is_actionable_without_writes(self):
        before = self.snapshot()
        with mock.patch.object(legacy_startup.importlib, 'import_module', side_effect=ImportError('fixture')):
            with self.assertRaises(legacy_startup.StartupError) as error:
                legacy_startup.inspect_startup(self.root)
        self.assertEqual(error.exception.code, 'runtime_unavailable')
        self.assertIn('offline runtime', str(error.exception))
        self.assertEqual(self.snapshot(), before)

    def test_symlinked_ui_and_catalog_do_not_escape_to_external_files(self):
        outside = self.root.parent / 'outside'
        outside.write_bytes(b'keep fixture')
        for relative in ('frontend/dist/index.html', 'index/catalog.sqlite'):
            path = self.root / relative
            path.parent.mkdir(exist_ok=True, parents=True)
            if path.exists():
                path.unlink()
            path.symlink_to(outside)
            with self.subTest(relative=relative), self.assertRaises(legacy_startup.StartupError):
                legacy_startup.inspect_startup(self.root)
            path.unlink()
            if relative == 'frontend/dist/index.html':
                path.write_text('fixture')
        self.assertEqual(outside.read_bytes(), b'keep fixture')

    def test_drive_replacement_error_is_preserved_as_stable_code(self):
        with mock.patch.object(legacy_startup.ReadPaths, 'checkout', side_effect=PathError('selection_changed')):
            with self.assertRaises(legacy_startup.StartupError) as error:
                legacy_startup.inspect_startup(self.root)
        self.assertEqual(error.exception.code, 'selection_changed')


class LazyLegacyAppTests(unittest.TestCase):
    def setUp(self):
        from offline_kit import web
        self.web = web
        absent = object()
        previous = web.__dict__.pop('app', absent)
        def restore_cache():
            web.__dict__.pop('app', None)
            if previous is not absent:
                web.__dict__['app'] = previous
        self.addCleanup(restore_cache)

    def test_unavailable_ui_preserves_login_fd_and_does_not_create_or_cache_app(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            with mock.patch.object(self.web, 'ROOT', root), \
                 mock.patch.object(self.web, 'create_app') as factory, \
                 mock.patch.dict(os.environ, {'OFFLINE_KIT_LOGIN_OUTPUT_FD':'8'}):
                with self.assertRaises(legacy_startup.StartupError) as error:
                    getattr(self.web, 'app')
                self.assertEqual(error.exception.code, 'ui_missing')
                factory.assert_not_called()
                self.assertNotIn('app', self.web.__dict__)
                self.assertEqual(os.environ['OFFLINE_KIT_LOGIN_OUTPUT_FD'], '8')
                (root / 'frontend/dist').mkdir(parents=True)
                (root / 'frontend/dist/index.html').write_text('repaired fixture')
                with contextlib.redirect_stderr(io.StringIO()):
                    getattr(self.web, 'app')
                factory.assert_called_once_with(login_output_fd=8)
                self.assertNotIn('OFFLINE_KIT_LOGIN_OUTPUT_FD', os.environ)

    def test_ready_lazy_app_checks_once_before_factory_and_keeps_cached_instance(self):
        events = []
        sentinel = object()
        def inspect(root):
            events.append('preflight')
            self.assertEqual(os.environ['OFFLINE_KIT_LOGIN_OUTPUT_FD'], '9')
            return {'warnings':[]}
        def factory(**kwargs):
            events.append('factory')
            self.assertEqual(kwargs, {'login_output_fd':9})
            return sentinel
        with mock.patch.object(legacy_startup, 'inspect_startup', side_effect=inspect) as preflight, \
             mock.patch.object(self.web, 'create_app', side_effect=factory), \
             mock.patch.dict(os.environ, {'OFFLINE_KIT_LOGIN_OUTPUT_FD':'9'}):
            self.assertIs(self.web.app, sentinel)
            self.assertIs(self.web.app, sentinel)
            preflight.assert_called_once_with(self.web.ROOT)
        self.assertEqual(events, ['preflight', 'factory'])


class LegacyModuleEntryTests(unittest.TestCase):
    def run_without_site_packages(self, *arguments):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            package = root / 'src/offline_kit'
            package.mkdir(parents=True)
            for name in ('__init__.py', 'cli_server.py', 'legacy_startup.py', 'paths.py',
                         'path_roles.py', 'runtime_context.py'):
                shutil.copyfile(ROOT / 'src/offline_kit' / name, package / name)
            (root / 'scripts').mkdir()
            shutil.copyfile(ROOT / 'scripts/storage.py', root / 'scripts/storage.py')
            (root / 'frontend/dist').mkdir(parents=True)
            (root / 'frontend/dist/index.html').write_text('synthetic UI')
            before = {str(path.relative_to(root)):path.read_bytes()
                      for path in root.rglob('*') if path.is_file()}
            result = subprocess.run([sys.executable, '-S', '-B', '-m', 'offline_kit.cli_server', *arguments],
                cwd=root, env={**os.environ, 'PYTHONPATH':str(root / 'src')},
                capture_output=True, text=True, timeout=10)
            after = {str(path.relative_to(root)):path.read_bytes()
                     for path in root.rglob('*') if path.is_file()}
            self.assertEqual(after, before)
            self.assertFalse((root / 'runtime').exists())
            return result

    def test_missing_real_dependency_has_actionable_error_without_traceback(self):
        # -S omits installed site packages for this child only; no environment is changed.
        result = self.run_without_site_packages('--no-browser')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('runtime_unavailable', result.stderr)
        self.assertIn('Restore the locked offline runtime', result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        self.assertNotIn('ModuleNotFoundError', result.stderr)

    def test_help_and_argument_errors_work_without_dependencies(self):
        result = self.run_without_site_packages('--help')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--no-browser', result.stdout)
        result = self.run_without_site_packages('--port', '99999')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('port must be between', result.stderr)
        self.assertNotIn('runtime_unavailable', result.stderr)


class BootstrapStartupPolicyTests(unittest.TestCase):
    def test_storage_policy_runs_before_any_folder_or_listener_action(self):
        definitions = (ROOT / 'bootstrap.sh').read_text().split('case "$MODE" in')[0]
        with tempfile.TemporaryDirectory() as temporary:
            script = Path(temporary) / 'fixture.sh'
            script.write_text(definitions + '''
storage_preflight() { printf 'storage:%s\\n' "$1"; return "$FIXTURE_STORAGE_EXIT"; }
folders() { printf 'folders\\n'; }
check_ollama_port() { printf 'ports\\n'; }
owned_listener_ready() { return 0; }
start
''')
            for status in (0, 1):
                result = subprocess.run(['/bin/bash', str(script)], capture_output=True, text=True,
                    env={**os.environ, 'FIXTURE_STORAGE_EXIT':str(status)}, timeout=5)
                self.assertEqual(result.returncode, status)
                self.assertEqual(result.stdout.splitlines()[0], 'storage:metadata')
                if status:
                    self.assertEqual(result.stdout.splitlines(), ['storage:metadata'])
                else:
                    self.assertEqual(result.stdout.splitlines()[1:3], ['folders', 'ports'])


if __name__ == '__main__':
    unittest.main()

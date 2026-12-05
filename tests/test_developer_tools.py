"""First-run CLT guidance using fake commands/installers; no host installation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import staged_developer_tools as staged


class DeveloperToolsBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='kit-clt-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "another user's kit"
        self.root.mkdir()
        self.bootstrap = self.root / 'bootstrap.sh'
        self.bootstrap.write_text((ROOT / 'bootstrap.sh').read_text())
        self.selected = self.root / 'Developer Tools'
        self.log = self.root / 'unexpected-actions'

    def run_check(self, command='developer-tools', selected=True, system='Darwin'):
        # Export command stubs into the real bootstrap entry point. Any install,
        # launch or network command is a test failure; only fake tool versions run.
        harness = '''
uname() { if [[ "$1" == -s ]]; then printf '%s\\n' "$TEST_SYSTEM"; else echo arm64; fi; }
sw_vers() { echo 27.2; }
xcode-select() { [[ "$1" == -p && "$TEST_SELECTED" == yes ]] || return 1; printf '%s\\n' "$TEST_DEVELOPER"; }
curl() { echo curl >> "$TEST_LOG"; return 90; }
sudo() { echo sudo >> "$TEST_LOG"; return 90; }
open() { echo open >> "$TEST_LOG"; return 90; }
git() { echo git-launcher >> "$TEST_LOG"; return 90; }
make() { echo make-launcher >> "$TEST_LOG"; return 90; }
export -f uname sw_vers xcode-select curl sudo open git make
/bin/bash "$TEST_BOOTSTRAP" "$TEST_COMMAND"
'''
        return subprocess.run(['/bin/bash', '-c', harness], env={**os.environ,
            'TEST_SYSTEM': system, 'TEST_SELECTED': 'yes' if selected else 'no',
            'TEST_DEVELOPER': str(self.selected), 'TEST_LOG': str(self.log),
            'TEST_BOOTSTRAP': str(self.bootstrap), 'TEST_COMMAND': command},
            capture_output=True, text=True, timeout=10)

    def tools(self, code=0):
        folder = self.selected / 'usr/bin'
        folder.mkdir(parents=True)
        for tool in ('git', 'make'):
            path = folder / tool
            path.write_text(f'#!/bin/sh\nexit {code}\n')
            path.chmod(0o755)

    def test_missing_selection_explains_offline_online_and_no_make_path(self):
        result = self.run_check(selected=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn('xcode-select --install', result.stdout)
        self.assertIn('SSD Python verifier is unavailable', result.stdout)
        self.assertIn('COMMAND_LINE_TOOLS.md', result.stdout)
        self.assertIn('not ready', result.stderr)
        self.assertFalse(self.log.exists())

    def test_selected_missing_or_partial_directory_is_not_ready(self):
        self.selected.mkdir()
        result = self.run_check()
        self.assertEqual(result.returncode, 1)
        self.assertNotIn('Developer tools: READY', result.stdout)
        self.assertFalse(self.log.exists())

    def test_selected_but_broken_binaries_are_not_ready(self):
        self.tools(code=1)
        self.assertEqual(self.run_check().returncode, 1)
        self.assertFalse(self.log.exists())

    def test_ready_tools_work_at_paths_with_spaces_without_invoking_launchers(self):
        self.tools()
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Developer tools: READY', result.stdout)
        self.assertNotIn('xcode-select --install', result.stdout)
        self.assertFalse(self.log.exists())

    def test_setup_online_fails_before_network_or_workspace_mutation(self):
        before = sorted(self.root.rglob('*'))
        result = self.run_check('setup-online', selected=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn('developer-tools', result.stdout)
        self.assertEqual(before, sorted(self.root.rglob('*')))
        self.assertFalse(self.log.exists())

    def test_plan_does_not_mistake_system_launcher_for_ready_git(self):
        result = self.run_check('plan', selected=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('not ready', result.stderr)
        self.assertNotIn('Developer tools: READY', result.stdout)
        self.assertFalse(self.log.exists())

    def test_non_macos_does_not_recommend_apple_installer(self):
        result = self.run_check(system='Linux')
        self.assertEqual(result.returncode, 0)
        self.assertNotIn('xcode-select --install', result.stdout)
        self.assertFalse(self.log.exists())


class StagedDeveloperToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='kit-clt-artifacts-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'config').mkdir()
        (self.root / 'installers').mkdir()
        self.archive = self.root / 'installers/clt.dmg'
        self.archive.write_bytes(b'synthetic installer; never execute')
        self.manifest = {'schema_version': 1, 'target': {
            'os': 'macos', 'architecture': 'arm64', 'minimum_version': '27.2',
            'maximum_version_exclusive': '28.0'}, 'artifacts': [{
            'id': 'git-host', 'kind': 'host_tool', 'version': 'fixture',
            'architecture': 'arm64', 'minimum_macos': '26.6',
            'maximum_macos_exclusive': '28.0', 'path': 'installers/clt.dmg',
            'sha256_local': hashlib.sha256(self.archive.read_bytes()).hexdigest(),
            'source_url': 'https://example.invalid/clt.dmg',
            'publisher_reference': 'https://example.invalid/clt',
            'publisher_reviewed': True, 'license': 'fixture',
            'publisher_signature': {'format': 'apple_pkg', 'signer': 'Apple Software',
                'package_name': 'Command Line Tools.pkg', 'certificate_sha256': 'a' * 64}}]}
        self.path = self.root / 'config/provisioning-m1.json'
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.manifest))

    def check(self, macos='27.2', architecture='arm64'):
        return staged.staged_installer(self.root, macos, architecture)

    def test_compatible_hash_verified_installer_selected_without_mutation(self):
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(self.check(), (self.archive, 'Command Line Tools.pkg'))
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_unsupported_os_and_architecture_never_hash_installer(self):
        for macos, arch in [('26.4', 'arm64'), ('28.0', 'arm64'), ('27.2', 'x86_64')]:
            with self.subTest(macos=macos, arch=arch), mock.patch.object(staged, 'assess') as assess:
                with self.assertRaises(staged.ProvisionError):
                    self.check(macos, arch)
                assess.assert_not_called()

    def test_missing_corrupt_and_unreviewed_installer_refused(self):
        self.archive.write_bytes(b'corrupt')
        with self.assertRaisesRegex(staged.ProvisionError, 'mismatch'):
            self.check()
        self.archive.unlink()
        with self.assertRaisesRegex(staged.ProvisionError, 'cannot verify'):
            self.check()
        self.manifest['artifacts'][0]['publisher_reviewed'] = False
        self.save()
        with self.assertRaisesRegex(staged.ProvisionError, 'not reviewed'):
            self.check()

    def test_symlinked_manifest_or_installer_refused(self):
        moved = self.root / 'manifest.json'
        self.path.rename(moved)
        self.path.symlink_to(moved)
        with self.assertRaisesRegex(staged.ProvisionError, 'Symlinked'):
            self.check()
        self.path.unlink()
        moved.rename(self.path)
        other = self.root / 'other.dmg'
        self.archive.rename(other)
        self.archive.symlink_to(other)
        with self.assertRaises(staged.ProvisionError):
            self.check()

    def test_malformed_manifest_fails_closed(self):
        self.path.write_text('{')
        with self.assertRaises(staged.ProvisionError):
            self.check()

    def test_cli_outputs_finder_and_native_signature_instructions_only(self):
        from contextlib import redirect_stdout
        from io import StringIO
        output = StringIO()
        with mock.patch.object(staged, 'ROOT', self.root), \
                mock.patch.object(staged.platform, 'system', return_value='Darwin'), \
                mock.patch.object(staged.platform, 'machine', return_value='arm64'), \
                mock.patch.object(staged.subprocess, 'check_output', return_value='27.2\n') as run, \
                redirect_stdout(output):
            self.assertEqual(staged.main(), 0)
        run.assert_called_once_with(['sw_vers', '-productVersion'], text=True)
        self.assertIn('Command-Shift-G', output.getvalue())
        self.assertIn('pkgutil --check-signature', output.getvalue())
        self.assertIn('not installation success', output.getvalue())


if __name__ == '__main__':
    unittest.main()

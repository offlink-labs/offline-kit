"""Release guards must reject secrets, missing notices and metadata drift."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('release_checks', ROOT / 'scripts/check_release.py')
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


class ReleaseCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ('LICENSE', 'config/release-dependencies.json', 'frontend/package.json', 'frontend/package-lock.json',
                     'requirements-ci.txt', 'requirements-web.txt', 'requirements-index.txt', 'requirements-updater.txt'):
            dst = self.root / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, dst)
        shutil.copytree(ROOT / 'frontend/public/assets/licenses', self.root / 'frontend/public/assets/licenses')
        shutil.copytree(ROOT / 'docs/third-party', self.root / 'docs/third-party')
        (self.root / '.github/workflows').mkdir(parents=True)

    def check(self):
        with patch.object(checks, 'source_files', return_value=[]):
            return checks.check(self.root)

    def test_optional_updater_inventory_drift_is_rejected(self):
        path = self.root / 'config/release-dependencies.json'
        inventory = json.loads(path.read_text())
        inventory['packages'] = [p for p in inventory['packages']
                                 if not (p['scope'] == 'optional-updater-runtime' and p['name'] == 'tuf')]
        path.write_text(json.dumps(inventory))
        self.assertIn('Optional updater inventory differs from hash-locked requirements', self.check()['issues'])

    def test_optional_updater_license_text_cannot_be_removed(self):
        (self.root / 'docs/third-party/updater-NOTICES.txt').unlink()
        self.assertTrue(any('Optional updater license notice changed:' in issue for issue in self.check()['issues']))

    def test_private_paths_and_tokens_are_rejected_without_printing_values(self):
        token = 'ghp_' + 'x' * 36
        (self.root / 'config.txt').write_text(token)
        issues = checks.inspect_sources(self.root, ['config.txt', 'projects/private.txt', '.env'])
        self.assertEqual(len(issues), 3)
        self.assertNotIn(token, '\n'.join(issues))

    def test_lock_inventory_drift_is_rejected(self):
        self.assertEqual(self.check()['status'], 'passed')
        path = self.root / 'config/release-dependencies.json'
        inventory = json.loads(path.read_text())
        inventory['packages'] = [p for p in inventory['packages'] if p['name'] != 'react']
        path.write_text(json.dumps(inventory))
        self.assertIn('Frontend dependency/license inventory differs from lockfile', self.check()['issues'])

    def test_source_ancestor_symlink_is_rejected_before_reading(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'file.py').write_text('private sibling data')
        (self.root / 'scripts').symlink_to(outside, target_is_directory=True)
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('outside file read')):
            issues = checks.inspect_sources(self.root, ['scripts/file.py'])
        self.assertEqual(issues, ['Symlink included in source release: scripts/file.py'])

    def test_font_license_and_project_license_changes_are_rejected(self):
        inventory = json.loads((self.root / 'config/release-dependencies.json').read_text())
        (self.root / inventory['fonts'][0]['notice']).write_text('notice removed')
        (self.root / 'LICENSE').write_text('not the selected license')
        report = self.check()
        self.assertEqual(report['status'], 'failed')
        self.assertTrue(any('Font notice changed' in i for i in report['issues']))
        self.assertTrue(any('Project LICENSE differs' in i for i in report['issues']))

    def test_optional_data_license_notice_cannot_be_removed(self):
        (self.root / 'docs/third-party/WordNet-LICENSE.txt').unlink()
        self.assertTrue(any('Optional data license notice changed' in i for i in self.check()['issues']))

    def test_unpinned_or_privileged_workflow_is_rejected(self):
        (self.root / '.github/workflows/unsafe.yml').write_text(
            'on: pull_request_target\npermissions:\n  contents: write\njobs:\n  steps:\n    - uses: actions/checkout@main\n')
        report = self.check()
        self.assertTrue(any('Privileged CI' in i for i in report['issues']))
        self.assertTrue(any('Unpinned CI action' in i for i in report['issues']))

    def test_scalar_inline_and_quoted_write_permissions_require_review(self):
        path = self.root / '.github/workflows/permissions.yml'
        for value in ('permissions: write-all', 'permissions: {contents: write}',
                      'permissions: {"contents": "write"}',
                      "permissions:\n  contents: 'write' # privileged"):
            with self.subTest(value=value):
                path.write_text(value + '\n')
                self.assertTrue(any('Privileged CI' in issue for issue in self.check()['issues']))


if __name__ == '__main__':
    unittest.main()

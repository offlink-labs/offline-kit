"""Release-source boundaries and rollback rehearsal fail-closed checks."""
import importlib.util
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import tarfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/validate_release_rollback.py'
spec = importlib.util.spec_from_file_location('release_rollback', SCRIPT)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


@unittest.skipUnless(shutil.which('git'), 'Git required for trusted source snapshots')
class RollbackValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'repository'
        self.root.mkdir()
        self.git('init', '-q')
        for name, contents in {'scripts/tool.py': '# trusted fixture\n',
                'src/offline_kit/__init__.py': '', 'bootstrap.sh': '#!/bin/bash\n', 'Makefile': '# fixture\n',
                'config/private-fixture.json': 'synthetic configuration',
                'projects/demo/private.txt': 'synthetic original data'}.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents)
        self.git('add', '.')
        self.git('-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null',
                 '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                 'commit', '-qm', 'synthetic source fixture')

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], check=True,
                              capture_output=True).stdout.decode().strip()

    def fixture(self, name='scripts/tool.py'):
        data = b'# synthetic baseline\n'
        path = self.root / 'tests/fixtures/rollback-baseline'
        path.parent.mkdir(parents=True)
        with tarfile.open(path.with_suffix('.tar.gz'), 'w:gz') as archive:
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        manifest = {'schema_version': 1, 'source_commit': 'a' * 40,
                    'archive_sha256': release.digest(path.with_suffix('.tar.gz')),
                    'files': {name: hashlib.sha256(data).hexdigest()}}
        path.with_suffix('.json').write_text(json.dumps(manifest))
        return path

    def test_bundled_baseline_does_not_need_old_git_history(self):
        self.fixture()
        commit, files = release.export_baseline(self.root, 'fixture', self.base / 'baseline')
        self.assertEqual(commit, 'a' * 40)
        self.assertEqual(set(files), {'scripts/tool.py'})
        release.verify_snapshot(self.base / 'baseline', files)

    def test_bundled_baseline_rejects_corruption_before_extracting(self):
        path = self.fixture()
        path.with_suffix('.tar.gz').write_bytes(b'corrupt fixture')
        with self.assertRaisesRegex(ValueError, 'archive digest'):
            release.export_baseline(self.root, 'fixture', self.base / 'baseline')
        self.assertFalse((self.base / 'baseline').exists())

    def test_bundled_baseline_rejects_traversal_even_with_matching_digest(self):
        self.fixture('../outside.py')
        with self.assertRaisesRegex(ValueError, 'Unsafe rollback fixture'):
            release.export_baseline(self.root, 'fixture', self.base / 'baseline')
        self.assertFalse((self.base / 'outside.py').exists())

    def test_candidate_snapshot_excludes_data_configuration_and_untracked_files(self):
        (self.root / 'scripts/local-secret.txt').write_text('synthetic untracked sentinel')
        output = self.base / 'candidate'
        manifest = release.export_candidate(self.root, output)
        self.assertEqual(set(manifest), {'scripts/tool.py', 'src/offline_kit/__init__.py', 'bootstrap.sh', 'Makefile'})
        self.assertFalse((output / 'config').exists())
        self.assertFalse((output / 'projects').exists())
        self.assertTrue((self.root / 'projects/demo/private.txt').exists())

    def test_baseline_uses_exact_local_commit_and_ignores_worktree_edits(self):
        baseline = self.git('rev-parse', 'HEAD')
        (self.root / 'scripts/tool.py').write_text('# new candidate fixture\n')
        output = self.base / 'baseline'
        commit, manifest = release.export_baseline(self.root, baseline, output)
        self.assertEqual(commit, baseline)
        self.assertEqual((output / 'scripts/tool.py').read_text(), '# trusted fixture\n')
        release.verify_snapshot(output, manifest)
        self.assertEqual((self.root / 'scripts/tool.py').read_text(), '# new candidate fixture\n')

    def test_map_manifest_is_included_only_when_present_in_revision(self):
        baseline = self.git('rev-parse', 'HEAD')
        manifest = self.root / 'config/map-viewer.json'
        manifest.write_text('{"assets": {}}')
        self.git('add', 'config/map-viewer.json')
        candidate = self.base / 'candidate'
        files = release.export_candidate(self.root, candidate)
        self.assertIn('config/map-viewer.json', files)
        self.assertEqual((candidate / 'config/map-viewer.json').read_text(), manifest.read_text())
        self.assertFalse((candidate / 'config/private-fixture.json').exists())
        old = self.base / 'old'
        release.export_baseline(self.root, baseline, old)
        self.assertFalse((old / 'config').exists())
        self.git('-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null',
                 '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                 'commit', '-qm', 'add public map manifest')
        new = self.base / 'new'
        _, files = release.export_baseline(self.root, self.git('rev-parse', 'HEAD'), new)
        self.assertIn('config/map-viewer.json', files)
        self.assertFalse((new / 'config/private-fixture.json').exists())

    def test_app_and_format_metadata_are_exported_without_private_config(self):
        paths = ['config/app-metadata.json', 'packages/contracts/category-formats.json']
        for name in paths:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{}')
            self.git('add', name)
        output = self.base / 'candidate'
        files = release.export_candidate(self.root, output)
        for name in paths:
            self.assertIn(name, files)
            self.assertTrue((output / name).exists())
        self.assertFalse((output / 'config/private-fixture.json').exists())

    def test_corrupted_or_added_source_is_rejected_before_execution(self):
        output = self.base / 'candidate'
        manifest = release.export_candidate(self.root, output)
        (output / 'scripts/tool.py').write_text('# changed\n')
        with self.assertRaisesRegex(ValueError, 'refusing execution'):
            release.verify_snapshot(output, manifest)
        (output / 'scripts/tool.py').write_text('# trusted fixture\n')
        (output / 'extra.py').write_text('# unexpected\n')
        with self.assertRaisesRegex(ValueError, 'refusing execution'):
            release.verify_snapshot(output, manifest)

    def test_rejects_symbolic_source_and_non_commit_reference(self):
        original = self.root / 'scripts/tool.py'
        original.unlink()
        original.symlink_to(self.root / 'projects/demo/private.txt')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            release.export_candidate(self.root, self.base / 'candidate')
        with self.assertRaisesRegex(ValueError, 'hexadecimal'):
            release.export_baseline(self.root, 'HEAD', self.base / 'baseline')

    def test_candidate_source_ancestor_symlink_is_rejected(self):
        external = self.base / 'external-scripts'
        (self.root / 'scripts').rename(external)
        (self.root / 'scripts').symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            release.export_candidate(self.root, self.base / 'candidate')

    def test_existing_snapshot_directory_is_never_overwritten(self):
        output = self.base / 'retained'
        output.mkdir()
        marker = output / 'retained.txt'
        marker.write_text('keep')
        with self.assertRaises(FileExistsError):
            release.export_candidate(self.root, output)
        self.assertEqual(marker.read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()

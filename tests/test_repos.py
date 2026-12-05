"""No-network tests for repository registry safety checks."""
import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock


SRC = Path(__file__).resolve().parents[1] / "scripts" / "repos.py"
spec = importlib.util.spec_from_file_location("offline_kit_repos", SRC)
repos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repos)


class RepositorySafetyTests(unittest.TestCase):
    def test_refuses_a_symlinked_repository_location(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old_root = repos.ROOT
            repos.ROOT = root
            try:
                (root / "repositories").mkdir()
                outside = root / "outside"
                outside.mkdir()
                (root / "repositories" / "reference").symlink_to(outside, target_is_directory=True)
                with self.assertRaisesRegex(RuntimeError, "Refusing symlink"):
                    repos.location({"name": "reference", "kind": "reference"})
            finally:
                repos.ROOT = old_root

    def test_symlinked_group_roots_are_rejected_before_git(self):
        for kind, group in [('reference', 'repositories'), ('personal', 'projects')]:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                outside = root / 'outside'
                outside.mkdir()
                (root / group).symlink_to(outside, target_is_directory=True)
                with mock.patch.object(repos, 'ROOT', root), mock.patch.object(repos, 'git') as git:
                    with self.assertRaisesRegex(RuntimeError, 'Refusing symlink'):
                        repos.update({'name': 'example', 'kind': kind, 'branch': 'main'})
                git.assert_not_called()
                self.assertEqual(list(outside.iterdir()), [])

    def test_git_rechecks_ancestors_after_location_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            group = root / 'projects'
            group.mkdir()
            (group / 'example').mkdir()
            with mock.patch.object(repos, 'ROOT', root):
                path = repos.location({'name': 'example', 'kind': 'personal'})
                group.rename(root / 'saved')
                group.symlink_to(root / 'saved', target_is_directory=True)
                with mock.patch.object(repos.subprocess, 'run') as process:
                    with self.assertRaisesRegex(RuntimeError, 'Refusing symlink'):
                        repos.git('-C', path, 'status')
                process.assert_not_called()

    def test_dirty_checkout_is_skipped_without_running_pull(self):
        item = {"name": "reference", "kind": "reference", "branch": "main"}
        with tempfile.TemporaryDirectory() as tmp:
            checkout = Path(tmp)
            with mock.patch.object(repos, "location", return_value=checkout), \
                 mock.patch.object(repos, "checked", return_value=checkout), \
                 mock.patch.object(repos, "current", return_value="main"), \
                 mock.patch.object(repos, "clean", return_value=False), \
                 mock.patch.object(repos, "git") as git:
                with io.StringIO() as output, redirect_stdout(output):
                    repos.update(item)
                    self.assertIn("working tree has changes", output.getvalue())
            git.assert_not_called()

"""No-network tests for repository registry safety checks."""
import importlib.util
import io
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


SRC = Path(__file__).resolve().parents[1] / "scripts" / "repos.py"
spec = importlib.util.spec_from_file_location("offline_kit_repos", SRC)
repos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repos)


class RepositorySafetyTests(unittest.TestCase):
    def make_checkout(self, root, kind='reference'):
        checkout = root / ('repositories' if kind == 'reference' else 'projects') / 'example'
        checkout.mkdir(parents=True)
        url = 'https://github.com/example/example.git'

        def local_git(*args):
            env = {
                'PATH': os.defpath, 'GIT_CONFIG_GLOBAL': os.devnull,
                'GIT_CONFIG_NOSYSTEM': '1',
                'GIT_AUTHOR_NAME': 'Offline Kit Test', 'GIT_COMMITTER_NAME': 'Offline Kit Test',
                'GIT_AUTHOR_EMAIL': 'offline-kit@example.invalid',
                'GIT_COMMITTER_EMAIL': 'offline-kit@example.invalid',
            }
            return subprocess.run(
                ['git', *args], cwd=checkout, env=env, capture_output=True, text=True, check=True,
            )

        local_git('init', '--initial-branch=main', '--template=')
        local_git('remote', 'add', 'origin', url)
        (checkout / 'README.md').write_text('Local fixture\n')
        local_git('add', '--', 'README.md')
        local_git('commit', '-m', 'Add test fixture')
        return checkout, {'kind': kind, 'name': 'example', 'url': url}

    def test_status_reports_clean_and_modified_with_isolated_git_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkout, item = self.make_checkout(root)
            with mock.patch.object(repos, 'ROOT', root), mock.patch.dict(
                os.environ, {'GIT_DIR': str(root / 'unrelated'), 'GIT_CONFIG_COUNT': '1',
                             'GIT_CONFIG_KEY_0': 'core.bare', 'GIT_CONFIG_VALUE_0': 'true'},
            ):
                with io.StringIO() as output, redirect_stdout(output):
                    repos.status([item])
                    self.assertEqual(output.getvalue().strip(), 'reference example main CLEAN')
                (checkout / 'README.md').write_text('Updated fixture\n')
                with io.StringIO() as output, redirect_stdout(output):
                    repos.status([item])
                    self.assertEqual(output.getvalue().strip(), 'reference example main MODIFIED')

    def test_status_rejects_checkout_config_includes_and_work_tree_overrides(self):
        for setting in ('[include]\npath = unused.inc\n', '[core]\nworktree = somewhere-else\n'):
            with self.subTest(setting=setting), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                checkout, item = self.make_checkout(root)
                with (checkout / '.git' / 'config').open('a') as config:
                    config.write(setting)
                with mock.patch.object(repos, 'ROOT', root), mock.patch.object(repos, 'git') as git:
                    with io.StringIO() as output, redirect_stdout(output):
                        repos.status([item])
                        self.assertIn('Unsupported checkout Git configuration', output.getvalue())
                    git.assert_not_called()

    def test_checkout_rejects_a_different_push_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkout, item = self.make_checkout(root)
            with (checkout / '.git' / 'config').open('a') as config:
                config.write('[remote "origin"]\npushurl = https://github.com/example/other.git\n')
            with mock.patch.object(repos, 'ROOT', root):
                with self.assertRaisesRegex(RuntimeError, 'Git remote URL mismatch'):
                    repos.checked(item)

    def test_personal_project_can_stage_and_commit_with_an_explicit_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkout, item = self.make_checkout(root, 'personal')
            (checkout / 'README.md').write_text('Updated fixture\n')
            identity = {
                'GIT_AUTHOR_NAME': 'Offline Kit Test', 'GIT_COMMITTER_NAME': 'Offline Kit Test',
                'GIT_AUTHOR_EMAIL': 'offline-kit@example.invalid',
                'GIT_COMMITTER_EMAIL': 'offline-kit@example.invalid',
            }
            with mock.patch.object(repos, 'ROOT', root), mock.patch.dict(os.environ, identity):
                with io.StringIO() as output, redirect_stdout(output):
                    repos.write(item, SimpleNamespace(cmd='stage', file='README.md'))
                    repos.write(item, SimpleNamespace(cmd='commit', message='Update local fixture'))
                    self.assertIn('Update local fixture', output.getvalue())
                self.assertTrue(repos.clean(checkout))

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

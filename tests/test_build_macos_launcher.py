"""Development app staging cannot overwrite existing output or follow links."""
from pathlib import Path
import tempfile
import shutil
import tarfile
import unittest
from unittest import mock

from scripts.build_macos_launcher import ARCHIVE_SHA256, archive_app, copy_sources, validate_inputs, stage_samples, stage_ui


class LauncherBuildSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.source = self.base / 'source'
        self.source.mkdir()
        self.archive = self.base / 'runtime.tar.gz'
        self.archive.write_bytes(b'fixture')

    def test_reject_hash_mismatch_before_output_creation(self):
        output = self.base / 'output'
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            validate_inputs(self.source, self.archive, output)
        self.assertFalse(output.exists())

    def test_refuse_existing_output_and_checkout_overlap(self):
        existing = self.base / 'existing'
        existing.mkdir()
        sentinel = existing / 'keep'
        sentinel.write_text('untouched')
        with mock.patch('scripts.build_macos_launcher.digest', return_value=ARCHIVE_SHA256):
            for output in (existing, self.source / 'nested-output'):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    validate_inputs(self.source, self.archive, output)
        self.assertEqual(sentinel.read_text(), 'untouched')

    def test_reject_output_symlink_parent(self):
        real = self.base / 'real'
        real.mkdir()
        linked = self.base / 'linked'
        linked.symlink_to(real, target_is_directory=True)
        with mock.patch('scripts.build_macos_launcher.digest', return_value=ARCHIVE_SHA256), \
                self.assertRaisesRegex(ValueError, 'symlinks'):
            validate_inputs(self.source, self.archive, linked / 'new')
        self.assertFalse((real / 'new').exists())

    def test_stages_only_approved_source_files_without_caches(self):
        (self.source / 'module.py').write_text('VALUE = 1')
        (self.source / '.env').write_text('private')
        cache = self.source / '__pycache__'
        cache.mkdir()
        (cache / 'unexpected.py').write_text('excluded')
        out = self.base / 'staged'
        copy_sources(self.source, out, {'.py'})
        self.assertEqual([p.name for p in out.iterdir()], ['module.py'])

    def test_reject_source_link(self):
        (self.source / 'linked.py').symlink_to(self.base / 'outside.py')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            copy_sources(self.source, self.base / 'staged', {'.py'})

    def test_archive_preserves_signed_bytes_and_modes_with_neutral_owners(self):
        app = self.base / 'Offline Kit.app'
        executable = app / 'Contents/MacOS/Offline Kit'
        executable.parent.mkdir(parents=True)
        executable.write_bytes(b'unchanged signed fixture bytes')
        executable.chmod(0o755)
        (executable.parent / 'alias').symlink_to('Offline Kit')
        output = self.base / 'development.tar.gz'
        manual = Path("Contents/Resources/manual")
        (app / manual).mkdir(parents=True)
        (app / manual / "index.html").write_text("archive fixture")

        def check_extraction(command, *, check):
            extracted = Path(command[-1])
            self.assertTrue(check)
            self.assertNotEqual(extracted.resolve(), (app / manual).resolve())
            self.assertEqual((extracted / "index.html").read_text(), "archive fixture")
            self.assertFalse(output.exists())

        with mock.patch("scripts.build_macos_launcher.subprocess.run", side_effect=check_extraction) as gate:
            archive_app(app, output)
            gate.assert_called_once()
        with tarfile.open(output) as package:
            for member in package.getmembers():
                self.assertEqual((member.uid, member.gid, member.uname, member.gname, member.mtime),
                                 (0, 0, '', '', 0))
            member = package.getmember('Offline Kit.app/Contents/MacOS/Offline Kit')
            self.assertEqual(member.mode, 0o755)
            self.assertEqual(package.extractfile(member).read(), executable.read_bytes())
            self.assertEqual(package.getmember('Offline Kit.app/Contents/MacOS/alias').linkname, 'Offline Kit')
        before = output.read_bytes()
        with self.assertRaises(ValueError):
            archive_app(app, output)
        self.assertEqual(output.read_bytes(), before)

    def test_failed_manual_gate_leaves_no_archive_or_staging(self):
        app = self.base / 'Offline Kit.app'
        app.mkdir()
        before = set(self.base.iterdir())
        with mock.patch("scripts.build_macos_launcher.subprocess.run", side_effect=RuntimeError("failed check")):
            with self.assertRaisesRegex(RuntimeError, "failed check"):
                archive_app(app, self.base / "candidate.tar.gz")
        self.assertEqual(set(self.base.iterdir()), before)


if __name__ == '__main__':
    unittest.main()


class SampleAndUIStagingTests(unittest.TestCase):
    def test_isolated_ui_override_does_not_change_live_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / 'source'; live = source / 'frontend/dist'
            live.mkdir(parents=True); (live / 'index.html').write_text('live sentinel')
            candidate = root / 'isolated-ui'; candidate.mkdir()
            (candidate / 'index.html').write_text('candidate')
            resources = root / 'resources'; resources.mkdir()
            stage_ui(source, resources, candidate)
            self.assertEqual((resources / 'ui/index.html').read_text(), 'candidate')
            self.assertEqual((live / 'index.html').read_text(), 'live sentinel')

    def test_changed_sample_bytes_are_refused_before_copy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / 'source'
            samples = source / 'resources/sample-library'
            shutil.copytree(Path(__file__).resolve().parents[1] / 'resources/sample-library', samples)
            resources = root / 'resources'; resources.mkdir()
            (samples / 'welcome.md').write_text('tampered')
            with self.assertRaises(ValueError):
                stage_samples(source, resources)
            self.assertFalse((resources / 'samples').exists())

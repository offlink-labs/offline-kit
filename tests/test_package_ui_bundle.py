"""Release packaging failures must preserve the previous verified artifact."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/package_ui_bundle.py'


class UIBundlePackagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        spec = importlib.util.spec_from_file_location('fixture_ui_packager', SOURCE)
        self.pack = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.pack)
        self.pack.ROOT = self.root
        self.pack.DIST = self.root / 'frontend/dist'
        self.pack.LOCK = self.root / 'frontend/package-lock.json'
        self.pack.OUTPUT = self.root / 'staged/ui.tar.gz'
        self.pack.DIST.mkdir(parents=True)
        self.pack.OUTPUT.parent.mkdir()
        (self.pack.DIST / 'index.html').write_text('<html>synthetic offline UI</html>')
        packages = {}
        for name in self.pack.RUNTIME_PACKAGES:
            directory = self.root / 'frontend/node_modules' / name
            directory.mkdir(parents=True)
            (directory / 'LICENSE').write_text('MIT synthetic fixture notice')
            packages['node_modules/' + name] = {'version': '1.0.0', 'license': 'MIT'}
        self.pack.LOCK.write_text(json.dumps({'packages': packages}))
        self.pack.OUTPUT.write_bytes(b'previous verified archive')

    def package(self):
        def fixture_manual(target):
            target.mkdir()
            (target / 'index.html').write_text('fixture manual')

        with mock.patch.object(self.pack, 'build_manual', side_effect=fixture_manual), \
                mock.patch.object(self.pack, 'verify_archive'), contextlib.redirect_stdout(io.StringIO()):
            self.pack.main()

    def test_missing_notice_preserves_existing_artifact(self):
        (self.root / 'frontend/node_modules/react/LICENSE').unlink()
        with self.assertRaises(SystemExit):
            self.package()
        self.assertEqual(self.pack.OUTPUT.read_bytes(), b'previous verified archive')
        self.assertEqual(list(self.pack.OUTPUT.parent.iterdir()), [self.pack.OUTPUT])

    def test_archive_failure_preserves_existing_artifact_and_cleans_staging(self):
        with mock.patch.object(self.pack, '_add_bytes', side_effect=OSError('fixture full disk')):
            with self.assertRaises(OSError):
                self.package()
        self.assertEqual(self.pack.OUTPUT.read_bytes(), b'previous verified archive')
        self.assertEqual(list(self.pack.OUTPUT.parent.iterdir()), [self.pack.OUTPUT])

    def test_success_is_deterministic_and_includes_runtime_notices(self):
        self.package()
        first = self.pack.OUTPUT.read_bytes()
        self.package()
        self.assertEqual(first, self.pack.OUTPUT.read_bytes())
        with tarfile.open(self.pack.OUTPUT) as archive:
            self.assertIn('ui/index.html', archive.getnames())
            self.assertIn('manual/index.html', archive.getnames())
            notices = archive.extractfile('THIRD_PARTY_NOTICES.txt').read().decode()
        for name in self.pack.RUNTIME_PACKAGES:
            self.assertIn(name + ' 1.0.0 (MIT)', notices)


if __name__ == '__main__':
    unittest.main()

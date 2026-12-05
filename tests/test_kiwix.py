"""No-network tests for the local Kiwix reader helper."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock


SRC = Path(__file__).resolve().parents[1] / "scripts" / "kiwix.py"
spec = importlib.util.spec_from_file_location("offline_kit_kiwix", SRC)
kiwix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kiwix)


class KiwixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "config").mkdir()
        (self.root / "config" / "library-packs.json").write_text(json.dumps({
            "schema_version": 2,
            "packs": [{"id": "reference", "description": "fixture"}],
            "sources": [{"id": "fixture-zim", "pack": "reference", "connector": "kiwix_zim",
                         "source_url": "https://example.invalid/fixture.zim", "destination": "knowledge/fixture.zim",
                         "format": "zim", "edition": "2026-10", "max_bytes": 1000,
                         "refresh_days": 90, "license": "fixture", "index_policy": "kiwix_native"}],
        }))
        self.old_root, self.old_manifest, self.old_paths = kiwix.ROOT, kiwix.MANIFEST, kiwix.APP_PATHS
        kiwix.ROOT = self.root
        kiwix.MANIFEST = self.root / "config" / "library-packs.json"
        kiwix.APP_PATHS = (self.root / "Applications" / "Kiwix.app",)
        self.home_patch = mock.patch.object(Path, 'home', return_value=self.root / 'fixture home')
        self.home_patch.start()

    def tearDown(self):
        kiwix.ROOT, kiwix.MANIFEST, kiwix.APP_PATHS = self.old_root, self.old_manifest, self.old_paths
        self.home_patch.stop()
        self.tmp.cleanup()

    def test_status_is_local_and_reports_missing_reader_and_zim(self):
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(kiwix.status("fixture-zim"), 1)
            text = output.getvalue()
        self.assertIn("EDITION: 2026-10", text)
        self.assertIn("ZIM STATUS: missing", text)
        self.assertIn("KIWIX READER: not found", text)

    def test_open_uses_only_the_verified_local_app_and_zim(self):
        app = kiwix.APP_PATHS[0]
        app.mkdir(parents=True)
        zim = self.root / "knowledge" / "fixture.zim"
        zim.parent.mkdir()
        zim.write_bytes(b"fixture")
        with mock.patch.object(kiwix.subprocess, "run") as run:
            self.assertEqual(kiwix.open_zim("fixture-zim"), 0)
        self.assertEqual(run.call_args.args[0], ["open", "-a", str(app), str(zim.resolve())])

    def test_open_refuses_to_launch_when_local_zim_is_missing(self):
        with mock.patch.object(kiwix.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "ZIM is missing"):
                kiwix.open_zim("fixture-zim")
        run.assert_not_called()

    def test_discovers_current_user_reader_before_system_installation(self):
        system_app = kiwix.APP_PATHS[0]
        system_app.mkdir(parents=True)
        for user in ('First User', 'Second User'):
            home = self.root / user
            user_app = home / 'Applications/Kiwix.app'
            user_app.mkdir(parents=True)
            with mock.patch.object(Path, 'home', return_value=home):
                self.assertEqual(kiwix.installed_app(), user_app)
                user_app.rmdir()
                self.assertEqual(kiwix.installed_app(), system_app)

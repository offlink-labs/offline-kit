"""No-network tests for content pack planning and safeguards.

Run with: python3 -m unittest discover -s tests -v
"""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "scripts" / "content.py"
spec = importlib.util.spec_from_file_location("offline_kit_content", SRC)
content = importlib.util.module_from_spec(spec)
spec.loader.exec_module(content)


class ContentPackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "config").mkdir()
        self.manifest = {
            "schema_version": 1,
            "packs": [
                {"id": "programming", "description": "Python", "files": [
                    {"id": "py-docs", "max_mb": 30, "estimated_mb": 12,
                     "path": "knowledge/programming/docs.zip",
                     "url": "https://example.invalid/docs.zip", "license": "fixture",
                     "format": "zip"}]},
                {"id": "medical", "description": "Medical", "files": []},
                {"id": "survival", "description": "Survival", "files": []},
                {"id": "books-classics", "description": "Books", "files": []},
            ]
        }
        (self.root / "config/library-packs.json").write_text(json.dumps(self.manifest))
        self._root = content.ROOT
        self._manifest = content.MANIFEST
        content.ROOT = self.root
        content.MANIFEST = self.root / "config/library-packs.json"

    def tearDown(self):
        content.ROOT, content.MANIFEST = self._root, self._manifest
        self.tmp.cleanup()

    def invoke(self, *args):
        with mock.patch("sys.argv", ["content.py", *args]), io.StringIO() as output:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                code = content.main()
            return code, output.getvalue()

    def test_plan_is_offline_and_read_only(self):
        with mock.patch.object(content.subprocess, "run", side_effect=AssertionError("network attempted")):
            code, result = self.invoke("plan", "--profile", "starter")
        self.assertEqual(code, 0)
        self.assertIn("Approx. first-run transfer", result)
        self.assertFalse((self.root / "knowledge").exists())

    def test_install_respects_budget_before_subprocess(self):
        with mock.patch.object(content.subprocess, "run") as call:
            code, output = self.invoke("install", "--pack", "programming", "--max-gb", "0.01")
        self.assertEqual(code, 2)
        call.assert_not_called()
        self.assertIn("Refusing", output)

    def test_install_invokes_existing_downloader(self):
        with mock.patch.object(content.subprocess, "run") as call:
            call.return_value.returncode = 0
            code, _ = self.invoke("install", "--pack", "programming")
        self.assertEqual(code, 0)
        self.assertIn("--pack", call.call_args.args[0])
        self.assertIn("programming", call.call_args.args[0])

    def test_kiwix_opt_in_is_forwarded_only_when_requested(self):
        self.manifest["packs"].append({"id": "kiwix", "description": "fixture", "files": [{
            "id": "fixture-zim", "max_mb": 1, "estimated_mb": 1,
            "path": "knowledge/kiwix/fixture.zim", "url": "https://example.invalid/fixture.zim",
            "license": "fixture", "format": "zim",
        }]})
        content.MANIFEST.write_text(json.dumps(self.manifest))
        with mock.patch.object(content.subprocess, "run") as call:
            call.return_value.returncode = 0
            code, _ = self.invoke("install", "--pack", "kiwix", "--enable-kiwix-download")
        self.assertEqual(code, 0)
        self.assertIn("--enable-kiwix-download", call.call_args.args[0])

    def test_plan_shows_edition_and_medical_notice(self):
        self.manifest["packs"][1]["files"] = [{
            "id": "medical-guide", "max_mb": 2, "estimated_mb": 1,
            "path": "knowledge/medical/guide.pdf", "url": "https://example.invalid/guide.pdf",
            "license": "fixture", "format": "pdf", "version": "2018",
            "notice": "Verify publication date before use.",
        }]
        content.MANIFEST.write_text(json.dumps(self.manifest))
        code, output = self.invoke("plan", "--pack", "medical")
        self.assertEqual(code, 0)
        self.assertIn("edition 2018", output)
        self.assertIn("WARNING: Verify publication date before use.", output)

    def test_manual_pack_is_reported_without_download(self):
        self.manifest["packs"].append({
            "id": "wikipedia", "description": "Kiwix", "files": [],
            "manual_url": "https://library.kiwix.org/"
        })
        content.MANIFEST.write_text(json.dumps(self.manifest))
        with mock.patch.object(content.subprocess, "run") as call:
            code, text = self.invoke("plan", "--pack", "wikipedia")
        self.assertEqual(code, 0)
        self.assertIn("MANUAL wikipedia", text)
        call.assert_not_called()

    def test_status_delegates_without_a_transfer_budget(self):
        with mock.patch.object(content.subprocess, "run") as call:
            call.return_value.returncode = 0
            code, _ = self.invoke("status", "--pack", "programming")
        self.assertEqual(code, 0)
        args = call.call_args.args[0]
        self.assertIn("status", args)
        self.assertNotIn("--max-bytes", args)


if __name__ == "__main__":
    unittest.main()

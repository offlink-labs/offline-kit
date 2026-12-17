"""Check source rewriting in both editions before building the handbook."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class HandbookSourceTests(unittest.TestCase):
    def test_required_inputs_and_guidance_in_both_editions(self):
        for edition in ("website", "volume"):
            with self.subTest(edition=edition), tempfile.TemporaryDirectory() as tmp:
                content, public = Path(tmp) / "content", Path(tmp) / "public"
                env = {**os.environ, "DOCS_EDITION": edition,
                       "DOCS_CONTENT_DIR": str(content), "DOCS_PUBLIC_DIR": str(public)}
                subprocess.run([sys.executable, str(ROOT / "docs/site/prepare.py")], env=env, check=True)
                required = json.loads((ROOT / "docs/manual/required-attachments.json").read_text())
                for slug, names in required.items():
                    text = (content / f"{slug}.md").read_text()
                    for name in names:
                        self.assertIn(f"](/docs/references/{name})", text)
                for name in (ROOT / "docs/manual/reference-files.txt").read_text().splitlines():
                    self.assertEqual(hashlib.sha256((public / "references" / name).read_bytes()).digest(),
                                     hashlib.sha256((ROOT / name).read_bytes()).digest(), name)
                search = (content / "search-coverage.md").read_text()
                for phrase in ("## Search the web", "sends the entered query to Google", "internet access"):
                    self.assertIn(phrase, search)
                self.assertIn("/docs/search-coverage/#search-the-web", (content / "privacy.md").read_text())
                chat = (content / "local-chat.md").read_text()
                for phrase in ("quantization", "swap growth", "Repeat while disconnected", "rag.default_model", "make ask MODEL=your-installed-tag"):
                    self.assertIn(phrase, chat)
                self.assertIn("/docs/local-chat/#optional-semantic-search", (content / "local-models.md").read_text())
                self.assertIn("repository-only:", (content / "technical-record.md").read_text())


if __name__ == "__main__":
    unittest.main()

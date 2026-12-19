"""Exercise query matching through the index and final passage filter."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ai
import index


class OfflineQuestionForms(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        docs = root / "knowledge"
        docs.mkdir()
        for name, text in {
            "storage": "The depot keeps the survey maps in cabinet Birch.",
            "move": "The print shop moved to River Road in 2021.",
            "colour": "The pier lamp flashes amber during storms.",
            "noise": "The clock flashes during storms. It has no markings.",
            "subject": "The red light flashes during storms.",
            "paint": "The bell flashes at dawn. The gate is red.",
            "other": "The museum keeps the charts. The cabinet is empty.",
            "music": "The radio plays blues.",
            "split": "The vault keeps the plans.\n\nA cabinet is empty.",
        }.items():
            (docs / (name + ".txt")).write_text(text)
        index.scan(root=root)
        self.enterContext(patch.object(ai, "DB", root / "index/catalog.sqlite"))
        self.enterContext(patch.object(ai, "lexical_alternatives", return_value={}))

    def test_support(self):
        for q, name in [
            ("Which cabinet holds the depot survey maps?", "storage"),
            ("Where did the print shop move in 2021?", "move"),
            ("What colour does the pier lamp flash during storms?", "colour"),
        ]:
            with self.subTest(q=q):
                rows = ai.fts_retrieve(q)
                passages = ai.context_passages(rows, q, 1000)
                self.assertEqual([p["path"] for p in passages], [f"knowledge/{name}.txt"])
                self.assertTrue(passages[0]["source_sha256"])
                self.assertEqual(ai.fts_retrieve(q, file_paths=["knowledge/noise.txt"]), [])

    def test_substitutions_require_local_support(self):
        for q in [
            "What color does the bell flash at dawn?",
            "Which cabinet holds the museum charts?",
            "What color does the radio play?",
        ]:
            with self.subTest(q=q):
                self.assertEqual(ai.fts_retrieve(q), [])

    def test_missing_or_wrong_scope(self):
        for q in [
            "Where did the print shop move in 2022?",
            "What color does the red light flash during storms?",
            "What color does the clock flash during storms?",
            "What color does the pier lamp flash during snow?",
            "Which cabinet holds the vault plans?",
            "Which cabinet never holds the depot survey maps?",
            "Which cabinet holds the depot survey maps today?",
            "Who holds the depot survey maps?",
        ]:
            with self.subTest(q=q):
                self.assertEqual(ai.fts_retrieve(q), [])

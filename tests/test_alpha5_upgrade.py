import json
from pathlib import Path
import tempfile
import unittest

from scripts.upgrade_alpha4 import ADDITIONS, checked, SOURCE


class UpgradeTests(unittest.TestCase):
    def test_baseline(self):
        old = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
        self.assertIn('scripts/library.py', old)
        self.assertIn('scripts/ai.py', old)
        self.assertIn('THIRD_PARTY_NOTICES.md', old)
        self.assertIn('docs/releases/v0.1.0-alpha.6-rc.1.md', ADDITIONS)
        self.assertFalse(set(old).intersection(ADDITIONS))
        for name in ADDITIONS:
            self.assertTrue(checked(SOURCE, name).is_file())
        for name, fingerprint in old.items():
            self.assertRegex(fingerprint, r'^[a-f0-9]{64}$')
            self.assertTrue(checked(SOURCE, name).is_file())

    def test_links_and_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root/'alias').symlink_to(root.parent)
            with self.assertRaises(ValueError):
                checked(root, 'alias/config.json')
            with self.assertRaises(ValueError):
                checked(root, '../file')

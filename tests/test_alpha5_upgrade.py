import json
from pathlib import Path
import tempfile
import unittest

from scripts.upgrade_alpha4 import checked, SOURCE


class UpgradeTests(unittest.TestCase):
    def test_baseline(self):
        old = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
        self.assertIn('scripts/library.py', old)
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

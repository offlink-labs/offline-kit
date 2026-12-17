"""Packaged source must contain the same handbook inputs as both editions."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import package_setup_bundle as package


class PackageHandbookTests(unittest.TestCase):
    def test_current_pages_and_attachments_are_release_inputs(self):
        inputs = package.handbook_inputs(package.ROOT)
        for name in ('docs/RELEASE_STATUS.md', 'docs/reference/UPDATE_COMPATIBILITY.md',
                     'docs/manual/required-attachments.json', 'tests/test_upgrade_failures.py',
                     'TECHNICAL_GUIDE.reference.md'):
            self.assertIn(name, inputs)

    def test_missing_and_escaping_inputs_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / 'docs/site').mkdir(parents=True)
            (root / 'docs/manual').mkdir()
            (root / 'docs/manual/required-attachments.json').write_text('{}')
            (root / 'docs/manual/reference-files.txt').write_text('')
            source = root / 'docs/site/prepare.py'
            source.write_text("PAGES = {'missing.md': ('missing', 'Missing')}\n")
            with self.assertRaisesRegex(ValueError, 'Missing or unsafe'):
                package.handbook_inputs(root)
            source.write_text("PAGES = {'../escape.md': ('escape', 'Escape')}\n")
            with self.assertRaisesRegex(ValueError, 'Missing or unsafe'):
                package.handbook_inputs(root)

    def test_linked_input_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / 'docs/site').mkdir(parents=True)
            (root / 'docs/manual').mkdir()
            (root / 'docs/manual/required-attachments.json').write_text('{}')
            (root / 'docs/manual/reference-files.txt').write_text('alias.md\n')
            (root / 'docs/site/prepare.py').write_text('PAGES = {}\n')
            (root / 'original.md').write_text('source')
            (root / 'alias.md').symlink_to(root / 'original.md')
            with self.assertRaisesRegex(ValueError, 'Missing or unsafe'):
                package.handbook_inputs(root)

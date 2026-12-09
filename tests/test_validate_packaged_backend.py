"""Resource staging must not follow source links or copy mutable caches."""
from pathlib import Path
import tempfile
import unittest

from scripts.validate_packaged_backend import copy_sources, inventory


class PackagedResourceStagingTests(unittest.TestCase):
    def test_copy_only_requested_source_types(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            (source / 'module.py').write_text('VALUE = 1\n')
            (source / 'private.env').write_text('do not copy')
            (source / 'module.pyc').write_bytes(b'cache')
            copy_sources(source, root / 'staged', {'.py'})
            self.assertEqual(set(inventory(root / 'staged')), {'module.py'})

    def test_reject_symlinked_source_root_and_entry(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            source.mkdir()
            (root / 'linked').symlink_to(source, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'root is a symlink'):
                copy_sources(root / 'linked', root / 'staged', {'.py'})
            (source / 'escape.py').symlink_to(root / 'outside.py')
            with self.assertRaisesRegex(ValueError, 'contains a symlink'):
                copy_sources(source, root / 'staged', {'.py'})


if __name__ == '__main__':
    unittest.main()

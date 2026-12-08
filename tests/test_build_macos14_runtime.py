"""The candidate builder must never overwrite an existing runtime."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.build_macos14_runtime import build


class CandidateBuildSafetyTests(unittest.TestCase):
    def test_bad_source_fails_before_creating_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / 'bad.tar.gz'
            source.write_bytes(b'not the pinned source')
            with patch('scripts.build_macos14_runtime.platform.system', return_value='Darwin'), \
                 patch('scripts.build_macos14_runtime.platform.machine', return_value='arm64'):
                with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                    build(source, source, base / 'output', 1)
            self.assertFalse((base / 'output').exists())

    def test_existing_output_is_not_cleaned_or_modified(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            output = base / 'existing-runtime'
            output.mkdir()
            sentinel = output / 'keep'
            sentinel.write_bytes(b'untouched')
            with patch('scripts.build_macos14_runtime.platform.system', return_value='Darwin'), \
                 patch('scripts.build_macos14_runtime.platform.machine', return_value='arm64'), \
                 patch('scripts.build_macos14_runtime.verified_source'):
                with self.assertRaises(FileExistsError):
                    build(base / 'python', base / 'openssl', output, 1)
            self.assertEqual(sentinel.read_bytes(), b'untouched')
            self.assertEqual(list(output.iterdir()), [sentinel])


if __name__ == '__main__':
    unittest.main()

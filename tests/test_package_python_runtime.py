"""Archive safety checks against disposable runtime directories."""

import hashlib
from pathlib import Path
import tempfile
import unittest

from scripts.package_python_runtime import package


class RuntimePackageTests(unittest.TestCase):
    def test_deterministic_archive_and_escaping_link_preserves_prior_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            runtime = root / "runtime"
            (runtime / "bin").mkdir(parents=True)
            (runtime / "bin/python3").write_bytes(b"fixture")
            archive = root / "runtime.tar.gz"

            package(runtime, archive, "runtime")
            first = hashlib.sha256(archive.read_bytes()).digest()
            package(runtime, archive, "runtime")
            self.assertEqual(hashlib.sha256(archive.read_bytes()).digest(), first)

            (runtime / "bin/escape").symlink_to("../../outside")
            with self.assertRaisesRegex(ValueError, "link escapes runtime prefix"):
                package(runtime, archive, "runtime")
            self.assertEqual(hashlib.sha256(archive.read_bytes()).digest(), first)


if __name__ == "__main__":
    unittest.main()

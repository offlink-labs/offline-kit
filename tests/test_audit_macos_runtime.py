"""Meaningful rejection cases for the runtime feasibility audit."""
from pathlib import Path
import tempfile
import unittest

from scripts.audit_macos_runtime import external_path, parse_load_commands, validate_tree, version


class RuntimeAuditTests(unittest.TestCase):
    def test_build_target_and_load_dependencies_not_install_id(self):
        minimums, deps, rpaths = parse_load_commands('''Load command 0
 cmd LC_BUILD_VERSION
 platform 1
 minos 26.0
 sdk 26.4
Load command 1
 cmd LC_ID_DYLIB
 name /build/libself.dylib (offset 24)
Load command 2
 cmd LC_LOAD_DYLIB
 name @rpath/libintl.8.dylib (offset 24)
Load command 3
 cmd LC_RPATH
 path /opt/homebrew/lib (offset 12)
''')
        self.assertEqual(minimums, ['26.0'])
        self.assertEqual(deps, ['@rpath/libintl.8.dylib'])
        self.assertTrue(external_path(rpaths[0]))
        self.assertGreater(version(minimums[0]), version('14.0'))

    def test_legacy_minimum_weak_dependency_and_system_allowlist(self):
        minimums, deps, _ = parse_load_commands('''Load command 0
 cmd LC_VERSION_MIN_MACOSX
 version 11.0
 sdk 14.0
Load command 1
 cmd LC_LOAD_WEAK_DYLIB
 name /Library/Frameworks/Python.framework/Python (offset 24)
''')
        self.assertEqual(minimums, ['11.0'])
        self.assertTrue(external_path(deps[0]))
        self.assertFalse(external_path('/usr/lib/libSystem.B.dylib'))
        self.assertTrue(external_path('/usr/lib-malicious/file'))
        self.assertEqual(version('14'), version('14.0.0'))

    def test_reject_escape_and_dangling_links_allow_internal_links(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'runtime'
            root.mkdir()
            (root / 'file').write_text('fixture')
            (root / 'inside').symlink_to('file')
            validate_tree(root)
            (root / 'outside').symlink_to('..')
            with self.assertRaisesRegex(ValueError, 'escaping'):
                validate_tree(root)
            (root / 'outside').unlink()
            (root / 'dangling').symlink_to('missing')
            with self.assertRaises(FileNotFoundError):
                validate_tree(root)


if __name__ == '__main__':
    unittest.main()

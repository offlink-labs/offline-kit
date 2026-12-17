"""Creation must not publish a backup that its own reader refuses to open."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import recovery


class ManifestLimitTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / 'source'
        self.root.mkdir()
        self.source = self.root / 'projects' / ('測試' * 12) / 'note.txt'
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b'synthetic preserved content')
        self.guard = recovery.MountGuard(self.root, require_mount=False)

    def create(self, output, scope):
        return recovery.create(self.root, output, self.guard, scope=scope)

    def test_exact_byte_limit_round_trips_in_both_scopes(self):
        for scope in ('metadata', 'workspace'):
            with self.subTest(scope=scope):
                baseline = self.base / (scope + '-baseline')
                self.create(baseline, scope)
                raw = (baseline / 'manifest.json').read_bytes()
                self.assertIn(b'\\u6e2c', raw)  # Escaped names count toward the byte limit.
                output = self.base / (scope + '-exact')
                target = self.base / (scope + '-restored')
                with patch.object(recovery, 'MAX_MANIFEST_BYTES', len(raw)):
                    self.assertEqual(self.create(output, scope), 1)
                    self.assertEqual((output / 'manifest.json').read_bytes(), raw)
                    self.assertEqual(len(recovery.verify(output)), 1)
                    self.assertEqual(recovery.restore(output, target, self.guard,
                                                      acknowledge_private_data=True), 1)
                self.assertEqual((target / self.source.relative_to(self.root)).read_bytes(), self.source.read_bytes())

    def test_one_byte_over_limit_rejects_before_copy_or_staging(self):
        for scope in ('metadata', 'workspace'):
            with self.subTest(scope=scope):
                baseline = self.base / (scope + '-baseline')
                self.create(baseline, scope)
                limit = (baseline / 'manifest.json').stat().st_size - 1
                output = self.base / (scope + '-rejected')
                before = self.source.read_bytes(), self.source.stat().st_mtime_ns, set(self.base.iterdir())
                with patch.object(recovery, 'MAX_MANIFEST_BYTES', limit), \
                     patch.object(recovery, '_copy_file') as copying, \
                     patch.object(recovery, '_stage') as staging, \
                     patch.object(recovery, '_publish') as publishing:
                    with self.assertRaisesRegex(recovery.RecoveryError, 'manifest is too large'):
                        self.create(output, scope)
                    copying.assert_not_called()
                    staging.assert_not_called()
                    publishing.assert_not_called()
                self.assertFalse(output.exists())
                self.assertEqual(before, (self.source.read_bytes(), self.source.stat().st_mtime_ns, set(self.base.iterdir())))
                target = self.base / (scope + '-refused-restore')
                with patch.object(recovery, 'MAX_MANIFEST_BYTES', limit):
                    with self.assertRaisesRegex(recovery.RecoveryError, 'manifest is too large'):
                        recovery.verify(baseline)
                    with self.assertRaisesRegex(recovery.RecoveryError, 'manifest is too large'):
                        recovery.restore(baseline, target, self.guard, acknowledge_private_data=True)
                self.assertFalse(target.exists())

    def test_reader_rejects_growth_after_initial_size_check(self):
        output = self.base / 'growing'
        self.create(output, 'metadata')
        manifest = output / 'manifest.json'
        limit = manifest.stat().st_size
        original = recovery.os.fdopen
        def grow_then_open(fd, *args, **kwargs):
            with manifest.open('ab') as growing:
                growing.write(b' ' * 128)
            return original(fd, *args, **kwargs)
        with patch.object(recovery, 'MAX_MANIFEST_BYTES', limit), \
             patch.object(recovery.os, 'fdopen', side_effect=grow_then_open):
            with self.assertRaisesRegex(recovery.RecoveryError, 'manifest is too large'):
                recovery.verify(output)

    def test_final_manifest_is_bounded_even_if_copy_metadata_changes(self):
        output = self.base / 'rejected'
        original = recovery._copy_file
        def expanded_entry(*args, **kwargs):
            row = original(*args, **kwargs)
            row['unexpected_metadata'] = 'x' * 4096
            return row
        before = set(self.base.iterdir()), self.source.read_bytes()
        with patch.object(recovery, 'MAX_MANIFEST_BYTES', 2048), \
             patch.object(recovery, '_copy_file', side_effect=expanded_entry), \
             patch.object(recovery, '_publish') as publishing:
            with self.assertRaisesRegex(recovery.RecoveryError, 'manifest is too large'):
                self.create(output, 'workspace')
            publishing.assert_not_called()
        self.assertEqual(before, (set(self.base.iterdir()), self.source.read_bytes()))
        self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()

"""Small synthetic rehearsals only; the 20 GiB mode is explicit and never in CI."""
from pathlib import Path
import shutil
import socket
import tempfile
import unittest
from unittest import mock

from scripts import rehearse_workspace_recovery as rehearsal


class WorkspaceRehearsalTests(unittest.TestCase):
    def test_disposable_roundtrip_is_offline_and_cleans_only_its_own_child(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sentinel = root / 'unrelated.txt'
            sentinel.write_bytes(b'keep this synthetic neighbor')
            with mock.patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden')):
                report = rehearsal.rehearse(root, documents=12, asset_bytes=16384)
            self.assertEqual(report['result'], 'passed')
            self.assertTrue(report['fixture_removed'])
            self.assertTrue(report['source_path_unavailable_during_restore'])
            self.assertFalse(report['physical_separate_drive_acceptance'])
            self.assertEqual(len(set(report['inventory_sha256'].values())), 1)
            self.assertEqual(report['source']['logical_bytes'], report['backup_estimate_bytes'])
            self.assertEqual(report['source']['logical_bytes'], report['output']['logical_bytes'])
            self.assertEqual(report['source']['files'], report['output']['files'])
            self.assertTrue(report['asset_nonsparse'])
            self.assertGreaterEqual(report['asset_allocated_bytes'], report['asset_bytes'])
            self.assertTrue(all(report['rejected_backups'].values()))
            self.assertEqual(list(root.iterdir()), [sentinel])
            self.assertEqual(sentinel.read_bytes(), b'keep this synthetic neighbor')

    def test_low_space_rejects_before_creating_any_child(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with mock.patch.object(rehearsal.shutil, 'disk_usage',
                    return_value=shutil._ntuple_diskusage(1024, 1024, 0)):
                with self.assertRaisesRegex(ValueError, 'no fixture was created'):
                    rehearsal.rehearse(root)
            self.assertEqual(list(root.iterdir()), [])

    def test_failure_removes_only_the_disposable_child(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with mock.patch.object(rehearsal.recovery, 'create', side_effect=OSError('fixture full disk')):
                with self.assertRaises(OSError):
                    rehearsal.rehearse(root, documents=1, asset_bytes=1)
            self.assertEqual(list(root.iterdir()), [])

    def test_fixture_arguments_are_bounded(self):
        with tempfile.TemporaryDirectory() as temporary:
            for arguments in ({'documents':0}, {'documents':True}, {'documents':10001},
                              {'asset_bytes':0}, {'asset_bytes':True}, {'asset_bytes':20*1024**3+1}):
                with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                    rehearsal.rehearse(Path(temporary), **arguments)
            self.assertEqual(list(Path(temporary).iterdir()), [])


if __name__ == '__main__':
    unittest.main()

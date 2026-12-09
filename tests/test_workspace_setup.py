"""Native setup tests use disposable folders, never the live SSD workspace."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.workspace_setup import WorkspaceSetup, SetupError, inspect_volume, _initial_claim
from scripts.storage import path_identity, identity_token


class WorkspaceSetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.parent = self.base / 'External SSD é'
        self.parent.mkdir()
        self.resources = self.base / 'resources'
        self.resources.mkdir()
        self.events = []
        self.volume = {'filesystem':'apfs','external':True,'volume_uuid':'FIXTURE-VOLUME','mount':str(self.parent)}
        self.engine = WorkspaceSetup(self.resources, volume_inspector=lambda path:dict(self.volume),
                                     require_mount=False, progress=lambda phase,message:self.events.append(phase))

    def create(self, name='My Kit'):
        plan = self.engine.inspect({'path':str(self.parent)})
        return self.engine.create({'parent':plan['path'],'name':name,'expected_parent_identity':plan['parent_identity']})

    def request(self, result):
        return {'path':result['workspace'], 'expected_workspace_identity':result['workspace_identity'],
                'expected_kit_id':result['kit_id'],'expected_volume_uuid':result['volume_uuid']}

    def test_large_catalog_reports_limit_and_preserves_workspace(self):
        result = self.create()
        path = Path(result['workspace'])
        before = {str(p.relative_to(path)):p.read_bytes() for p in path.rglob('*') if p.is_file()}
        with mock.patch('offline_kit.sqlite_snapshot.MAX_SNAPSHOT_BYTES', 1):
            with self.assertRaises(SetupError) as raised:
                self.engine.open(self.request(result))
        self.assertEqual(raised.exception.code, 'catalog_too_large')
        self.assertIn('64 MiB', str(raised.exception))
        self.assertEqual(before, {str(p.relative_to(path)):p.read_bytes() for p in path.rglob('*') if p.is_file()})

    def test_create_open_resume_and_empty_catalog(self):
        before = list(self.parent.iterdir())
        plan = self.engine.inspect({'path':str(self.parent)})
        self.assertEqual(list(self.parent.iterdir()), before)
        self.assertGreater(plan['free_bytes'], plan['required_bytes'])
        result = self.create()
        self.assertEqual(result['state'], 'ready')
        self.assertFalse(result['sample_library_installed'])
        root = Path(result['workspace'])
        self.assertTrue((root / 'index/catalog.sqlite').is_file())
        self.assertEqual(list((root / 'knowledge').iterdir()), [])
        self.assertEqual(self.engine.open(self.request(result)), result)
        self.assertEqual(self.engine.resume(self.request(result)), result)
        self.assertEqual(self.events, ['prepare','catalog','verify'])
        self.assertFalse((self.resources / 'index').exists())

    def test_collision_preserves_foreign_folder_and_files(self):
        foreign = self.parent / 'My Kit'
        foreign.mkdir()
        (foreign / 'important').write_text('preserve')
        with self.assertRaises(SetupError) as error:
            self.create()
        self.assertEqual(error.exception.code, 'folder_exists')
        self.assertEqual((foreign / 'important').read_text(), 'preserve')
        self.assertEqual(sorted(p.name for p in foreign.iterdir()), ['important'])

    def test_wrong_parent_identity_and_invalid_names_write_nothing(self):
        plan = self.engine.inspect({'path':str(self.parent)})
        with self.assertRaises(SetupError):
            self.engine.create({'parent':plan['path'],'name':'Kit','expected_parent_identity':'wrong'})
        for name in ('../escape','/absolute','.hidden','a/b','a\\b','bad:folder',''):
            with self.subTest(name=name), self.assertRaises(SetupError):
                self.engine.create({'parent':plan['path'],'name':name,'expected_parent_identity':plan['parent_identity']})
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_interruption_is_resumable_without_duplicate_identity(self):
        def interrupt(phase, message):
            if phase == 'catalog':
                raise InterruptedError('fixture interruption')
        self.engine.progress = interrupt
        with self.assertRaises(InterruptedError):
            self.create()
        root = self.parent / 'My Kit'
        original = json.loads((root / 'kit.json').read_text())
        opened = self.engine.open({'path':str(root)})
        self.assertEqual(opened['state'], 'incomplete')
        self.engine.progress = lambda *args:None
        result = self.engine.resume(self.request(opened))
        self.assertEqual(result['kit_id'], original['kit_id'])
        self.assertEqual(result['state'], 'ready')

    def test_unknown_and_future_kits_are_not_modified(self):
        unknown = self.parent / 'Unknown'
        unknown.mkdir()
        with self.assertRaises(SetupError) as error:
            self.engine.open({'path':str(unknown)})
        self.assertEqual(error.exception.code, 'unrecognized_kit')
        result = self.create()
        file = Path(result['workspace']) / 'kit.json'
        data = json.loads(file.read_text());data['format_version'] = 99
        file.write_text(json.dumps(data))
        before = file.read_bytes()
        with self.assertRaises(SetupError) as error:
            self.engine.resume(self.request(result))
        self.assertEqual(error.exception.code, 'incompatible_kit')
        self.assertEqual(file.read_bytes(), before)
        data['format_version'] = True
        file.write_text(json.dumps(data))
        with self.assertRaises(SetupError) as error:
            self.engine.open({'path':result['workspace']})
        self.assertEqual(error.exception.code, 'incompatible_kit')

    def test_production_inspection_rejects_disagreeing_volume_identity(self):
        self.engine.require_mount = True
        with mock.patch('offline_kit.workspace_setup.WorkspaceGuard'), \
             mock.patch('offline_kit.workspace_setup.path_identity', return_value=(1,2,b'0'*16)):
            with self.assertRaises(SetupError) as error:
                self.engine.inspect({'path':str(self.parent)})
        self.assertEqual(error.exception.code, 'drive_changed')

    def test_initial_claim_defers_normal_cancellation(self):
        seen = []
        previous = signal.signal(signal.SIGTERM, lambda number, frame:seen.append(number))
        try:
            with _initial_claim():
                os.kill(os.getpid(), signal.SIGTERM)
                self.assertEqual(seen, [])
            self.assertEqual(seen, [signal.SIGTERM])
        finally:
            signal.signal(signal.SIGTERM, previous)

    def test_wrong_volume_kit_and_replacement_identity_are_rejected(self):
        result = self.create()
        request = self.request(result)
        for field in ('expected_kit_id','expected_volume_uuid','expected_workspace_identity'):
            with self.subTest(field=field), self.assertRaises(SetupError):
                self.engine.open({**request,field:'wrong'})
        root = Path(result['workspace']);root.rename(self.parent / 'Disconnected')
        root.mkdir()
        with self.assertRaises(SetupError):
            self.engine.resume(request)
        self.assertEqual(list(root.iterdir()), [])

    def test_lock_and_symlinked_metadata_are_rejected(self):
        result = self.create()
        root = Path(result['workspace'])
        with (root / '.setup.lock').open('r+') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(SetupError) as error:
                self.engine.resume(self.request(result))
            self.assertEqual(error.exception.code, 'workspace_busy')
        link = self.parent / 'Alias';link.symlink_to(root)
        with self.assertRaises(SetupError):
            self.engine.open({'path':str(link)})
        foreign = self.base / 'foreign.sqlite';foreign.write_text('untouched')
        (root / 'index/catalog.sqlite').unlink()
        (root / 'index/catalog.sqlite').symlink_to(foreign)
        with self.assertRaises(OSError):
            self.engine.resume(self.request(result))
        self.assertEqual(foreign.read_text(), 'untouched')

    def test_low_space_and_unsafe_subfolder_do_not_erase_data(self):
        disk = mock.Mock(f_bavail=1, f_frsize=1)
        with mock.patch('offline_kit.workspace_setup.os.statvfs', return_value=disk):
            with self.assertRaises(SetupError) as error:self.create()
        self.assertEqual(error.exception.code, 'insufficient_space')
        self.assertEqual(list(self.parent.iterdir()), [])


class DiskClassificationTests(unittest.TestCase):
    def test_subfolder_queries_the_mountpoint_and_rejects_internal_path(self):
        import plistlib
        root = Path('/Volumes/Test')
        valid = {'MountPoint':str(root),'VolumeUUID':'fixture','Internal':False,
                 'FilesystemType':'apfs','Writable':True}
        with mock.patch.object(Path, 'is_mount', return_value=True), \
             mock.patch('offline_kit.workspace_setup.subprocess.run',
                        return_value=mock.Mock(returncode=0,stdout=plistlib.dumps(valid))) as run:
            self.assertEqual(inspect_volume(root / 'Parent folder')['filesystem'], 'apfs')
            self.assertEqual(run.call_args.args[0], ['/usr/sbin/diskutil','info','-plist',str(root)])
            with self.assertRaises(SetupError) as error:inspect_volume(Path('/private/tmp'))
            self.assertEqual(error.exception.code, 'external_drive_required')

    def test_diskutil_policy_rejects_internal_non_apfs_and_read_only(self):
        import plistlib
        root = Path('/Volumes/Test')
        valid = {'MountPoint':str(root),'VolumeUUID':'fixture','Internal':False,
                 'FilesystemType':'apfs','Writable':True}
        with mock.patch.object(Path, 'is_mount', return_value=True):
            for changes, code in [({'Internal':True},'external_drive_required'),
                                  ({'FilesystemType':'exfat'},'unsupported_filesystem'),
                                  ({'Writable':False},'read_only_drive')]:
                with self.subTest(code=code), mock.patch('offline_kit.workspace_setup.subprocess.run',
                        return_value=mock.Mock(returncode=0,stdout=plistlib.dumps({**valid,**changes}))):
                    with self.assertRaises(SetupError) as error:inspect_volume(root)
                    self.assertEqual(error.exception.code, code)


if __name__ == '__main__':
    unittest.main()

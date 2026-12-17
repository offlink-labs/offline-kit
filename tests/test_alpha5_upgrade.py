import json
import hashlib
from pathlib import Path
import plistlib
import shutil
import tempfile
import unittest
from unittest import mock

from scripts import upgrade_alpha4
from scripts.upgrade_alpha4 import ADDITIONS, checked, SOURCE


class UpgradeTests(unittest.TestCase):
    def test_baseline(self):
        old = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
        self.assertIn('scripts/library.py', old)
        self.assertIn('scripts/ai.py', old)
        self.assertIn('THIRD_PARTY_NOTICES.md', old)
        self.assertIn('docs/releases/v0.1.0-alpha.6-rc.1.md', ADDITIONS)
        self.assertIn('src/offline_kit/legacy_startup.py', ADDITIONS)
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

    def test_upgrade_copies_diagnostics_and_preserves_original_for_rollback(self):
        # Exercise the real copy/verification loop; emulate APFS operations only.
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp).resolve()
            source, target = parent/'source', parent/'kit'
            source.mkdir(); target.mkdir()
            baseline = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
            synthetic = {}
            for name in baseline:
                path = target/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'original synthetic baseline')
                synthetic[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            for name in (*baseline, *ADDITIONS):
                path = source/name
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(SOURCE/name, path)
            (source/'config/alpha4-upgrade.json').write_text(json.dumps(synthetic))
            for name in ('frontend/dist', 'manual'):
                for folder, content in ((source, 'candidate'), (target, 'original')):
                    path = folder/name
                    path.mkdir(parents=True, exist_ok=True)
                    (path/'index.html').write_text(content)
            (target/'private-note.txt').write_text('synthetic retained data')
            def native(call, a, b, flags):
                if call == 'clonefile':
                    shutil.copytree(a, b)
                else:
                    staging = parent/'swap'
                    a.rename(staging); b.rename(a); staging.rename(b)
            original_parents = Path.parents
            with mock.patch.object(upgrade_alpha4, 'SOURCE', source), \
                 mock.patch.object(upgrade_alpha4, 'stopped'), \
                 mock.patch.object(upgrade_alpha4, 'native', side_effect=native), \
                 mock.patch.object(Path, 'is_mount', lambda path: path == Path('/Volumes/fixture')), \
                 mock.patch.object(Path, 'parents', property(lambda path:
                     (Path('/Volumes/fixture'),) if path == target else original_parents.__get__(path))), \
                 mock.patch.object(upgrade_alpha4.subprocess, 'check_output',
                                   return_value=plistlib.dumps({'FilesystemType':'apfs', 'VolumeUUID':'fixture-volume', 'DeviceIdentifier':'fixture-disk', 'MountPoint':'/Volumes/fixture'})):
                upgrade_alpha4.upgrade(target)
                for name in ('src/offline_kit/diagnostics.py', 'src/offline_kit/legacy_startup.py',
                             'frontend/src/Diagnostics.tsx',
                             'frontend/src/Settings.tsx', 'docs/ui/LOCAL_DIAGNOSTICS.md'):
                    self.assertEqual((target/name).read_bytes(), (source/name).read_bytes())
                self.assertEqual((target/'private-note.txt').read_text(), 'synthetic retained data')
                backup = target.with_name('kit.alpha4-backup')
                self.assertEqual(upgrade_alpha4.user_files(target),
                                 upgrade_alpha4.user_files(backup, previous=True))
                shipped = target/'config/alpha4-upgrade.json'
                original = shipped.read_bytes()
                shipped.write_text('edited configuration')
                with self.assertRaisesRegex(ValueError, 'Rollback is blocked'):
                    upgrade_alpha4.upgrade(target, rollback=True)
                shipped.unlink()
                with self.assertRaisesRegex(ValueError, 'Rollback is blocked'):
                    upgrade_alpha4.upgrade(target, rollback=True)
                shipped.write_bytes(original)
                (target/'projects').mkdir()
                (target/'projects/later.txt').write_text('later synthetic edit')
                (target/'private-note.txt').unlink()
                with self.assertRaisesRegex(ValueError, 'Rollback is blocked'):
                    upgrade_alpha4.upgrade(target, rollback=True)
                self.assertEqual((target/'projects/later.txt').read_text(), 'later synthetic edit')
                self.assertTrue((target/'src/offline_kit/diagnostics.py').exists())
                calls = []
                def concurrent_edit(_):
                    calls.append(True)
                    if len(calls) == 3:
                        (target/'projects/later.txt').write_text('changed again')
                with mock.patch.object(upgrade_alpha4, 'stopped', side_effect=concurrent_edit), \
                     mock.patch.object(upgrade_alpha4, 'native') as exchange:
                    with self.assertRaisesRegex(ValueError, 'changed during rollback check'):
                        upgrade_alpha4.upgrade(target, rollback=True, retain_upgraded_copy=True)
                    exchange.assert_not_called()
                (target/'projects/later.txt').write_text('later synthetic edit')
                upgrade_alpha4.upgrade(target, rollback=True, retain_upgraded_copy=True)
                self.assertEqual((target.with_name('kit.alpha4-backup')/'projects/later.txt').read_text(), 'later synthetic edit')
                self.assertFalse((target.with_name('kit.alpha4-backup')/'private-note.txt').exists())
                self.assertFalse((target/'src/offline_kit/diagnostics.py').exists())
                self.assertEqual((target/'frontend/dist/index.html').read_text(), 'original')
                self.assertEqual((target/'private-note.txt').read_text(), 'synthetic retained data')

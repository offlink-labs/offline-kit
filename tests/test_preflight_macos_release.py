import io
from pathlib import Path
import plistlib
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from scripts.preflight_macos_release import (digest, distribution_preflight, identity_counts, preflight,
                                            validate_archive, verify_developer_id, verify_inventory)
from scripts.build_macos_launcher import toolchain_rpaths_to_remove


class ReleasePreflightTests(unittest.TestCase):
    def test_only_known_toolchain_fallback_is_removable(self):
        toolchain = '/Applications/Xcode.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/lib/swift-6.2/macosx'
        commands = '\n'.join(f'Load command {i}\n cmd LC_RPATH\n path {p} (offset 12)' for i,p in enumerate(('/usr/lib/swift', '@loader_path', toolchain)))
        self.assertEqual(toolchain_rpaths_to_remove(commands), [toolchain])
        with self.assertRaises(ValueError):
            toolchain_rpaths_to_remove('Load command 1\n cmd LC_RPATH\n path /opt/homebrew/lib (offset 12)')
        with self.assertRaises(ValueError):
            toolchain_rpaths_to_remove('Load command 1\n cmd LC_LOAD_DYLIB\n name /opt/homebrew/lib/libbad.dylib (offset 24)')

    def package(self, names, link=None):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as archive:
            for name in names:
                member = tarfile.TarInfo(name)
                if link is not None:
                    member.type = tarfile.SYMTYPE
                    member.linkname = link
                archive.addfile(member)
        buffer.seek(0)
        return tarfile.open(fileobj=buffer)

    def test_reject_traversal_and_unexpected_roots(self):
        for name in ('../escape', '/Offline Kit.app/file', 'other/file', 'Offline Kit.app/../escape'):
            with self.subTest(name=name), self.package([name]) as package:
                with self.assertRaises(ValueError):
                    validate_archive(package)

    def test_reject_duplicate_entries(self):
        with self.package(['Offline Kit.app/file'] * 2) as package:
            with self.assertRaises(ValueError):
                validate_archive(package)

    def test_reject_escaping_links_but_allow_internal_links(self):
        for link in ('/private/tmp/file', '../../../file'):
            with self.package(['Offline Kit.app/bin/link'], link) as package:
                with self.assertRaises(ValueError):
                    validate_archive(package)
        with self.package(['Offline Kit.app/bin/link'], '../lib/file') as package:
            validate_archive(package)

    def test_inventory_detects_extra_missing_and_changed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp); file = app / 'payload'; file.write_text('original')
            expected = {'payload': digest(file)}
            verify_inventory(app, expected)
            file.write_text('changed')
            with self.assertRaises(ValueError):
                verify_inventory(app, expected)
            file.write_text('original'); extra = app / 'extra'; extra.touch()
            with self.assertRaises(ValueError):
                verify_inventory(app, expected)
            extra.unlink(); file.unlink()
            with self.assertRaises(ValueError):
                verify_inventory(app, expected)

    def test_counts_do_not_export_identity_labels(self):
        output = '  1) ' + 'A' * 40 + ' "Developer ID Application: Example Organization (TEAM)"\n'
        output += '  2) ' + 'B' * 40 + ' "Apple Development: Example"\n'
        self.assertEqual(identity_counts(output), {'valid': 2, 'developer_id_application': 1})
        self.assertEqual(identity_counts('0 valid identities found'), {'valid': 0, 'developer_id_application': 0})

    def test_bundle_reached_through_parent_alias_accepts_internal_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve(); app = root / 'app'; app.mkdir()
            payload = app / 'payload'; payload.write_text('signed bytes')
            (app / 'internal').symlink_to('payload')
            (root / 'alias').symlink_to(app, target_is_directory=True)
            verify_inventory(root / 'alias', {'payload': digest(payload)})
            (app / 'internal').unlink()
            (app / 'escape').symlink_to(root)
            with self.assertRaises(ValueError):
                verify_inventory(app, {'payload': digest(payload)})

    def test_wrong_hash_stops_before_apple_tools_or_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'archive'; archive.write_bytes(b'not a tar')
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                preflight(archive, '0' * 64, Path(tmp) / 'missing-report')

    @patch('scripts.preflight_macos_release.run')
    def test_distribution_checks_reject_insecure_signature_metadata(self, run):
        app = Path('/example/Offline Kit.app')
        for output, error in (('Signature=adhoc', 'timestamp'), ('Timestamp=secure time', 'Hardened Runtime')):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                run.side_effect = ['', output]
                verify_developer_id(app, 'A1B2C3D4E5', app=True)
        run.side_effect = ['', 'Timestamp=secure time\nCodeDirectory version=20500 flags=0x10000(runtime)']
        verify_developer_id(app, 'A1B2C3D4E5', app=True)
        self.assertIn('certificate leaf[subject.OU] = "A1B2C3D4E5"', run.call_args_list[-2].args[0][-2])

    @patch('scripts.preflight_macos_release.platform.system', return_value='Darwin')
    @patch('scripts.preflight_macos_release.run')
    def test_distribution_mode_requires_gatekeeper_and_still_requires_device_acceptance(self, run, _platform):
        with tempfile.TemporaryDirectory() as tmp:
            dmg = Path(tmp) / 'candidate.dmg'
            dmg.write_bytes(b'fixture image')
            run.return_value = 'assessments disabled'
            with self.assertRaisesRegex(ValueError, 'Gatekeeper assessments'):
                distribution_preflight(dmg, digest(dmg), 'A1B2C3D4E5')
            run.assert_called_once()

            commands = []

            def probe(command, *, stdout_only=False):
                commands.append(command)
                if '--status' in command:
                    return 'assessments enabled'
                if command[1] == 'attach':
                    self.assertTrue(stdout_only)
                    self.assertNotEqual(Path(command[-1]), dmg)
                    self.assertEqual(digest(Path(command[-1])), digest(dmg))
                    mount = Path(command[command.index('-mountroot') + 1]) / 'fixture'
                    mount.mkdir()
                    (mount / 'Offline Kit.app').mkdir()
                    return plistlib.dumps({'system-entities': [{'dev-entry': '/dev/disk123'},
                        {'dev-entry': '/dev/disk123s1', 'mount-point': str(mount)}]}).decode()
                if command[1] == '-d':
                    return 'Timestamp=secure time\nCodeDirectory version=20500 flags=0x10000(runtime)'
                return ''

            run.side_effect = probe
            with patch.object(Path, 'is_mount', return_value=True):
                report = distribution_preflight(dmg, digest(dmg), 'A1B2C3D4E5')
            self.assertFalse(report['release_ready'])
            self.assertTrue(report['artifact_checks']['host_gatekeeper_app_and_dmg'])
            self.assertEqual(report['gates']['quarantined_clean_device_gatekeeper'], 'pending')
            self.assertEqual([cmd[2] for cmd in commands if cmd[1] == 'stapler'], ['validate', 'validate'])
            self.assertEqual(commands[-1][1:], ['detach', '/dev/disk123'])

    @patch('scripts.preflight_macos_release.platform.system', return_value='Darwin')
    @patch('scripts.preflight_macos_release.run')
    def test_distribution_detaches_the_whole_image_if_extra_volumes_are_mounted(self, run, _platform):
        def probe(command, **_options):
            if '--status' in command:
                return 'assessments enabled'
            if command[1] == '-d':
                return 'Timestamp=secure time'
            if command[1] == 'attach':
                mount_root = Path(command[command.index('-mountroot') + 1])
                return plistlib.dumps({'system-entities': [{'dev-entry': '/dev/disk123'},
                    {'mount-point': str(mount_root / 'first')},
                    {'mount-point': str(mount_root / 'second')}]}).decode()
            return ''

        run.side_effect = probe
        with tempfile.TemporaryDirectory() as tmp:
            dmg = Path(tmp) / 'candidate.dmg'
            dmg.write_bytes(b'fixture image')
            with self.assertRaisesRegex(ValueError, 'single volume'):
                distribution_preflight(dmg, digest(dmg), 'A1B2C3D4E5')
        run.assert_called_with(['/usr/bin/hdiutil', 'detach', '/dev/disk123'])


if __name__ == '__main__':
    unittest.main()

"""Provisioning gate checks in a disposable fake SSD, without installers."""

from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
import base64
import hashlib
from io import StringIO
import json
import os
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import provision


class ProvisionTests(unittest.TestCase):
    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'POSIX FIFO required')
    def test_staged_fifo_is_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            os.mkfifo(root / 'fixture.pkg')
            code = ('import sys; sys.path.insert(0, sys.argv[1]); import provision; '
                    'provision._hash_staged_file(sys.argv[2], "fixture.pkg")')
            result = subprocess.run([sys.executable, '-c', code,
                str(Path(provision.__file__).parent), str(root)],
                capture_output=True, text=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('not a regular file', result.stderr)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'fake-ssd'
        (self.root / 'config').mkdir(parents=True)
        (self.root / 'installers').mkdir()
        self.artifact = self.root / 'installers/tool.pkg'
        self.artifact.write_bytes(b'synthetic arm64 installer fixture')
        digest = hashlib.sha256(self.artifact.read_bytes()).hexdigest()
        self.manifest = {
            'schema_version': 1,
            'target': {'os': 'macos', 'architecture': 'arm64', 'minimum_version': '14.0'},
            'artifacts': [{
                'id': 'synthetic-tool', 'kind': 'host_tool', 'version': '1.2.3',
                'architecture': 'arm64', 'minimum_macos': '14.0',
                'path': 'installers/tool.pkg', 'sha256_local': digest,
                'source_url': 'https://example.invalid/tool', 'license': 'fixture-license',
                'publisher_sha256': digest,
                'publisher_reference': 'https://example.invalid/checksum',
                'publisher_reviewed': True,
            }],
        }

    def _manifest_file(self):
        path = self.root / 'config/provisioning.json'
        path.write_text(json.dumps(self.manifest))
        return path

    def test_synthetic_complete_profile_verifies_offline(self):
        path = self._manifest_file()
        self.assertTrue(provision.assess(self.root, provision.load_manifest(path))[0]['ready'])
        self.assertEqual(provision.main(['verify', '--root', str(self.root)]), 0)

    def test_missing_or_modified_file_blocks_rebuild(self):
        self.manifest['artifacts'][0]['path'] = None
        self.assertIn('artifact not staged', provision.assess(self.root, self.manifest)[0]['problems'])
        self.manifest['artifacts'][0]['path'] = 'installers/tool.pkg'
        self.artifact.write_bytes(b'changed')
        self.assertIn('local SHA-256 mismatch', provision.assess(self.root, self.manifest)[0]['problems'])

    def test_plan_checks_file_presence_and_hash(self):
        self._manifest_file()
        self.artifact.unlink()
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(provision.main(['plan', '--root', str(self.root)]), 0)
        self.assertIn('BLOCKED synthetic-tool', output.getvalue())
        self.assertIn('cannot verify staged file', output.getvalue())

    def test_symlink_escape_and_traversal_are_rejected(self):
        outside = Path(self.tmp.name) / 'outside.pkg'
        outside.write_bytes(b'private')
        self.artifact.unlink()
        self.artifact.symlink_to(outside)
        self.assertFalse(provision.assess(self.root, self.manifest)[0]['ready'])
        for unsafe in ('../outside.pkg', './installers/tool.pkg',
                       'installers/../outside.pkg', '/tmp/outside.pkg',
                       'installers/\x00tool.pkg'):
            with self.subTest(unsafe=unsafe):
                bad = deepcopy(self.manifest)
                bad['artifacts'][0]['path'] = unsafe
                path = self._manifest_file()
                path.write_text(json.dumps(bad))
                with self.assertRaises(provision.ProvisionError):
                    provision.load_manifest(path)

    def test_derived_bundle_requires_build_provenance_not_publisher_digest(self):
        bundle = self.manifest['artifacts'][0]
        bundle['kind'] = 'bundle'
        bundle.pop('publisher_sha256')
        bundle.pop('publisher_reference')
        bundle.pop('publisher_reviewed')
        bundle['build_provenance'] = 'npm ci --offline; npm run build from pinned lock'
        self.assertTrue(provision.assess(self.root, self.manifest)[0]['ready'])
        bundle['build_provenance'] = None
        self.assertIn('offline build provenance not recorded',
                      provision.assess(self.root, self.manifest)[0]['problems'])

    def test_application_installer_uses_publisher_authenticity_checks(self):
        installer = self.manifest['artifacts'][0]
        installer['kind'] = 'application_installer'
        manifest_path = self._manifest_file()
        self.assertTrue(provision.assess(
            self.root, provision.load_manifest(manifest_path))[0]['ready'])
        installer.pop('publisher_sha256')
        problems = provision.assess(self.root, self.manifest)[0]['problems']
        self.assertIn('publisher authenticity evidence not recorded', problems)

    def test_apple_signed_host_tool_can_use_signature_instead_of_published_hash(self):
        item = self.manifest['artifacts'][0]
        item['publisher_sha256'] = None
        item['publisher_reference'] = 'https://developer.apple.com/download/all/'
        item['publisher_signature'] = {
            'format': 'apple_pkg', 'package_name': 'Command Line Tools.pkg',
            'signer': 'Apple Software', 'certificate_sha256': 'a' * 64,
        }
        path = self._manifest_file()
        self.assertTrue(provision.assess(self.root, provision.load_manifest(path))[0]['ready'])
        item['publisher_signature']['certificate_sha256'] = 'invalid'
        path = self._manifest_file()
        with self.assertRaises(provision.ProvisionError):
            provision.load_manifest(path)
        item['publisher_signature'] = None
        self.assertIn('publisher authenticity evidence not recorded',
                      provision.assess(self.root, self.manifest)[0]['problems'])

    def test_component_hashes_and_readiness_blockers_are_enforced(self):
        component = self.root / 'installers/weights.bin'
        component.write_bytes(b'model layer')
        digest = hashlib.sha256(component.read_bytes()).hexdigest()
        item = self.manifest['artifacts'][0]
        item['components'] = [{'id': 'weights', 'path': 'installers/weights.bin',
                               'sha256_local': digest, 'publisher_sha256': digest}]
        self.assertTrue(provision.assess(self.root, self.manifest)[0]['ready'])
        component.write_bytes(b'tampered layer')
        self.assertIn('component weights local SHA-256 mismatch',
                      provision.assess(self.root, self.manifest)[0]['problems'])
        item['readiness_blockers'] = ['platform installer assessment failed']
        self.assertIn('platform installer assessment failed',
                      provision.assess(self.root, self.manifest)[0]['problems'])

    def test_publisher_sha512_integrity_authenticates_staged_bytes(self):
        item = self.manifest['artifacts'][0]
        item['publisher_sha256'] = None
        digest = hashlib.sha512(self.artifact.read_bytes()).digest()
        item['publisher_integrity'] = 'sha512-' + base64.b64encode(digest).decode('ascii')
        manifest = provision.load_manifest(self._manifest_file())
        self.assertTrue(provision.assess(self.root, manifest)[0]['ready'])
        self.artifact.write_bytes(b'different bytes with updated local transfer hash')
        manifest['artifacts'][0]['sha256_local'] = hashlib.sha256(self.artifact.read_bytes()).hexdigest()
        self.assertIn('publisher SHA-512 integrity mismatch',
                      provision.assess(self.root, manifest)[0]['problems'])
        manifest['artifacts'][0].pop('publisher_integrity')
        self.assertIn('publisher authenticity evidence not recorded',
                      provision.assess(self.root, manifest)[0]['problems'])

    def test_manifest_rejects_malformed_publisher_integrity(self):
        canonical = base64.b64encode(b'a' * 64).decode('ascii')
        for integrity in ('', 'sha256-' + canonical, 'sha512-' + 'a' * 128,
                          'sha512-' + canonical + '\n', 'sha512-' + canonical.rstrip('='),
                          'sha512-' + base64.b64encode(b'a' * 32).decode('ascii'), 512):
            with self.subTest(integrity=integrity):
                self.manifest['artifacts'][0]['publisher_integrity'] = integrity
                with self.assertRaises(provision.ProvisionError):
                    provision.load_manifest(self._manifest_file())

    def test_manifest_rejects_duplicate_and_incompatible_target(self):
        bad = deepcopy(self.manifest)
        bad['artifacts'].append(deepcopy(bad['artifacts'][0]))
        path = self._manifest_file()
        path.write_text(json.dumps(bad))
        with self.assertRaises(provision.ProvisionError):
            provision.load_manifest(path)
        bad = deepcopy(self.manifest)
        bad['artifacts'][0]['source_url'] = 'http://example.invalid/tool'
        path.write_text(json.dumps(bad))
        with self.assertRaises(provision.ProvisionError):
            provision.load_manifest(path)
        bad = deepcopy(self.manifest)
        bad['artifacts'][0]['minimum_macos'] = '15.0'
        path.write_text(json.dumps(bad))
        with self.assertRaises(provision.ProvisionError):
            provision.load_manifest(path)

    def _bounded_profile(self):
        self.manifest['target']['minimum_version'] = '26.2'
        self.manifest['target']['maximum_version_exclusive'] = '27.0'
        self.manifest['artifacts'][0]['minimum_macos'] = '26.2'
        self.manifest['artifacts'][0]['maximum_macos_exclusive'] = '27.0'
        return self._manifest_file()

    def test_bounded_profile_accepts_inclusive_minimum_and_versions_below_maximum(self):
        manifest = provision.load_manifest(self._bounded_profile())
        for version in ('26.2', '26.2.0', '26.4.1', '26.99.99'):
            with self.subTest(version=version):
                self.assertTrue(provision.assess(self.root, manifest, version)[0]['ready'])

    def test_outside_or_invalid_actual_version_fails_before_hashing(self):
        manifest = provision.load_manifest(self._bounded_profile())
        for version in ('26.1.9', '27.0', '27.0.0', '27.2', '26', '', '26.x'):
            with self.subTest(version=version), patch.object(provision, '_hash_staged_file') as hash_file:
                with self.assertRaises(provision.ProvisionError):
                    provision.assess(self.root, manifest, version)
                hash_file.assert_not_called()

    def test_bounded_and_legacy_profiles_allow_inventory_without_actual_version(self):
        for bounded in (False, True):
            with self.subTest(bounded=bounded):
                path = self._bounded_profile() if bounded else self._manifest_file()
                output = StringIO()
                with redirect_stdout(output):
                    self.assertEqual(provision.main(['verify', '--root', str(self.root),
                                                     '--manifest', str(path)]), 0)
                self.assertNotIn('Requested macOS', output.getvalue())

    def test_legacy_unbounded_profile_accepts_explicit_newer_version(self):
        manifest = provision.load_manifest(self._manifest_file())
        self.assertTrue(provision.assess(self.root, manifest, '27.2')[0]['ready'])

    def test_manifest_rejects_malformed_equal_and_inverted_upper_bounds(self):
        baseline = deepcopy(self.manifest)
        for owner, field in (('target', 'maximum_version_exclusive'),
                             ('artifact', 'maximum_macos_exclusive')):
            for upper in (None, 27, '27', '27.x', '27.0.1.2', '14.0', '14.0.0', '13.9'):
                with self.subTest(owner=owner, upper=upper):
                    self.manifest = deepcopy(baseline)
                    record = self.manifest['target'] if owner == 'target' else self.manifest['artifacts'][0]
                    record[field] = upper
                    with self.assertRaises(provision.ProvisionError):
                        provision.load_manifest(self._manifest_file())

    def test_bounded_artifact_requires_compatible_bounded_target(self):
        self.manifest['artifacts'][0]['maximum_macos_exclusive'] = '27.0'
        for target_maximum in (None, '27.0.1', '28.0'):
            with self.subTest(target_maximum=target_maximum):
                if target_maximum is not None:
                    self.manifest['target']['maximum_version_exclusive'] = target_maximum
                with self.assertRaisesRegex(provision.ProvisionError, 'entire target macOS range'):
                    provision.load_manifest(self._manifest_file())
        self.manifest['target']['maximum_version_exclusive'] = '26.9'
        self.assertTrue(provision.assess(self.root, provision.load_manifest(self._manifest_file()))[0]['ready'])

    def test_explicit_version_cli_accepts_supported_and_rejects_unsupported_targets(self):
        self._bounded_profile()
        for command in ('plan', 'verify'):
            for version, expected in (('26.2', 0), ('26.1', 2), ('27.0', 2), ('27.2', 2), ('invalid', 2)):
                with self.subTest(command=command, version=version):
                    output, error = StringIO(), StringIO()
                    with redirect_stdout(output), redirect_stderr(error):
                        result = provision.main([command, '--root', str(self.root), '--macos-version', version])
                    self.assertEqual(result, expected)
                    if expected:
                        self.assertIn('ERROR:', error.getvalue())
                        self.assertNotIn('READY', output.getvalue())
                    else:
                        self.assertIn('Requested macOS 26.2 is within', output.getvalue())

    def test_repository_manifest_records_reviewed_python_provenance(self):
        repo_root = Path(__file__).resolve().parents[1]
        manifest = provision.load_manifest(repo_root / 'config/provisioning.json')
        python = next(item for item in manifest['artifacts'] if item['id'] == 'python-arm64')
        self.assertEqual(python['publisher_sha256'], python['sha256_local'])
        self.assertTrue(python['publisher_reviewed'])
        self.assertFalse(python.get('readiness_blockers'))


if __name__ == '__main__':
    unittest.main()

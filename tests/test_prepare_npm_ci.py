"""The CI npm bootstrap rejects unverified or escaping archives before writes."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from scripts import prepare_npm_ci


def archive_bytes(extra=None):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode='w:gz') as archive:
        for name, data in [('package/package.json', b'{"name":"npm","version":"11.21.2"}'),
                           ('package/bin/npm-cli.js', b'fixture')]:
            item = tarfile.TarInfo(name)
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))
        if extra:
            archive.addfile(extra)
    data = output.getvalue()
    return data, {'version': '11.21.2', 'sha256_local': hashlib.sha256(data).hexdigest()}


class PrepareNpmCITests(unittest.TestCase):
    def test_verified_archive_extracts_cli_without_executing_it(self):
        data, record = archive_bytes()
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory).resolve() / 'npm'
            cli = prepare_npm_ci.unpack(data, record, destination)
            self.assertEqual(cli.read_bytes(), b'fixture')

    def test_digest_mismatch_leaves_destination_absent(self):
        data, record = archive_bytes()
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory).resolve() / 'npm'
            with self.assertRaisesRegex(ValueError, 'digest'):
                prepare_npm_ci.unpack(data + b'changed', record, destination)
            self.assertFalse(destination.exists())

    def test_traversal_and_archive_symlink_are_rejected_before_writes(self):
        traversal = tarfile.TarInfo('package/../../escaped')
        link = tarfile.TarInfo('package/link')
        link.type = tarfile.SYMTYPE
        link.linkname = '../../outside'
        for entry in (traversal, link):
            with self.subTest(entry=entry.name), tempfile.TemporaryDirectory() as directory:
                destination = Path(directory).resolve() / 'npm'
                data, record = archive_bytes(entry)
                with self.assertRaisesRegex(ValueError, 'Unsafe'):
                    prepare_npm_ci.unpack(data, record, destination)
                self.assertFalse(destination.exists())
                self.assertEqual(list(Path(directory).iterdir()), [])

    def test_existing_destination_and_symlink_are_preserved(self):
        data, record = archive_bytes()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            destination = root / 'npm'
            destination.mkdir()
            (destination / 'sentinel').write_text('preserve')
            link = root / 'link'
            link.symlink_to(destination, target_is_directory=True)
            for target in (destination, link):
                with self.assertRaisesRegex(ValueError, 'already exists'):
                    prepare_npm_ci.unpack(data, record, target)
            self.assertEqual((destination / 'sentinel').read_text(), 'preserve')
            self.assertTrue(link.is_symlink())

    def test_qualified_archive_is_reusable_offline_and_tampering_is_rejected(self):
        raw = b'qualified fixture'
        record = {'path': 'qualified.tar', 'qualified_sha256': hashlib.sha256(raw).hexdigest(),
                  'sha256_local': '0' * 64}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / record['path']
            path.write_bytes(raw)
            self.assertEqual(prepare_npm_ci.qualified_data(root, record), raw)
            (root / 'config').mkdir()
            (root / 'config/npm-toolchain-components.json').write_text('[]')
            path.write_bytes(raw + b'changed')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                prepare_npm_ci.qualified_data(root, record)

    def test_both_profiles_pin_the_same_qualified_inputs(self):
        root = Path(__file__).resolve().parents[1]
        pins = json.loads((root / 'config/npm-toolchain-components.json').read_text())
        expected = {p['url'].rsplit('/', 1)[1]: p['sha256'] for p in pins}
        base = prepare_npm_ci.artifact_record(root)
        for filename in ('provisioning.json', 'provisioning-m1.json'):
            manifest = json.loads((root / 'config' / filename).read_text())
            record = next(item for item in manifest['artifacts'] if item['id'] == 'npm-cli')
            self.assertRegex(record['qualified_sha256'], r'^[0-9a-f]{64}$')
            self.assertEqual(record['qualified_sha256'], base['qualified_sha256'])
            self.assertEqual({Path(c['path']).name: c['sha256_local'] for c in record['components']},
                             expected)

    def test_manifest_pin_disagreement_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'config').mkdir()
            (root / 'frontend').mkdir()
            (root / 'config/provisioning.json').write_text(json.dumps({'artifacts': [{
                'id': 'npm-cli', 'version': '11.21.2', 'sha256_local': 'a' * 64,
                'publisher_reviewed': True,
                'source_url': 'https://registry.npmjs.org/npm/-/npm-11.21.2.tgz'}]}))
            (root / 'frontend/package.json').write_text('{"packageManager":"npm@11.6.2"}')
            with self.assertRaisesRegex(ValueError, 'must agree'):
                prepare_npm_ci.artifact_record(root)


if __name__ == '__main__':
    unittest.main()

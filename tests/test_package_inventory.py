"""Package schema and release-verifier integration use small synthetic archives."""
import copy
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import package_inventory as inventory
import verify_alpha_rc as verifier


def metadata(raw):
    return {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}


class PackageInventoryTests(unittest.TestCase):
    def document(self):
        return inventory.build(files={'docs/readme.md':metadata(b'fixture')},
            archive={'name':'fixture.tar.gz', **metadata(b'archive')},
            source_commit='a' * 40, package_version='0.1.0-fixture.1')

    def test_round_trip_and_revision_default(self):
        value = self.document()
        self.assertEqual(inventory.loads(inventory.dumps(value)), value)
        self.assertEqual(inventory.dumps(value), inventory.dumps(copy.deepcopy(value)))
        built = inventory.build(files={'file':metadata(b'')},
            archive=value['archive'], source_commit='b' * 40)
        self.assertEqual(built['package_version'], 'revision-' + 'b' * 40)

    def test_supplied_inventory_must_match_verified_bytes_and_identity(self):
        expected = self.document()
        kwargs = dict(files={'docs/readme.md':metadata(b'fixture')}, archive=expected['archive'],
                      source_commit='a'*40, package_version=expected['package_version'])
        self.assertEqual(inventory.validate_against(expected, **kwargs), expected)
        for field, value in [('package_id', 'another-kit'), ('package_version', '0.1.0-other'),
                             ('source_commit', 'b'*40)]:
            changed = copy.deepcopy(expected); changed[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'differs'):
                inventory.validate_against(changed, **kwargs)
        for where in ('archive', 'file'):
            for field, value in [('sha256','b'*64), ('bytes',123)]:
                changed = copy.deepcopy(expected)
                row = changed['archive'] if where == 'archive' else changed['files'][0]
                row[field] = value
                with self.subTest(where=where, field=field), self.assertRaisesRegex(ValueError, 'differs'):
                    inventory.validate_against(changed, **kwargs)
        changed = copy.deepcopy(expected); changed['files'][0]['path'] = 'unexpected.txt'
        with self.assertRaisesRegex(ValueError, 'differs'):
            inventory.validate_against(changed, **kwargs)

    def test_schema_metadata_and_unknown_fields_fail_closed(self):
        for field, invalid in [('schema_version', 2), ('schema_version', True),
                ('source_commit', 'HEAD'), ('package_version', ''), ('files', []),
                ('package_id', '../kit'), ('unknown', 'ignored')]:
            value = self.document()
            value[field] = invalid
            with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                inventory.validate(value)
        for field, invalid in [('bytes', True), ('bytes', -1), ('bytes', 1.5),
                               ('sha256', 'a'*63), ('sha256', 'A'*64), ('extra', 1)]:
            value = self.document()
            value['files'][0][field] = invalid
            with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                inventory.validate(value)
        with self.assertRaises(ValueError):
            inventory.loads(inventory.dumps(self.document()).replace('"schema_version": 1',
                '"schema_version": 1, "schema_version": 1'))

    def test_paths_reject_aliases_duplicates_and_file_directory_conflicts(self):
        invalid = ['', '/absolute', '../escape', './relative', 'a//b', 'a/./b', 'a/../b',
                   'a\\b', 'C:drive', 'a\x00b', 'a\nb', 'a/', 'a.', 'a ', 'cafe\u0301.txt']
        for path in invalid:
            value = self.document()
            value['files'][0]['path'] = path
            with self.subTest(path=repr(path)), self.assertRaises(ValueError):
                inventory.validate(value)
        for first, second in [('a', 'a'), ('A/file', 'a/other'), ('a', 'a/b'), ('a/b', 'a')]:
            value = self.document()
            value['files'] = [{'path':name, **metadata(b'fixture')} for name in (first, second)]
            with self.subTest(first=first, second=second), self.assertRaises(ValueError):
                inventory.validate(value)


class VerifiedPackageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        notice = b'Synthetic map notice'
        gazetteer_path = 'maps/packages/gazetteer/natural-earth-5.1.2-5.1.1/places.sqlite'
        self.entries = {
            'config/map-viewer.json': b'{"assets":{}}',
            'config/map-gazetteer.json': json.dumps({'path':gazetteer_path, **metadata(b'data')}).encode(),
            'resources/maps/DATA_NOTICE.md': notice,
            'maps/packages/global-overview/NOTICE.md': notice,
            gazetteer_path:b'data', 'LICENSE':b'Fixture license',
            'bootstrap.sh':b'#!/bin/sh\n', 'scripts/serve_ui_offline.sh':b'#!/bin/sh\n',
            'scripts/onboarding_storage.sh':b'#!/bin/sh\n',
            'docs/manual/reference-files.txt':b'', 'config/release-dependencies.json':b'{}',
            'resources/sample-library/fixture.txt':b'new fixture pack content',
        }
        for name in ('config/map-viewer.json', 'config/map-gazetteer.json', 'resources/maps/DATA_NOTICE.md'):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.entries[name])

    def verify(self, version, extra=()):
        archive = self.root / (version + '.tar.gz')
        with tarfile.open(archive, 'w:gz') as bundle:
            for name, raw in [*self.entries.items(), *extra]:
                item = tarfile.TarInfo('offline-kit/' + name)
                item.size = len(raw)
                bundle.addfile(item, io.BytesIO(raw))
        output = self.root / version
        output.mkdir()
        with mock.patch.object(verifier.check_release, 'ROOT', self.root), \
             mock.patch.object(verifier.check_release, 'LICENSE_SHA256', metadata(b'Fixture license')['sha256']), \
             contextlib.redirect_stdout(io.StringIO()):
            legacy = verifier.verify(archive, output, required=set(), source_commit='a'*40,
                                     package_version=version)
        generated = inventory.loads((output / 'package-inventory.json').read_text())
        self.assertEqual(legacy, json.loads((output / 'rc-inventory.json').read_text()))
        self.assertNotIn('schema_version', legacy)
        self.assertEqual({item['path']:{k:item[k] for k in ('bytes', 'sha256')}
                          for item in generated['files']}, legacy['files'])
        self.assertEqual(generated['archive'], {'name':archive.name, **metadata(archive.read_bytes())})
        return generated

    def test_fixture_pack_and_mock_patch_share_the_inventory_contract(self):
        baseline = self.verify('0.1.0-fixture.1')
        self.entries['resources/sample-library/fixture.txt'] = b'patched fixture pack content'
        patch = self.verify('0.1.0-fixture.2')
        self.assertNotEqual(baseline['package_version'], patch['package_version'])
        old = {item['path']:item for item in baseline['files']}
        new = {item['path']:item for item in patch['files']}
        self.assertEqual([path for path in old if old[path] != new[path]],
                         ['resources/sample-library/fixture.txt'])
        self.assertNotEqual(baseline['archive']['sha256'], patch['archive']['sha256'])

    def test_supplied_manifest_checked_before_any_report_is_published(self):
        version = '0.1.0-fixture.1'
        generated = self.verify(version)
        manifest = self.root / 'expected.json'
        archive = self.root / (version + '.tar.gz')
        for valid in (True, False):
            value = copy.deepcopy(generated)
            if not valid:
                value['files'][0]['sha256'] = 'b'*64
            manifest.write_text(inventory.dumps(value))
            output = self.root / ('valid' if valid else 'invalid'); output.mkdir()
            with mock.patch.object(verifier.check_release, 'ROOT', self.root), \
                 mock.patch.object(verifier.check_release, 'LICENSE_SHA256', metadata(b'Fixture license')['sha256']), \
                 contextlib.redirect_stdout(io.StringIO()):
                if valid:
                    verifier.verify(archive, output, required=set(), source_commit='a'*40,
                                    package_version=version, expected_inventory=manifest)
                    self.assertTrue((output / 'package-inventory.json').exists())
                else:
                    with self.assertRaisesRegex(ValueError, 'differs'):
                        verifier.verify(archive, output, required=set(), source_commit='a'*40,
                                        package_version=version, expected_inventory=manifest)
                    self.assertEqual(list(output.iterdir()), [])
        with self.assertRaisesRegex(ValueError, 'explicit package version'):
            verifier.verify(archive, self.root/'unused', expected_inventory=manifest)

    def test_supplied_manifest_rejects_nonregular_paths_without_publication(self):
        version = '0.1.0-fixture.1'
        self.verify(version)
        archive = self.root / (version + '.tar.gz')
        directory = self.root / 'directory'; directory.mkdir()
        fifo = self.root / 'fifo'; os.mkfifo(fifo)
        link = self.root / 'alias'; link.symlink_to(self.root/version/'package-inventory.json')
        for manifest in (directory, fifo, link):
            output = self.root / ('output-' + manifest.name); output.mkdir()
            with self.subTest(path=manifest.name), \
                 mock.patch.object(verifier.check_release, 'ROOT', self.root), \
                 mock.patch.object(verifier.check_release, 'LICENSE_SHA256', metadata(b'Fixture license')['sha256']), \
                 self.assertRaises((ValueError, OSError)):
                verifier.verify(archive, output, required=set(), source_commit='a'*40,
                                package_version=version, expected_inventory=manifest)
            self.assertEqual(list(output.iterdir()), [])

    def test_archive_replacement_or_mutation_cannot_publish_a_mismatched_inventory(self):
        run = verifier.subprocess.run
        for mode in ('replace', 'mutate'):
            version = 'race-' + mode
            archive = self.root / (version + '.tar.gz')
            changed = []
            def change_after_tar_validation(*args, **kwargs):
                result = run(*args, **kwargs)
                if not changed:
                    changed.append(True)
                    if mode == 'replace':
                        replacement = self.root / 'replacement.tar.gz'
                        replacement.write_bytes(b'different unverified archive')
                        replacement.replace(archive)
                    else:
                        archive.write_bytes(b'different unverified archive')
                return result
            with self.subTest(mode=mode), \
                 mock.patch.object(verifier.subprocess, 'run', side_effect=change_after_tar_validation), \
                 self.assertRaisesRegex(ValueError, 'Archive changed during verification'):
                self.verify(version)
            self.assertTrue(changed)
            self.assertEqual(list((self.root / version).iterdir()), [])

    def test_archive_aliases_are_rejected_before_publication(self):
        for number, path in enumerate(('docs/./alias', 'docs//alias', 'DOCS/alias', 'LICENSE', 'LICENSE/nested')):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.verify('bad-' + str(number), [(path, b'fixture')])
            self.assertFalse((self.root / ('bad-' + str(number)) / 'package-inventory.json').exists())


if __name__ == '__main__':
    unittest.main()

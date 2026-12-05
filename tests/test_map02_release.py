import copy
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.validate_map02_release import GATES, validate


class ReleaseValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'candidate.pmtiles'
        self.path.write_bytes(b'synthetic archive')
        sha = hashlib.sha256(self.path.read_bytes()).hexdigest()
        key = f'regions/test/v1/{sha}/region.pmtiles'
        self.item = dict(package_id='test', edition='v1', bytes=self.path.stat().st_size,
                         sha256=sha, bounds=[-1, -1, 1, 1], min_zoom=0, max_zoom=12,
                         planned_object_key=key, planned_url='https://maps.offlinklabs.com/' + key)
        self.plan = dict(schema_version=1, candidates=[self.item], required_release_gates={})

    def run_check(self, inspector=None, catalog=None):
        def fake_inspector(cli, path):
            return dict(bounds=[-1, -1, 1, 1], minzoom=0, maxzoom=12, tile_type='mvt'), 'fixture only'
        return validate(self.plan, {'test': self.path}, '/unused',
                        catalog or dict(schema_version=1, packages=[]), inspector or fake_inspector)

    def test_integrity_does_not_clear_missing_gates(self):
        report = self.run_check()
        self.assertTrue(report['local_checks_passed'])
        self.assertEqual(set(report['pending_release_gates']), set(GATES))
        self.assertFalse(report['publication_authorized'])

    def test_declared_gates_never_authorize_publication(self):
        self.plan['required_release_gates'] = dict.fromkeys(GATES, True)
        self.assertFalse(self.run_check()['publication_authorized'])
        self.plan['required_release_gates'][GATES[0]] = 'true'
        self.assertIn(GATES[0], self.run_check()['pending_release_gates'])

    def test_tampered_archive(self):
        self.path.write_bytes(b'tampered')
        self.assertFalse(self.run_check()['local_checks_passed'])

    def test_wrong_metadata_key_or_host(self):
        for field, value in [('bounds', [0, 0, 1, 1]), ('max_zoom', 11),
                             ('planned_object_key', 'regions/test/region.pmtiles'),
                             ('planned_url', 'https://example.com/file')]:
            with self.subTest(field=field):
                original = self.item[field]
                self.item[field] = value
                self.assertFalse(self.run_check()['local_checks_passed'])
                self.item[field] = original

    def test_structural_failure_and_missing_archive(self):
        def fail(cli, path):
            raise subprocess.CalledProcessError(1, 'pmtiles verify')
        self.assertFalse(self.run_check(fail)['local_checks_passed'])
        self.path.unlink()
        self.assertFalse(self.run_check()['local_checks_passed'])

    def test_traversal_rejected_before_cli(self):
        self.item['edition'] = '../escape'
        def unexpected(*args):
            self.fail('CLI must not run for unsafe identifiers')
        self.assertFalse(self.run_check(unexpected)['local_checks_passed'])

    def test_duplicate_candidates_and_mapping_mismatch(self):
        self.plan['candidates'].append(copy.deepcopy(self.item))
        with self.assertRaises(ValueError):
            self.run_check()
        self.plan['candidates'].pop()
        with self.assertRaises(ValueError):
            validate(self.plan, {}, '/unused', {})

    def test_nonempty_catalog_fails_prepublication_check(self):
        self.assertFalse(self.run_check(catalog={'schema_version': 1, 'packages': [{}]})['local_checks_passed'])

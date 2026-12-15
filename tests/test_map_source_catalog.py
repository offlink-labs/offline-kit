"""MAP-08 catalog tests: local lookup only, synthetic artifacts, fail closed."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offline_kit import map_source_catalog as catalog


def sample():
    return {
        'schema_version': 1, 'catalog_id': 'test-map-sources', 'catalog_revision': 'fixture-1', 'published_at': None,
        'locations': [{'id': 'lisbon-portugal', 'name': 'Lisbon', 'kind': 'city', 'aliases': ['Lisboa'], 'coverage': {'type': 'Polygon', 'coordinates': [[[-10, 37], [-9, 37], [-9, 39], [-10, 39], [-10, 37]]]}}],
        'providers': [{'id': 'fixture-provider', 'name': 'Fixture Provider', 'source_page': 'https://example.test/maps', 'status': 'reviewed', 'reviewed_at': '2026-11-25T12:00:00Z'}],
        'artifacts': [{'id': 'lisbon-pmtiles-test', 'location_id': 'lisbon-portugal', 'provider_id': 'fixture-provider', 'name': 'Lisbon test extract', 'source_url': 'https://example.test/lisbon.pmtiles', 'source_page': 'https://example.test/maps/lisbon', 'edition': 'fixture-1', 'source_snapshot_date': '2026-11-20', 'license': 'Fixture terms', 'attribution': 'Fixture only', 'format': 'pmtiles', 'bytes': 1024, 'max_bytes': 2048, 'sha256': 'a' * 64, 'integrity_basis': 'publisher_sha256', 'coverage': {'type': 'Polygon', 'coordinates': [[[-10, 37], [-9, 37], [-9, 39], [-10, 39], [-10, 37]]]}, 'installer_profile': 'pmtiles-v1', 'capabilities': ['streets', 'named_places'], 'verification': {'status': 'verified', 'evidence': 'Synthetic fixture only', 'verified_at': '2026-11-25T12:00:00Z'}, 'enabled': True}]
    }


class MapSourceCatalogTests(unittest.TestCase):
    def test_reviewed_malta_source_loads_offline_with_pinned_artifact(self):
        before = catalog.DEFAULT_CATALOG.read_bytes()
        with patch('socket.socket', side_effect=AssertionError('network access')):
            value = catalog.load_catalog()
            self.assertEqual([item['id'] for item in value['locations']], ['malta', 'andorra', 'liechtenstein', 'monaco'])
            self.assertEqual([item['id'] for item in value['artifacts']], [row['id'] + '-shortbread-pmtiles' for row in value['locations']])
            self.assertTrue(value['artifacts'][0]['enabled'])
            self.assertEqual(value['artifacts'][0]['verification']['status'], 'verified')
            self.assertEqual([item['id'] for item in catalog.artifacts_for_location('malta', downloadable_only=True)], ['malta-shortbread-pmtiles'])
            self.assertEqual(value['artifacts'][0]['sha256'], '9d538eb6e2605ce57c2da8117bb92ade51fba544266ecda6fefbb6810874290d')
            first = value['locations'][0]['coverage']['coordinates'][0][0]
            self.assertEqual(first, [14, 35.7517])
            self.assertEqual(catalog.artifacts_for_location('malta')[0]['coverage']['coordinates'][0][0], [14, 35.7517])
            self.assertEqual(catalog.search_locations('Lisbon'), [])
        self.assertEqual(catalog.DEFAULT_CATALOG.read_bytes(), before)

    def test_location_search_and_artifact_mapping_are_offline_and_copy_results(self):
        value = sample()
        with patch('socket.socket', side_effect=AssertionError('network access')):
            matches = catalog.search_locations('  LISB ', catalog=value)
            self.assertEqual([item['id'] for item in matches], ['lisbon-portugal'])
            matches[0]['name'] = 'mutated'
            self.assertEqual(value['locations'][0]['name'], 'Lisbon')
            artifacts = catalog.artifacts_for_location('lisbon-portugal', downloadable_only=True, catalog=value)
            self.assertEqual([item['id'] for item in artifacts], ['lisbon-pmtiles-test'])

    def test_unverified_or_unprofiled_artifact_is_never_downloadable(self):
        value = sample()
        value['artifacts'][0]['verification']['status'] = 'unreviewed'
        value['artifacts'][0]['verification']['evidence'] = None
        value['artifacts'][0]['verification']['verified_at'] = None
        value['artifacts'][0]['enabled'] = False
        self.assertEqual(catalog.artifacts_for_location('lisbon-portugal', downloadable_only=True, catalog=value), [])
        value['artifacts'][0]['enabled'] = True
        with self.assertRaisesRegex(catalog.CatalogError, 'not verified and installable'):
            catalog.validate_catalog(value)

    def test_rejects_dangling_ids_http_and_unbounded_size(self):
        for change, message in [
            (lambda v: v['artifacts'][0].update(location_id='unknown'), 'unknown location'),
            (lambda v: v['artifacts'][0].update(source_url='http://example.test/a'), 'HTTPS URL'),
            (lambda v: v['artifacts'][0].update(bytes=3000), 'exceed transfer cap'),
            (lambda v: v.update(surprise=True), 'Additional properties'),
        ]:
            value = sample(); change(value)
            with self.subTest(message=message), self.assertRaisesRegex(catalog.CatalogError, message):
                catalog.validate_catalog(value)

    def test_enabled_artifact_requires_exact_digest_and_reviewed_provider(self):
        value = sample()
        value['artifacts'][0]['sha256'] = None
        with self.assertRaises(catalog.CatalogError):
            catalog.validate_catalog(value)
        value = sample(); value['providers'][0]['status'] = 'candidate'
        with self.assertRaisesRegex(catalog.CatalogError, 'not verified and installable'):
            catalog.validate_catalog(value)

    def test_loader_rejects_symlink_and_oversized_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'catalog.json'; path.write_text('{}')
            link = Path(temp) / 'link.json'; link.symlink_to(path)
            with self.assertRaisesRegex(catalog.CatalogError, 'regular bounded file'):
                catalog.load_catalog(link)


if __name__ == '__main__':
    unittest.main()

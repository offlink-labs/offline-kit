"""Regional map estimates and selection using disposable offline catalogs."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_map13 import fixture
from offline_kit.maps.preview import annotate, storage_for, HEADROOM
from offline_kit.map_source_catalog import load_catalog
from offline_kit.web import create_app
from fastapi.testclient import TestClient


class PreviewTests(unittest.TestCase):
    def test_equivalent_and_non_equivalent_options(self):
        original = fixture()['artifacts'][0]
        other = dict(original, id='smaller', bytes=1100)
        partial = dict(original, id='partial', bytes=1000, coverage_match='overlap')
        disabled = dict(original, enabled=False, bytes=900)
        rows = annotate([original, other, partial, disabled], 10**9)
        self.assertEqual([r['id'] for r in rows if r['recommended']], ['smaller'])
        self.assertNotIn('recommended', original)
        for free in (None, HEADROOM + 2199):
            self.assertFalse(any(r['recommended'] for r in annotate([original, other], free)))
        other['capabilities'] = ['poi']
        self.assertFalse(any(r['recommended'] for r in annotate([other, original], 10**9)))

    def test_storage_counts_hard_links_once_and_expanded_zip_twice(self):
        item = fixture()['artifacts'][0]
        self.assertEqual(storage_for(item, 500), dict(installed_bytes=1200,
                         retained_bytes=2400, free_bytes=500,
                         install_required=HEADROOM+1200, download_required=HEADROOM+2400))
        archive = load_catalog()['artifacts'][0]
        expected = 2 * archive['inner_bytes']
        plan = storage_for(archive, None)
        self.assertEqual(plan['retained_bytes'], archive['bytes'] + expected)
        self.assertEqual(plan['install_required'], HEADROOM + expected)
        self.assertEqual(plan['download_required'], HEADROOM + plan['retained_bytes'])
        self.assertEqual(plan['installed_bytes'], archive['inner_bytes'])
        self.assertIsNone(storage_for(dict(archive, inner_bytes=0), 10**9))

    def test_unsupported_variants_never_recommended(self):
        item = fixture()['artifacts'][0]
        for changes in (dict(format='gpkg'), dict(format='osm.pbf'), dict(format='mbtiles'),
                        dict(renderer_profile='shortbread'), dict(installer_profile='pmtiles-v4'),
                        dict(max_bytes=2**31+1), dict(edition='../bad')):
            row, = annotate([dict(item, **changes)], 10**10)
            self.assertIsNone(row['storage'])
            self.assertTrue(row['compatibility_reason'])
            self.assertFalse(row['recommended'])

    def test_real_routes_recompute_workspace_space_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'config').mkdir()
            (root/'config/map-source-catalog.json').write_text(json.dumps(fixture()))
            client = TestClient(create_app(root, login_password='fixture-only'),
                                base_url='http://127.0.0.1',
                                headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='})
            prefix = '/api/maps/sources/'
            rows = client.get(prefix+'locations/test-place/artifacts').json()['artifacts']
            self.assertTrue(rows[0]['recommended'])
            self.assertGreater(rows[0]['storage']['free_bytes'], HEADROOM)
            self.assertIn('Conversion', rows[3]['compatibility_reason'])
            with patch('os.fstatvfs', side_effect=OSError):
                detail = client.get(prefix+'artifacts/test-map').json()
            self.assertIsNone(detail['storage']['free_bytes'])
            self.assertFalse(detail['recommended'])
            self.assertFalse((root/'knowledge/maps').exists())
            self.assertFalse((root/'maps/imports').exists())

import json
import unittest
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "maps" / "georgia-usa.geojson"

class MapFixtureTests(unittest.TestCase):
    def test_small_regional_fixture_has_local_provenance(self):
        data = json.loads(FIXTURE.read_text())
        feature = data["features"][0]
        self.assertEqual(data["type"], "FeatureCollection")
        self.assertEqual(feature["geometry"]["type"], "Point")
        self.assertTrue(feature["properties"]["fixture"])
        self.assertTrue(feature["properties"]["source_url"].startswith("https://"))

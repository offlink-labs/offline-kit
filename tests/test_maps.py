import contextlib
import importlib.util
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "scripts" / "maps.py"
spec = importlib.util.spec_from_file_location("offline_kit_maps", SRC)
maps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(maps)


class MapsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.map = self.root / "map.gpkg"
        con = sqlite3.connect(self.map)
        con.execute("CREATE TABLE points (fid INTEGER PRIMARY KEY, name TEXT)")
        con.execute("INSERT INTO points VALUES (1, 'Atlanta')")
        con.execute("CREATE VIRTUAL TABLE rtree_points_geom USING rtree(id,minx,maxx,miny,maxy)")
        con.execute("INSERT INTO rtree_points_geom VALUES (1,-84.4,-84.3,33.7,33.8)")
        con.commit(); con.close()
        self.registry = self.root / "regions.json"
        item = {"id":"fixture","name":"Fixture region","raw_path":str(self.root / "map.pbf"),"derived_path":str(self.map),"source_url":"https://example.invalid/map.pbf","source_page":"https://example.invalid/","license":"fixture","source_edition":"fixture-1","retrieved_at":"2026-11-11T00:00:00Z","raw_sha256":"a" * 64,"conversion_command":"fixture","converted_at":"2026-11-11T00:00:00Z","derived_sha256":"b" * 64}
        self.registry.write_text(json.dumps({"schema_version": 1, "attribution": "fixture", "regions": [item]}))

    def tearDown(self):
        self.tmp.cleanup()

    def invoke(self, *args):
        with mock.patch("sys.argv", ["maps.py", *args]), io.StringIO() as output, io.StringIO() as errors:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                code = maps.main()
            # Warnings on stderr must not be parsed as part of the JSON response.
            return code, output.getvalue() if code == 0 else output.getvalue() + errors.getvalue()

    def test_local_geopackage_name_query_includes_provenance(self):
        code, output = self.invoke("name", "Atlanta", "--region", "fixture", "--registry", str(self.registry))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["results"], [{"name": "Atlanta"}])
        self.assertEqual(json.loads(output)["provenance"]["region"], "fixture")

    def test_bbox_query_uses_rtree(self):
        code, output = self.invoke("bbox", "--region", "fixture", "--registry", str(self.registry), "--west", "-84.5", "--south", "33.6", "--east", "-84.2", "--north", "33.9")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["results"][0]["name"], "Atlanta")

    def test_invalid_bbox_and_missing_map_fail_closed(self):
        code, output = self.invoke("bbox", "--region", "fixture", "--registry", str(self.registry), "--west", "10", "--south", "0", "--east", "-10", "--north", "1")
        self.assertEqual(code, 1); self.assertIn("ordered", output)
        data = json.loads(self.registry.read_text()); data["regions"][0]["derived_path"] = str(self.root / "missing.gpkg")
        self.registry.write_text(json.dumps(data))
        code, output = self.invoke("name", "Atlanta", "--region", "fixture", "--registry", str(self.registry))
        self.assertEqual(code, 1); self.assertIn("missing", output)

    def test_unknown_region_fails_closed(self):
        code, output = self.invoke("name", "Atlanta", "--region", "unknown", "--registry", str(self.registry))
        self.assertEqual(code, 1); self.assertIn("unknown map region", output)

    def test_conversion_replaces_output_only_after_success(self):
        raw = self.root / "raw.pbf"; raw.write_bytes(b"fixture")
        output = self.root / "old.gpkg"; output.write_bytes(b"old")
        ogr = self.root / "ogr2ogr"; ogr.write_text("fixture")
        with mock.patch.object(maps, "QGIS_OGR", ogr), mock.patch.object(maps.subprocess, "run", side_effect=RuntimeError("fail")):
            with self.assertRaises(RuntimeError): maps.convert(raw, output)
        self.assertEqual(output.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()

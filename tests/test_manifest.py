"""Schema-v2 manifest validation and migration tests; no network or SSD writes."""
import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SRC = Path(__file__).resolve().parents[1] / "scripts" / "manifest.py"
SHIPPED_MANIFEST = Path(__file__).resolve().parents[1] / "config" / "library-packs.json"
spec = importlib.util.spec_from_file_location("offline_kit_manifest", SRC)
manifest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manifest)


def v1_fixture():
    return {
        "schema_version": 1,
        "packs": [{"id": "programming", "description": "Official docs", "files": [{
            "id": "python-docs", "url": "https://docs.python.org/3.12/docs.zip",
            "source_page": "https://docs.python.org/3.12/download.html",
            "path": "knowledge/programming/docs.zip", "max_mb": 60,
            "estimated_mb": 52, "refresh_days": 120, "license": "PSF",
            "format": "zip", "version": "3.12",
        }]}],
    }


class ManifestTests(unittest.TestCase):
    def test_shipped_manifest_is_schema_v2_and_valid(self):
        document = json.loads(SHIPPED_MANIFEST.read_text())
        self.assertEqual(document["schema_version"], 2)
        self.assertEqual(manifest.load_manifest(SHIPPED_MANIFEST), manifest.normalize(document))

    def test_v1_migration_is_pure_and_maps_units(self):
        original = v1_fixture()
        before = json.dumps(original, sort_keys=True)
        converted = manifest.normalize(original)
        source = converted["sources"][0]
        self.assertEqual(converted["schema_version"], 2)
        self.assertEqual(source["connector"], "direct_https")
        self.assertEqual(source["pack"], "programming")
        self.assertEqual(source["source_url"], original["packs"][0]["files"][0]["url"])
        self.assertEqual(source["destination"], "knowledge/programming/docs.zip")
        self.assertEqual(source["max_bytes"], 60_000_000)
        self.assertEqual(source["estimated_bytes"], 52_000_000)
        self.assertEqual(json.dumps(original, sort_keys=True), before)

    def test_valid_v2_is_returned_without_schema_downgrade(self):
        v2 = manifest.normalize(v1_fixture())
        self.assertEqual(manifest.normalize(copy.deepcopy(v2)), v2)

    def test_rejects_unsafe_or_duplicate_source_data(self):
        cases = [
            ("source_url", "http://example.com/file"),
            ("destination", "../escape"),
            ("max_bytes", 0),
            ("publisher_sha256", "not-a-digest"),
        ]
        for field, value in cases:
            with self.subTest(field=field):
                v2 = manifest.normalize(v1_fixture())
                v2["sources"][0][field] = value
                with self.assertRaises(manifest.ManifestError): manifest.normalize(v2)
        v2 = manifest.normalize(v1_fixture())
        duplicate = copy.deepcopy(v2["sources"][0]); duplicate["destination"] = "knowledge/other.txt"
        v2["sources"].append(duplicate)
        with self.assertRaisesRegex(manifest.ManifestError, "Duplicate source ID"):
            manifest.normalize(v2)

    def test_rejects_missing_required_fields_and_unsupported_connectors(self):
        v2 = manifest.normalize(v1_fixture())
        del v2["sources"][0]["license"]
        with self.assertRaisesRegex(manifest.ManifestError, "missing required"):
            manifest.normalize(v2)
        v2 = manifest.normalize(v1_fixture())
        v2["sources"][0]["connector"] = "ftp"
        with self.assertRaisesRegex(manifest.ManifestError, "Unsupported connector"):
            manifest.normalize(v2)
        v2 = manifest.normalize(v1_fixture())
        v2["sources"][0]["source_url"] = "https://user:password@example.invalid/file"
        with self.assertRaisesRegex(manifest.ManifestError, "credential-free HTTPS"):
            manifest.normalize(v2)

    def test_accepts_a_nonempty_source_notice_and_rejects_an_empty_one(self):
        v2 = manifest.normalize(v1_fixture())
        v2["sources"][0]["notice"] = "Verify publication date before use."
        self.assertEqual(manifest.normalize(v2)["sources"][0]["notice"], "Verify publication date before use.")
        v2["sources"][0]["notice"] = ""
        with self.assertRaisesRegex(manifest.ManifestError, "notice must be"):
            manifest.normalize(v2)

    def test_source_dates_require_timezone(self):
        v2 = manifest.normalize(v1_fixture())
        v2['sources'][0]['verified_at'] = '2026-11-11T12:00:00Z'
        v2['sources'][0]['published_at'] = '2026-01-01T00:00:00+00:00'
        self.assertEqual(manifest.normalize(v2)['sources'][0]['verified_at'], '2026-11-11T12:00:00Z')
        v2['sources'][0]['published_at'] = '2026-11-12T00:00:00Z'
        with self.assertRaisesRegex(manifest.ManifestError, 'published_at cannot be later than verified_at'):
            manifest.normalize(v2)
        v2['sources'][0]['verified_at'] = '2026-11-11'
        with self.assertRaisesRegex(manifest.ManifestError, 'timezone'):
            manifest.normalize(v2)

    def test_migration_write_is_explicit_and_in_place_is_reversible(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "library-packs.json"
            original = json.dumps(v1_fixture(), indent=2) + "\n"
            path.write_text(original)
            with self.assertRaisesRegex(manifest.ManifestError, "requires --backup"):
                manifest.write_migration(path, path)
            manifest.write_migration(path, path, backup=True)
            self.assertEqual((Path(str(path) + ".v1.bak")).read_text(), original)
            self.assertEqual(json.loads(path.read_text())["schema_version"], 2)

    def test_malformed_json_reports_a_manifest_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.json"; path.write_text("{bad")
            with self.assertRaisesRegex(manifest.ManifestError, "Malformed manifest JSON"):
                manifest.load_manifest(path)


if __name__ == "__main__":
    unittest.main()

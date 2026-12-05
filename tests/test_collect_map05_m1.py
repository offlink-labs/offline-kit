"""Safety checks for MAP-05's read-only M1 inventory collector."""
import sys
import plistlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from collect_map05_m1 import package_record, volume


class PackageInventoryTests(unittest.TestCase):
    def test_volume_queries_mount_point_for_nested_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            mount = Path(tmp).resolve()
            checkout = mount / "checkout"
            checkout.mkdir()
            disk_info = plistlib.dumps({"MountPoint": str(mount), "VolumeUUID": "fixture"})
            with patch.object(Path, "is_mount", lambda path: path == mount), patch(
                "collect_map05_m1.subprocess.check_output", return_value=disk_info
            ) as query:
                self.assertTrue(volume(checkout)["root_on_reported_volume"])
                self.assertEqual(query.call_args.args[0][-1], str(mount))

    def test_refuses_symlink_and_unconfined_package_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside.sqlite"
            outside.write_bytes(b"private")
            folder = root / "maps/packages/gazetteer/edition"
            folder.mkdir(parents=True)
            (folder / "places.sqlite").symlink_to(outside)
            item = {"path": "maps/packages/gazetteer/edition/places.sqlite",
                    "bytes": 7, "sha256": "not-important"}
            self.assertEqual(package_record(root, item)["state"], "unsafe_symlink")
            item["path"] = "maps/packages/../outside.sqlite"
            with self.assertRaises(ValueError):
                package_record(root, item)


class EditionGateTests(unittest.TestCase):
    def setUp(self):
        import json
        from collect_map05_m1 import FIXTURE
        self.fixture = json.loads(FIXTURE.read_text())
        self.package = {"state": "verified", "expected_bytes": 100, "actual_bytes": 100}
        self.budgets = {"max_results": 10}
        for scope in ("global", "regional"):
            for key in ("index_bytes", "warm_p95_ms", "peak_rss_delta_bytes"):
                self.budgets[f"{scope}_{key}"] = 100
        self.report = {
            "active_regional": {"region": "pt-lisbon-addresses", "edition": self.fixture["edition"],
                                "sha256": self.fixture["sha256"], "state": "verified",
                                "bytes": 100, "recovery": None},
            "checks": [{"scope": scope, "query": case["q"], "passed": True, "status": 200,
                        "actual_ids": case["ids"], "first_result": case.get("first_result")}
                       for scope in ("global", "regional") for case in self.fixture[scope]],
            "scope_measurements": {scope: {"warm_requests": 30, "warm_p95_ms": 100,
                                           "peak_growth_upper_bound_bytes": 100}
                                   for scope in ("global", "regional")}}

    def errors(self):
        from collect_map05_m1 import api_gate_failures
        return api_gate_failures(self.report, self.fixture, self.budgets, self.package, self.package)

    def test_installed_edition_must_also_be_serving(self):
        self.assertEqual(self.errors(), [])
        self.report["active_regional"]["edition"] = "m4-2026-11-11-v3"
        self.assertIn(f"Search API did not serve the verified Lisbon edition {self.fixture['edition']}",
                      self.errors())

    def test_rejects_previous_seixal_and_rossio_results_despite_passing_flags(self):
        old_results = {"Seixal": "pt-lisbon-addresses:point:1113256115",
                       "Rossio": "pt-lisbon-addresses:point:1122508364"}
        for check in self.report["checks"]:
            if check["scope"] == "regional" and check["query"] in old_results:
                check["actual_ids"] = [old_results[check["query"]], *check["actual_ids"]]
        self.assertCountEqual(self.errors(),
                              ["Unexpected first result for Seixal", "Unexpected first result for Rossio"])

    def test_rossio_square_must_be_reported_as_alias(self):
        rossio = next(check for check in self.report["checks"] if check["query"] == "Rossio")
        rossio["first_result"] = {**rossio["first_result"], "match": "exact"}
        self.assertEqual(self.errors(), ["Unexpected first result details for Rossio"])

    def test_reports_every_failed_gate(self):
        self.report["checks"].pop()
        self.report["checks"][0]["actual_ids"] = ["x"] * 11
        self.report["scope_measurements"]["regional"]["peak_growth_upper_bound_bytes"] = 101
        self.report["scope_measurements"]["global"]["warm_p95_ms"] = 101
        self.budgets["global_index_bytes"] = 99
        self.assertEqual(len(self.errors()), 5)

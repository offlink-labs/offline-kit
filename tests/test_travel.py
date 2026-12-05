import contextlib
from datetime import datetime, timezone
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1] / "scripts" / "travel.py"
spec = importlib.util.spec_from_file_location("offline_kit_travel", SRC)
travel = importlib.util.module_from_spec(spec); spec.loader.exec_module(travel)

RECORD = {"country_code":"US","city":"Atlanta","name":"Fixture consulate","type":"consulate","address":"1 Fixture Way","phone_e164":"+14045550123","source_url":"https://example.invalid/fixture","verified_at":"2026-11-01T00:00:00Z","valid_until":"2026-12-01T00:00:00Z","notes":"Fixture only."}

class TravelTests(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.TemporaryDirectory(); self.path = Path(self.tmp.name) / "records.json"
    def tearDown(self): self.tmp.cleanup()
    def invoke(self, *args):
        with mock.patch("sys.argv", ["travel.py", *args]), io.StringIO() as output, contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            # Exercise current, expired and future records against the fixture timeline.
            with mock.patch.object(travel.dt, "datetime", wraps=datetime) as clock:
                clock.now.return_value = datetime(2026, 11, 15, tzinfo=timezone.utc)
                return travel.main(), output.getvalue()
    def write(self, records): self.path.write_text(json.dumps({"schema_version": 1, "records": records}))
    def test_current_verified_record_queries_offline(self):
        self.write([RECORD]); code, output = self.invoke("query", "--input", str(self.path), "--country", "US")
        self.assertEqual(code, 0); self.assertIn("Fixture consulate", output); self.assertIn("source_url", output); self.assertIn("verification_age_days", output)
    def test_expired_record_fails_closed(self):
        old = dict(RECORD, valid_until="2026-11-02T00:00:00Z"); self.write([old])
        code, output = self.invoke("query", "--input", str(self.path)); self.assertEqual(code, 1); self.assertIn("No current verified", output)
    def test_rejects_missing_provenance(self):
        invalid = dict(RECORD); del invalid["verified_at"]; self.write([invalid])
        code, output = self.invoke("validate", "--input", str(self.path)); self.assertEqual(code, 1); self.assertIn("schema", output)
    def test_rejects_undated_and_overlong_verification_windows(self):
        self.write([dict(RECORD, verified_at="2026-11-01T00:00:00")])
        code, output = self.invoke("validate", "--input", str(self.path))
        self.assertEqual(code, 1); self.assertIn("timezone", output)
        self.write([dict(RECORD, valid_until="2027-11-01T00:00:00Z")])
        code, output = self.invoke("validate", "--input", str(self.path))
        self.assertEqual(code, 1); self.assertIn("90 days", output)
    def test_future_verification_does_not_make_record_current(self):
        self.write([dict(RECORD, verified_at="2099-01-01T00:00:00Z", valid_until="2099-02-01T00:00:00Z")])
        code, output = self.invoke("query", "--input", str(self.path))
        self.assertEqual(code, 1); self.assertIn("No current verified", output)
        code, output = self.invoke("status", "--input", str(self.path))
        self.assertEqual(code, 1); self.assertIn("STALE: US/Atlanta", output)
    def test_status_displays_source_and_fails_when_only_stale(self):
        self.write([dict(RECORD, valid_until="2026-11-02T00:00:00Z")])
        code, output = self.invoke("status", "--input", str(self.path))
        self.assertEqual(code, 1); self.assertIn("STALE: US/Atlanta", output); self.assertIn("https://example.invalid", output)

    def test_allows_reviewed_local_emergency_short_code_only(self):
        emergency = dict(RECORD, type="emergency", emergency_short_code="911")
        self.write([emergency]); code, output = self.invoke("validate", "--input", str(self.path))
        self.assertEqual(code, 0); self.assertIn("VALID", output)
        self.write([dict(emergency, emergency_short_code="call-now")])
        code, output = self.invoke("validate", "--input", str(self.path))
        self.assertEqual(code, 1); self.assertIn("short_code", output)
    def test_import_is_atomic_and_refuses_overwrite(self):
        self.write([RECORD]); target = Path(self.tmp.name) / "target.json"
        code, _ = self.invoke("import", "--input", str(self.path), "--output", str(target)); self.assertEqual(code, 0)
        code, output = self.invoke("import", "--input", str(self.path), "--output", str(target)); self.assertEqual(code, 1); self.assertIn("refusing", output)

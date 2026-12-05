"""Exercise the interactive launcher using a disposable volume and simulated collectors."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import run_m1_maps_r7 as guide


TEMPLATES = Path(__file__).resolve().parents[1] / "docs/maps/m1-handoff/r7"


class GuidedLauncherTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.bundle = self.root / "ssd/M1-maps-r7"
        self.bundle.mkdir(parents=True)
        self.kit = self.bundle / "MAP-02"
        self.kit.mkdir()
        self.repo = self.bundle / "checkout"
        for name in ("RESULTS-INDEX.md", "OPERATOR-CHECKLIST.md"):
            shutil.copyfile(TEMPLATES / name, self.bundle / name)
        (self.kit / "manual-results.template.json").write_text("{}")
        for attr, value in (("SSD", self.bundle.parent), ("BUNDLE", self.bundle),
                            ("SESSION_PARENT", self.root)):
            change = patch.object(guide, attr, value)
            change.start()
            self.addCleanup(change.stop)
        self.approved = True
        self.commands = []

    def system_output(self, args, **kwargs):
        if args[0] == "/bin/bash":
            return json.dumps(dict(REPO=str(self.repo), KIT=str(self.kit), PY="python",
                                   NODE="node", V4="v4", CHROME_PATH="chrome")).encode()
        if args[0] == "git":
            return guide.BUILD
        self.assertEqual(args[0], "sysctl")
        return "Apple M1" if args[-1] == "machdep.cpu.brand_string" else str(8 * 1024**3)

    def simulated_run(self, session, label, args, **kwargs):
        self.commands.append(label)
        evidence = self.repo / "docs/evidence/maps"
        evaluation = evidence / "map03/m1/attempt/evaluation.json"
        reports = {
            "MAP01": [(evidence / "map01/m1/attempt/preflight.json", {}),
                      (evidence / "map01/m1/attempt/browser.json", {"m1AcceptancePassed": True})],
            "MAP02": [(self.kit / "evidence/attempt/m1-report.json", {"automated_passed": True})],
            "MAP03-run": [(evaluation, {"technical_passed": True})],
            "MAP03-resume": [(evaluation, {
                "resume_technical": {"technical_passed": True},
                "remount": {"volume_uuid_matches": True, "mount_loss_and_recovery_passed": True},
                "phase_status": "passed" if self.approved else "incomplete", "passed": self.approved,
            })],
            "MAP05-api": [(session.path / "api.json", {"api_evaluator": {"passed": True}})],
            "MAP05-browser": [(session.path / "browser.json", {"browserChecksPassed": True})],
            "MAP05-keyboard": [(session.path / "keyboard.json", {"passed": True})],
            "MAP05-recovery": [(session.path / "recovery.json", {"passed": True})],
        }
        for path, report in reports.get(label, []):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(report))
        return int(label == "MAP03-resume" and not self.approved)

    def run_flow(self):
        self.addCleanup(os.chdir, os.getcwd())
        with patch.dict(os.environ), patch.object(sys.stdin, "isatty", return_value=True), \
             patch.object(guide, "volume_id", return_value="fixture-uuid"), \
             patch.object(guide, "ask", return_value=""), patch.object(guide, "confirm"), \
             patch.object(guide, "verdict", return_value="Pass"), \
             patch.object(guide.subprocess, "check_output", side_effect=self.system_output), \
             patch.object(guide.Session, "run", autospec=True, side_effect=self.simulated_run):
            guide.main()
        archived, = (self.bundle / "results").glob("*/RESULTS-INDEX.md")
        self.assertEqual(archived.read_bytes(), (self.root / archived.parent.name / archived.name).read_bytes())
        return archived.read_text()

    def test_run_archives_index_and_runs_gates_in_order(self):
        index = self.run_flow()
        self.assertEqual([name for name in self.commands if name.startswith("MAP")], [
            "MAP02-preflight", "MAP01", "MAP02", "MAP02-restored-preflight", "MAP03-run",
            "MAP03-eject", "MAP03-resume", "MAP05-api", "MAP05-browser", "MAP05-keyboard", "MAP05-recovery",
        ])
        self.assertNotIn("| Unrun |", index)
        self.assertIn("| MAP-03 | Pass |", index)
        self.assertIn("| MAP-05 | Pass |", index)

    def test_pending_distribution_decision_is_incomplete(self):
        self.approved = False
        self.assertIn("| MAP-03 | Incomplete |", self.run_flow())

    def test_failed_command_keeps_output_and_exit_code(self):
        session = guide.Session()
        self.assertEqual(session.run("sample", ["/bin/sh", "-c", "echo simulated; exit 7"]), 7)
        self.assertIn("Exit 7", session.index.read_text())
        self.assertEqual((session.path / "01-sample.log").read_text(), "simulated\n")


if __name__ == "__main__":
    unittest.main()

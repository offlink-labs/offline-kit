"""Exercise the actual archive gate with a freshly built manual and offline Chrome."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = """
from pathlib import Path
import sys
import shutil
from scripts import package_ui_bundle as pack
fixture = Path(sys.argv[1])
pack.ROOT = fixture.parent
pack.OUTPUT = Path(sys.argv[2])
pack.DIST = fixture / 'ui'
pack.build_manual = lambda target: shutil.copytree(fixture / 'manual', target)
pack._notices = lambda: b'fixture notice'
pack.main()
"""


class ManualReleaseGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.baseline = Path(directory.name).resolve() / "manual"
        subprocess.run(["make", "manual", f"MANUAL_OUTPUT={cls.baseline}"], cwd=ROOT, check=True)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.fixture = self.root / "bundle inputs"
        self.manual = self.fixture / "manual"
        shutil.copytree(self.baseline, self.manual)
        ui = self.fixture / "ui"
        ui.mkdir()
        (ui / "index.html").write_text("<title>Test UI</title>")
        self.output = self.root / "release.tar.gz"

    def archive(self):
        return subprocess.run([sys.executable, "-c", ARCHIVE, str(self.fixture), str(self.output)],
                              cwd=ROOT, capture_output=True, text=True, timeout=90)

    def assert_blocked(self, diagnostic):
        result = self.archive()
        self.assertNotEqual(result.returncode, 0, "A broken manual passed the release gate")
        self.assertIn(diagnostic, result.stderr, result.stdout + result.stderr)
        self.assertEqual(set(self.root.iterdir()), {self.fixture}, "Release or staging files remain")

    def test_healthy_manual_is_published(self):
        result = self.archive()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.output.is_file())

    def test_chapter_missing_restore_command_blocks_release(self):
        page = self.manual / "restore.html"
        content = page.read_text()
        self.assertIn("backup-restore", content)
        page.write_text(content.replace("backup-restore", "command-removed"))
        self.assert_blocked("Missing required content in restore: make backup-restore")

    def test_dead_local_link_blocks_release(self):
        page = self.manual / "first-run.html"
        content = page.read_text()
        self.assertIn("</body>", content)
        page.write_text(content.replace("</body>", '<a href="missing-guide.html">Guide</a></body>'))
        self.assert_blocked("Invalid packaged link:")

    def test_missing_sidebar_route_blocks_release(self):
        page = self.manual / "index.html"
        content = page.read_text()
        self.assertIn('href="restore.html"', content)
        page.write_text(content.replace('href="restore.html"', 'href="commands.html"'))
        self.assert_blocked("Missing chapter navigation: restore")

    def test_missing_legacy_setup_bookmark_blocks_release(self):
        (self.manual / "cli-setup.html").unlink()
        self.assert_blocked("Missing handbook bookmark: cli-setup")

    def test_plain_text_specialist_reference_blocks_release(self):
        page = self.manual / "commands.html"
        content = page.read_text()
        self.assertIn('href="content-contracts.html"', content)
        page.write_text(content.replace('href="content-contracts.html"',
                                        'data-reference="content-contracts.html"'))
        self.assert_blocked("Missing specialist destination: commands -> content-contracts.html")

    def test_plain_text_reader_reference_blocks_release(self):
        page = self.manual / "search-coverage.html"
        content = page.read_text()
        self.assertIn('href="reader-contract.html"', content)
        page.write_text(content.replace('href="reader-contract.html"',
                                        'data-reference="reader-contract.html"'))
        self.assert_blocked("Missing specialist destination: search-coverage -> reader-contract.html")

    def test_plain_text_measurement_reference_blocks_release(self):
        page = self.manual / "specialist-tests.html"
        content = page.read_text()
        self.assertIn('href="measurement-record.html"', content)
        page.write_text(content.replace('href="measurement-record.html"',
                                        'data-reference="measurement-record.html"'))
        self.assert_blocked("Missing specialist destination: specialist-tests -> measurement-record.html")

    def test_plain_text_release_policy_blocks_release(self):
        page = self.manual / "release-acceptance.html"
        content = page.read_text()
        href = 'href="references/config/release-acceptance.json"'
        self.assertIn(href, content)
        page.write_text(content.replace(href, 'data-reference="policy"'))
        self.assert_blocked("Missing task input: release-acceptance -> references/config/release-acceptance.json")

    def test_changed_trial_plan_blocks_release(self):
        plan = self.manual / "references/docs/evidence/releases/v0.1.0-alpha.6-rc.1/local-trial/TEST-PLAN.md"
        plan.write_text("Replaced trial plan")
        self.assert_blocked("Changed attachment: docs/evidence/releases/v0.1.0-alpha.6-rc.1/local-trial/TEST-PLAN.md")

    def test_empty_search_index_blocks_release(self):
        index = self.manual / "searchindex.js"
        self.assertGreater(index.stat().st_size, 0)
        index.write_text("")
        self.assert_blocked("Offline search did not return the restore chapter")


if __name__ == "__main__":
    unittest.main()

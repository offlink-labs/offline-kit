"""Fresh-install Ollama coexistence checks, using only mocked processes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BOOTSTRAP = Path(__file__).resolve().parents[1] / "bootstrap.sh"


class OllamaCoexistenceTests(unittest.TestCase):
    def run_preflight(self, scenario):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "bootstrap.sh"
            script.write_text(BOOTSTRAP.read_text().split('case "$MODE" in')[0])
            harness = '''
source "$TEST_BOOTSTRAP"
server_active() { [[ "$SCENARIO" == foreign_api ]]; }
server_ours() { [[ "$SCENARIO" == legacy && "${2:-}" == 127.0.0.1:11434 ]]; }
lsof() {
  case "$*" in
    *11434*) echo "Host listener must not be queried" >&2; exit 99 ;;
    *11435*) [[ "$SCENARIO" == foreign_tcp ]] ;;
    *) exit 98 ;;
  esac
}
kill() { echo "Unexpected signal" >&2; exit 97; }
check_ollama_port
printf '%s\\n' "$OLLAMA_HOST"
'''
            return subprocess.run(
                ["/bin/bash", "-c", harness],
                env={**os.environ, "TEST_BOOTSTRAP": str(script), "SCENARIO": scenario},
                capture_output=True, text=True, timeout=5,
            )

    def test_host_port_does_not_block_setup(self):
        result = self.run_preflight("host_only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("127.0.0.1:11435", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_foreign_dedicated_listener_is_not_stopped(self):
        for scenario in ("foreign_api", "foreign_tcp"):
            with self.subTest(scenario=scenario):
                result = self.run_preflight(scenario)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("no process was stopped", result.stderr)
                self.assertNotIn("Unexpected signal", result.stderr)

    def test_legacy_owned_process_requires_explicit_stop(self):
        result = self.run_preflight("legacy")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("bootstrap.sh stop", result.stderr)

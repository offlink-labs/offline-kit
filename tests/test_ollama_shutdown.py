"""Bootstrap shutdown ordering with simulated PIDs/signals; no real services."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BOOTSTRAP = Path(__file__).resolve().parents[1] / 'bootstrap.sh'


class OllamaShutdownTests(unittest.TestCase):
    def run_shutdown(self, stays_alive):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / 'bootstrap.sh'
            script.write_text(BOOTSTRAP.read_text().split('case "$MODE" in')[0])
            (root / 'runtime').mkdir()
            pidfile = root / 'runtime/ollama.pid'
            pidfile.write_text('999991\n')
            harness = '''source "$TEST_BOOTSTRAP"
server_ours() { return 0; }
require_ssd() { return 0; }
check_mount() { return 0; }
checks=0
kill() {
  if [[ "$1" == -0 ]]; then
    checks=$((checks+1))
    [[ "$STAYS_ALIVE" == 1 || "$checks" -lt 3 ]]
  else
    [[ "$1" == 999991 ]] || exit 99
    echo signal
  fi
}
sleep() { echo waiting; }
stop
'''
            result = subprocess.run(['/bin/bash', '-c', harness], capture_output=True, text=True,
                env={**os.environ, 'TEST_BOOTSTRAP': str(script), 'STAYS_ALIVE': str(int(stays_alive))},
                timeout=5)
            return result, pidfile.read_text() if pidfile.exists() else None

    def test_ownership_rejects_reused_foreign_or_misbound_pid(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'User Kit [2]'
            root.mkdir()
            script = root / 'bootstrap.sh'
            script.write_text(BOOTSTRAP.read_text().split('case "$MODE" in')[0])
            (root / 'runtime').mkdir()
            (root / 'runtime/ollama.pid').write_text('999991\n')
            harness = '''source "$TEST_BOOTSTRAP"
kill() { [[ "$1" == -0 ]]; }
ps() {
  case "$*" in
    "-p 999991 -o uid=")
      if [[ "$SCENARIO" == other_user ]]; then echo 999999; else id -u; fi;;
    "-p 999991 -o comm=") echo /Applications/Ollama.app/Contents/Resources/ollama;;
    "-p 999991 -o command=")
      if [[ "$SCENARIO" == substring ]]; then echo 'sh -c ollama serve'; else echo 'ollama serve'; fi;;
    "eww -p 999991 -o command=")
      local store="$OLLAMA_MODELS" host="$OLLAMA_HOST"
      [[ "$SCENARIO" != wrong_store ]] || store=/another/models
      [[ "$SCENARIO" != store_prefix ]] || store="$store extra"
      [[ "$SCENARIO" != wrong_bind ]] || host=0.0.0.0:11434
      [[ "$SCENARIO" != hidden_environment ]] || return 1
      echo "ollama serve OLLAMA_MODELS=$store OLLAMA_HOST=$host PATH=/usr/bin";;
  esac
}
server_ours
'''
            for scenario in ('owned', 'other_user', 'substring', 'wrong_store', 'store_prefix', 'wrong_bind', 'hidden_environment'):
                with self.subTest(scenario=scenario):
                    result = subprocess.run(['/bin/bash', '-c', harness],
                        env={**os.environ, 'TEST_BOOTSTRAP': str(script), 'SCENARIO': scenario},
                        capture_output=True, text=True, timeout=5)
                    self.assertEqual(result.returncode == 0, scenario == 'owned', result.stderr)

    def test_unmounted_checkout_cannot_create_runtime_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / 'bootstrap.sh'
            script.write_text(BOOTSTRAP.read_text().split('case "$MODE" in')[0])
            (root / 'scripts').mkdir()
            (root / 'scripts/ssd_mount.sh').write_text((BOOTSTRAP.parent / 'scripts/ssd_mount.sh').read_text())
            result = subprocess.run(['/bin/bash', '-c', 'source "$TEST_BOOTSTRAP"; folders'],
                env={**os.environ, 'TEST_BOOTSTRAP': str(script)},
                capture_output=True, text=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('mounted /Volumes/<volume>', result.stderr)
            for name in ('runtime', 'logs', 'models', 'cache', 'projects', 'index'):
                self.assertFalse((root / name).exists())

    def test_stop_waits_for_exit_before_removing_pid(self):
        result, pid = self.run_shutdown(False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count('signal'), 1)
        self.assertEqual(result.stdout.count('waiting'), 2)
        self.assertIsNone(pid)

    def test_slow_shutdown_fails_and_preserves_pid_for_retry(self):
        result, pid = self.run_shutdown(True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout.count('signal'), 1)
        self.assertEqual(result.stdout.count('waiting'), 15)
        self.assertIn('still shutting down', result.stderr)
        self.assertEqual(pid, '999991\n')


if __name__ == '__main__':
    unittest.main()

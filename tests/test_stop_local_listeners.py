"""Stop-command ownership checks with fake listeners; no real processes are signaled."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / 'scripts/stop_local_listeners.sh'


class StopLocalListenersTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'kit with spaces'
        (self.root / 'scripts').mkdir(parents=True)
        shutil.copy2(SOURCE, self.root / 'scripts/stop_local_listeners.sh')
        (self.root / 'scripts/ssd_mount.sh').write_text(
            'resolve_volume() { :; }\n'
            'mount_identity() { if [[ "$FAKE_SCENARIO" == changed_mount && '
            '-f "$FAKE_STATE/ui_stopped" ]]; then echo changed; '
            'else echo fixture-mount; fi; }\n'
            'check_mount() { [[ "$(mount_identity)" == "$EXPECTED_MOUNT" ]]; }\n')
        self.bin = Path(self.temp.name) / 'bin'
        self.bin.mkdir()
        for name, content in {
            'lsof': '''#!/bin/bash
case "$*" in
  *'-d cwd -Fn'*) printf 'p101\\nfcwd\\nn%s\\n' "$FAKE_ROOT"; exit 0 ;;
  *'-iTCP:8011'*)
    [[ ! -f "$FAKE_STATE/ui_stopped" ]] || exit 1
    [[ "$*" != *'-Fpn'* ]] || printf 'p101\\nn127.0.0.1:8011\\n'
    exit 0 ;;
  *'-iTCP:11434'*)
    [[ ! -f "$FAKE_STATE/ollama_stopped" ]] || exit 1
    [[ "$*" != *'-Fpn'* ]] || printf 'p201\\nn127.0.0.1:11434\\n'
    exit 0 ;;
esac
exit 1
''',
            'ps': '''#!/bin/bash
case "$*" in
  '-p 101 -o uid='|'-p 201 -o uid='|'-p 202 -o uid=') /usr/bin/id -u ;;
  '-p 101 -o command=')
    if [[ "$FAKE_SCENARIO" == foreign_ui ]]; then echo '/other/python -m uvicorn offline_kit.web:app --host 127.0.0.1 --port 8011';
    elif [[ "$FAKE_SCENARIO" == owned_cli ]]; then echo "$FAKE_ROOT/projects/offline-lab/.venv/bin/python -m offline_kit.cli_server --port 8011";
    else echo "$FAKE_ROOT/projects/offline-lab/.venv/bin/python -m uvicorn offline_kit.web:app --host 127.0.0.1 --port 8011"; fi ;;
  '-p 201 -o command=')
    if [[ "$FAKE_SCENARIO" == foreign_ollama ]]; then echo '/other/ollama serve';
    else echo '/Applications/Ollama.app/Contents/Resources/ollama serve'; fi ;;
  '-p 201 -o ppid=') echo 202 ;;
  '-p 202 -o comm=') echo '/Applications/Ollama.app/Contents/MacOS/Ollama' ;;
  '-p 202 -o command=') echo '/Applications/Ollama.app/Contents/MacOS/Ollama hidden' ;;
esac
''',
        }.items():
            path = self.bin / name
            path.write_text(content)
            path.chmod(0o755)
        self.state = Path(self.temp.name) / 'state'
        self.state.mkdir()
        self.signals = self.state / 'signals'
        self.bash_env = Path(self.temp.name) / 'bash_env'
        self.bash_env.write_text('kill() { if [[ "$1" == -0 ]]; then [[ ! -f "$FAKE_STATE/ui_stopped" ]]; return; fi; '
                                 'printf "%s\\n" "$*" >> "$FAKE_SIGNALS"; '
                                 'case "$2" in 101) touch "$FAKE_STATE/ui_stopped";; '
                                 '202) touch "$FAKE_STATE/ollama_stopped";; esac; }\n')

    def run_stop(self, scenario='owned'):
        return subprocess.run(['/bin/bash', str(self.root / 'scripts/stop_local_listeners.sh')],
            env={**os.environ, 'PATH': f'{self.bin}:/usr/bin:/bin',
                 'BASH_ENV': str(self.bash_env), 'FAKE_ROOT': str(self.root.resolve()),
                 'FAKE_STATE': str(self.state), 'FAKE_SIGNALS': str(self.signals),
                 'FAKE_SCENARIO': scenario}, capture_output=True, text=True, timeout=5)

    def test_stops_only_identified_ui_leaving_desktop_app_running(self):
        result = self.run_stop()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.signals.read_text().splitlines(), ['-TERM 101'])

    def test_stops_the_cli_process_that_also_owns_the_reader(self):
        result = self.run_stop('owned_cli')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.signals.read_text().splitlines(), ['-TERM 101'])

    def test_foreign_ui_blocks_signals(self):
        result = self.run_stop('foreign_ui')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('not this checkout', result.stderr)
        self.assertFalse(self.signals.exists())

    def test_foreign_ollama_is_left_running(self):
        result = self.run_stop('foreign_ollama')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.signals.read_text().splitlines(), ['-TERM 101'])
        self.assertFalse((self.state / 'ollama_stopped').exists())

    def test_mount_change_prevents_second_signal(self):
        result = self.run_stop('changed_mount')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.signals.read_text().splitlines(), ['-TERM 101'])

    def test_no_listeners_is_idempotent(self):
        (self.state / 'ui_stopped').touch()
        (self.state / 'ollama_stopped').touch()
        result = self.run_stop()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.signals.exists())


if __name__ == '__main__':
    unittest.main()

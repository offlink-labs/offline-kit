"""Ejection orchestration uses fake services and diskutil, never the real drive."""
import os
import shlex
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/eject_offline.sh'
HOME_MAKEFILE = SCRIPT.parents[1] / 'config/home.Makefile'


class HomeEjectTests(unittest.TestCase):
    def test_shortcut_handles_mount_state_and_propagates_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            volume = base / 'SSD'
            toolkit = volume / 'offline-kit/Makefile'
            wrapper = base / 'Makefile'
            wrapper.write_text(HOME_MAKEFILE.read_text().replace('/Volumes/OFFLINE-KIT', str(volume)))

            def run(target='eject', file=None):
                args = ['make', '--no-print-directory', '-f', str(wrapper), target]
                if file is not None:
                    args.append('FILE=' + str(file))
                return subprocess.run(args, cwd=base, capture_output=True, text=True, timeout=10)

            absent = run()
            self.assertEqual(absent.returncode, 0, absent.stderr)
            self.assertIn('Nothing to eject', absent.stdout)
            volume.mkdir()
            missing = run()
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn('Ejection was not attempted', missing.stderr)
            toolkit.parent.mkdir()
            toolkit.write_text('eject-release-ai-helpers:\n\t@echo VERIFIED_HELPER_CLEANUP_AND_EJECT\n')
            for target in ('eject', 'eject-release-ai-helpers'):
                result = run(target)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('VERIFIED_HELPER_CLEANUP_AND_EJECT', result.stdout)
            missing_override = run(file=base / 'missing')
            self.assertNotEqual(missing_override.returncode, 0)
            toolkit.write_text('eject-release-ai-helpers:\n\t@echo BUSY_DRIVE >&2\n\t@exit 1\n')
            busy = run()
            self.assertNotEqual(busy.returncode, 0)
            self.assertIn('BUSY_DRIVE', busy.stderr)
            self.assertNotIn('Nothing to eject', busy.stdout)

class EjectTests(unittest.TestCase):
    def run_fixture(self, busy=False, parent=False, helper=None, release=False, make_target=None, keep=False, real_bootstrap=False, stop_fails=False, volume_name="SSD", mount_change=None, login_busy=False, shell_moves=False):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            volume = base / volume_name
            root = volume / 'offline-kit'
            (root / 'scripts').mkdir(parents=True)
            (root / 'bootstrap.sh').write_text('echo stop >> "$EVENTS"\n')
            if mount_change in ('after_stop', 'workspace_after_stop'):
                with (root / 'bootstrap.sh').open('a') as stream:
                    stream.write('touch "$MOUNT_CHANGED"\n')
            if stop_fails:
                (root / 'bootstrap.sh').write_text('echo stop >> "$EVENTS"\nexit 1\n')
            if real_bootstrap:
                (root / 'bootstrap.sh').write_text((SCRIPT.parents[1] / 'bootstrap.sh').read_text())
            script = root / 'scripts/eject_offline.sh'
            script.write_text(SCRIPT.read_text())
            (root / 'scripts/ssd_mount.sh').write_text(
                (SCRIPT.parent / 'ssd_mount.sh').read_text().replace('VOLUMES_DIR=/Volumes', 'VOLUMES_DIR=' + shlex.quote(str(base))))
            if helper:
                # Signals are recorded, never sent to real processes.
                script.write_text(script.read_text().replace('set -euo pipefail', '''set -euo pipefail
kill() {
  if [[ "$1" == -TERM ]]; then echo "term $2" >> "$EVENTS"; return 0; fi
  if [[ "$1" == -HUP ]]; then echo "hup $2" >> "$EVENTS"; return 0; fi
  return 1
}'''))
            commands = base / 'bin'
            commands.mkdir()
            mocks = {'ps': 'exit 0', 'sleep': 'exit 0',
                     'lsof': 'printf "%s\\n" "n$TEST_VOLUME"' if parent else 'exit 0',
                     'diskutil': '''if [ "$1" = info ]; then
  [ "$MOUNT_CHANGE" != absent ] || exit 1
  echo fixture-plist
else
  [ "$*" = "eject disk99s1" ] || exit 98
  echo eject >> "$EVENTS"
  [ "$MOUNT_CHANGE" != retry ] || touch "$MOUNT_CHANGED"
  exit ''' + ('1' if busy else '0') + '\nfi',
                     'plutil': '''cat >/dev/null
case "$2" in
 MountPoint) printf '%s\\n' "$TEST_VOLUME";;
 DeviceIdentifier) echo disk99s1;;
 VolumeUUID)
   if [ -e "$MOUNT_CHANGED" ] && [ "$MOUNT_CHANGE" != workspace_after_stop ]; then echo BBBB-9999; else echo AAAA-1111; fi;;
esac''',
                     'stat': '''case "$3" in
 "$TEST_VOLUME") echo 99:2;;
 "$TEST_ROOT")
   if [ -e "$MOUNT_CHANGED" ] && [ "$MOUNT_CHANGE" = workspace_after_stop ]; then echo 99:11; else echo 99:10; fi;;
 *) echo 1:1;;
esac'''}
            for name in ('xcode-select', 'xcrun', 'git', 'clang', 'cc') + (() if make_target else ('make',)):
                mocks[name] = 'echo DEVELOPER_TOOL_CALLED >> "$EVENTS"; exit 99'
            if helper:
                app = '/Applications/ChatGPT.app/Contents/Resources'
                executable = app + '/cua_node/bin/node_repl'
                host = app + '/codex-cli/CodexCLI.app/Contents/MacOS/codex'
                owner = os.getuid()
                references = f'p999991\nfcwd\nn{volume}'
                state = 'Ss+'
                if helper.startswith('shell'):
                    executable = '/bin/zsh'
                    host = '/Applications/ChatGPT.app/Contents/MacOS/ChatGPT'
                    mocks['pgrep'] = 'exit ' + ('0' if helper == 'shell_child' else '2' if helper == 'shell_inspection_failed' else '1')
                if helper.startswith('python'):
                    executable = '/Library/Frameworks/Python.framework/Versions/3.13/Resources/Python.app/Contents/MacOS/Python'
                shell_command = executable
                if helper == 'shell_command':
                    shell_command += ' -c work'
                if helper == 'shell_running':
                    state = 'R+'
                if helper == 'shell_terminal':
                    host = '/System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal'
                if helper == 'shell_file':
                    references += f'\nf3\nn{volume}/document.txt'
                if helper in ('file_open', 'python_file'):
                    references += f'\nf3\nn{volume}/document.txt'
                if helper == 'other_node':
                    executable = '/usr/local/bin/node'
                if helper == 'other_user':
                    owner += 1
                if helper == 'other_parent':
                    host = '/usr/bin/unrelated'
                mocks['ps'] = f'''case "$*" in
                  "-p 999991 -o uid=,ppid=") echo '{owner} 999992';;
                  "-p 999991 -o comm=") echo '{executable}';;
                  "-p 999991 -o command=") echo '{shell_command}';;
                  "-p 999991 -o stat=") echo '{state}';;
                  "-p 999992 -o comm=") echo '{host}';;
                esac'''
                mocks['lsof'] = f'''case "$*" in
                  "-t -a -d cwd "*) echo 999991;;
                  "-nP -a -p 999991 -Ffn "*) printf '%s\\n' '{references}';;
                esac'''
            if helper == 'cli_server':
                command = f'{root}/projects/offline-lab/.venv/bin/python -m offline_kit.cli_server --port 8011'
                mocks['ps'] = f'''case "$*" in
                  "-axo pid=,uid=,command=") echo '999991 {os.getuid()} {command}';;
                  "-p 999991 -o command=") echo '{command}';;
                esac'''
                mocks['lsof'] = 'exit 0'
            if helper in ('map_server', 'unrelated_map_server'):
                checkout = volume / 'offline-kit-main' if helper == 'map_server' else base
                maps = checkout / 'apps/pwa/maps'
                maps.mkdir(parents=True)
                (maps / 'serve_private.py').touch()
                command = '/opt/homebrew/bin/python3 apps/pwa/maps/serve_private.py apps/pwa/dist apps/pwa/private-trial --address 127.0.0.1 --port 8443'
                mocks['ps'] = f'''case "$*" in
                  "-axo pid=,uid=,command=") echo '999991 {os.getuid()} {command}';;
                  "-p 999991 -o comm=") echo /opt/homebrew/bin/python3;;
                  "-p 999991 -o uid=") echo '{os.getuid()}';;
                  "-p 999991 -o command=") echo '{command}';;
                esac'''
                mocks['lsof'] = f'''case "$*" in
                  "-nP -a -p 999991 -d cwd -Ffn") printf '%s\\n' p999991 fcwd 'n{checkout}';;
                esac'''
            if login_busy:
                mocks['diskutil'] = mocks['diskutil'].replace('echo eject >>', 'echo "Unmount was dissented by PID 999990 (/usr/bin/login)" >&2\n  echo eject >>')
                mocks['ps'] += '\nif [ "$*" = "-p 999990 -o tty=" ]; then echo ttys000; fi'
                if login_busy in ('released', 'persistent'):
                    mocks['ps'] += '''
case "$*" in
  "-p 999990 -o comm=") [ -f "$EVENTS.closed" ] || echo /usr/bin/login;;
  *" -o tty=") [ "$2" = 999990 ] || echo ttys001;;
esac'''
                    if login_busy == 'released':
                        mocks['sleep'] = 'touch "$EVENTS.closed"'
                        mocks['diskutil'] = mocks['diskutil'].replace('echo "Unmount was', '[ ! -f "$EVENTS.closed" ] || { echo eject >> "$EVENTS"; exit 0; }\n  echo "Unmount was')
                else:
                    mocks['ps'] += '\ncase "$*" in *" -o tty=") [ "$2" = 999990 ] || echo ttys000;; esac'
            if shell_moves:
                mocks['diskutil'] = mocks['diskutil'].replace('echo eject >>', '''
  if [ -f "$EVENTS.moved" ]; then echo eject >> "$EVENTS"; exit 0; fi
  echo "Unmount was dissented by PID 999990 (/bin/zsh)" >&2
  echo "Dissenter parent PPID 999989 (/usr/bin/login)" >&2
  echo eject >>''')
                mocks['ps'] = '''case "$*" in
                  "-p 999990 -o tty=") echo ttys006;;
                  *" -o tty=") echo ttys001;;
                esac'''
                mocks['lsof'] = '''case "$*" in
                  "-nP -a -p 999990 -d cwd -Fn")
                    if [ -f "$EVENTS.moved" ]; then echo "n${TEST_VOLUME}-other"; else echo "n$TEST_ROOT"; fi;;
                esac'''
                mocks['sleep'] = 'touch "$EVENTS.moved"'
            for name, body in mocks.items():
                path = commands / name
                path.write_text('#!/bin/sh\n' + body + '\n')
                path.chmod(0o755)
            events = base / 'events'
            command = ['/bin/bash', str(script)] + (['--release-ai-helpers'] if release else [])
            if keep:
                command.append('--keep-ai-helpers')
            if make_target:
                makefile = root / 'Makefile'
                makefile.write_text((SCRIPT.parents[1] / 'Makefile').read_text())
                command = ['make', '--no-print-directory', '-f', str(makefile), make_target]
            result = subprocess.run(command, cwd=base,
                env={**os.environ, 'PATH': str(commands) + ':' + os.environ['PATH'], 'EVENTS': str(events), 'TEST_VOLUME': str(volume), 'TEST_ROOT': str(root),
                     'MOUNT_CHANGE': mount_change or '', 'MOUNT_CHANGED': str(base / 'mount-changed')},
                capture_output=True, text=True, timeout=10)
            return result, events.read_text().splitlines() if events.exists() else []

    def test_alternate_volume_name_with_spaces_and_regex_characters(self):
        result, events = self.run_fixture(volume_name='Portable Kit [2].backup')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['stop', 'eject'])
        result, events = self.run_fixture(volume_name='Portable Kit [2].backup', parent=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, [])
        self.assertIn('parent process', result.stderr)

    def test_absent_mount_aborts_before_shutdown(self):
        result, events = self.run_fixture(mount_change='absent')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, [])
        self.assertIn('Cannot verify the mounted SSD', result.stderr)

    def test_mount_or_workspace_replacement_after_stop_preserves_helpers_and_disk(self):
        for change in ('after_stop', 'workspace_after_stop'):
            with self.subTest(change=change):
                result, events = self.run_fixture(helper='shell_idle', mount_change=change)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(events, ['stop'])
                self.assertIn('mount or workspace changed', result.stderr)

    def test_remount_during_busy_retry_aborts_further_ejection(self):
        result, events = self.run_fixture(mount_change='retry', busy=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, ['stop', 'eject'])
        self.assertNotIn('Safe to unplug', result.stdout)

    def test_stops_before_normal_eject(self):
        result, events = self.run_fixture()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['stop', 'eject'])
        self.assertIn('Safe to unplug', result.stdout)

    def test_eject_stops_the_process_that_owns_both_ui_listeners(self):
        result, events = self.run_fixture(helper='cli_server')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['term 999991', 'stop', 'eject'])

    def test_stop_failure_prevents_helper_cleanup_and_eject(self):
        result, events = self.run_fixture(helper='shell_idle', stop_fails=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, ['stop'])

    def test_idle_app_shell_is_closed_only_after_stop(self):
        result, events = self.run_fixture(helper='shell_idle')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['stop', 'hup 999991', 'eject'])

    def test_active_or_unrelated_shell_is_preserved(self):
        for helper in ('shell_child', 'shell_command', 'shell_running', 'shell_terminal', 'shell_file', 'shell_inspection_failed'):
            with self.subTest(helper=helper):
                result, events = self.run_fixture(helper=helper, busy=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(events, ['stop', 'eject', 'eject', 'eject'])

    def test_make_eject_stops_map_server_and_identifies_login_tab(self):
        result, events = self.run_fixture(helper='map_server', make_target='eject', busy=True, login_busy=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, ['term 999991', 'stop', 'eject'])
        self.assertIn('/dev/ttys000', result.stderr)
        self.assertIn('open -a Terminal', result.stderr)
        self.assertNotIn('Waiting up to', result.stderr)
        self.assertNotIn('Safe to unplug', result.stdout)
        result, events = self.run_fixture(helper='map_server', make_target='eject')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['term 999991', 'stop', 'eject'])
        result, events = self.run_fixture(helper='unrelated_map_server', make_target='eject')
        self.assertEqual(events, ['stop', 'eject'])

    def test_another_terminal_releases_login_and_eject_retries(self):
        result, events = self.run_fixture(helper='map_server', busy=True, login_busy='released', make_target='eject')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['term 999991', 'stop', 'eject', 'eject'])
        self.assertIn('Safe to unplug', result.stdout)

    def test_shell_changes_directory_without_exiting(self):
        result, events = self.run_fixture(busy=True, shell_moves=True, make_target='eject')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['stop', 'eject', 'eject'])
        self.assertIn('/dev/ttys006', result.stderr)
        self.assertIn('run cd ~', result.stderr)
        self.assertIn('Safe to unplug', result.stdout)

    def test_persistent_login_times_out_without_ejecting(self):
        result, events = self.run_fixture(helper='map_server', busy=True, login_busy='persistent', make_target='eject')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, ['term 999991', 'stop', 'eject'])
        self.assertIn('rerun eject here', result.stderr)

    def test_busy_volume_stays_failed(self):
        result, events = self.run_fixture(busy=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, ['stop', 'eject', 'eject', 'eject'])
        self.assertIn('Do not unplug', result.stderr)
        self.assertNotIn('Safe to unplug', result.stdout)

    def test_parent_on_volume_prevents_shutdown(self):
        result, events = self.run_fixture(parent=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(events, [])
        self.assertIn('cd ~', result.stderr)
        self.assertIn('bash "', result.stderr)
        self.assertNotIn('make -f', result.stderr)

    def test_explicit_release_stops_only_verified_helper_before_eject(self):
        result, events = self.run_fixture(helper='cwd_only', release=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['stop', 'term 999991', 'eject'])

    def test_codex_python_cwd_only_helper_is_released_but_file_user_is_preserved(self):
        result, events = self.run_fixture(helper='python_cwd_only')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['stop', 'term 999991', 'eject'])
        result, events = self.run_fixture(helper='python_file', busy=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('term 999991', events)

    def test_repository_eject_targets_include_helper_cleanup(self):
        for target in ('eject', 'eject-release-ai-helpers'):
            with self.subTest(target=target):
                result, events = self.run_fixture(helper='cwd_only', make_target=target)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(events, ['stop', 'term 999991', 'eject'])

    def test_default_releases_helpers_without_developer_tools(self):
        result, events = self.run_fixture(helper='cwd_only')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['stop', 'term 999991', 'eject'])

    def test_real_bootstrap_stop_needs_no_developer_tools(self):
        result, events = self.run_fixture(helper='cwd_only', real_bootstrap=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('No toolkit-managed Ollama process detected', result.stdout)
        self.assertEqual(events, ['term 999991', 'eject'])

    def test_explicit_keep_does_not_signal_helper(self):
        result, events = self.run_fixture(helper='cwd_only', busy=True, keep=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('term 999991', events)
        self.assertIn('bash "', result.stderr)

    def test_release_preserves_file_users_and_unrelated_processes(self):
        for helper in ('file_open', 'other_node', 'other_user', 'other_parent'):
            with self.subTest(helper=helper):
                result, events = self.run_fixture(helper=helper, release=True, busy=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('term 999991', events)
                self.assertNotIn('Safe to unplug', result.stdout)

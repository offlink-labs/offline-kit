#!/usr/bin/python3
"""Local-disk guide around the existing two-phase M1 runner; no network/eject actions."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path('/Volumes/OFFLINE-KIT/M1-maps-r7/checkout')
RUNNER = Path(__file__).resolve().with_name('run_map03_m1_acceptance.py')
MOUNT = Path('/Volumes/OFFLINE-KIT')
TOOLS = MOUNT / 'M1-maps-r7/MAP-02/tools'
PACKAGE = 'portugal-area-candidate'
EDITION = '2026-11-16-z11'
PENDING = 'technical_passed_pending_eject_remount_and_license_review'


def read_report(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Missing or symlinked evaluation report: ' + str(path))
    return json.loads(path.read_text())


def require_run_passed(report):
    if report.get('technical_passed') is not True or report.get('phase_status') != PENDING:
        raise ValueError('Phase 1 did not pass. Preserve its report and resolve failures before remount.')
    if report.get('cleanup_pending') or report.get('lifecycle', {}).get('cleanup_pending'):
        raise ValueError('Cleanup is pending. Inspect the managed registry before ejecting.')
    candidate = report.get('candidate', {})
    if (candidate.get('id'), candidate.get('edition')) != (PACKAGE, EDITION):
        raise ValueError('Report candidate does not match this guided workload.')


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(state, indent=2) + '\n')
    temporary.replace(path)


def runner_bootstrap():
    # Use the corrected local collector against one complete staged app checkout.
    # The collector's existing allowed-root, device, network and budget guards still apply.
    return ("import importlib.util, json, sys\nfrom pathlib import Path\n"
            f"s = importlib.util.spec_from_file_location('map03', {str(RUNNER)!r})\n"
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
            f"m.ROOT = Path({str(ROOT)!r})\n")


def base_command():
    return [str(ROOT / 'projects/offline-lab/.venv/bin/python'), '-B',
            '-c', runner_bootstrap() + 'sys.exit(m.main())\n',
            '--package-id', PACKAGE, '--edition', EDITION,
            '--node', str(TOOLS / 'node'),
            '--playwright', str(TOOLS / 'node_modules/playwright/index.mjs')]


def preflight():
    # Run only existing read-only prerequisite functions. Do not start a server or trial.
    code = runner_bootstrap() + '''a = m.parse_args(['--phase','run','--package-id','portugal-area-candidate','--edition','2026-11-16-z11','--node','/Volumes/OFFLINE-KIT/M1-maps-r7/MAP-02/tools/node','--playwright','/Volumes/OFFLINE-KIT/M1-maps-r7/MAP-02/tools/node_modules/playwright/index.mjs'])
print(json.dumps({'hardware':m.hardware_record(),'volume':m.volume_identity(m.SSD_MOUNT),'prerequisites':m.verify_prerequisites(a.python,a.chrome,a.node,a.playwright),'candidate':m.check_candidate_file(a.package_id,a.edition)},indent=2))
'''
    return subprocess.run([base_command()[0], '-B', '-c', code], cwd='/').returncode


def remount(state, state_path):
    if not state.get('absence_observed'):
        print('\nPhase 1 passed and its server exited. Close all other SSD services/files.')
        print('Use Finder to safely eject OFFLINE-KIT. Do not reconnect it yet.')
        input('Press Return after Finder eject completes: ')
        if MOUNT.exists():
            raise ValueError('OFFLINE-KIT is still present. Eject it safely, then rerun this launcher.')
        state['absence_observed'] = True
        save_state(state_path, state)
    print('Reconnect and unlock the same SSD. Keep networking disconnected.')
    input('Press Return when OFFLINE-KIT is mounted again: ')
    if not MOUNT.is_dir():
        raise ValueError('OFFLINE-KIT has not returned. Reconnect it and rerun this launcher.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--state', type=Path, default=Path(__file__).resolve().parents[2] /
                        'map03-diagnostic/guided-r7-state.json')
    parser.add_argument('--license-review', type=Path)
    args = parser.parse_args(argv)
    # Both interpreter and script must survive removal of the SSD.
    for path in (Path(__file__).resolve(), Path(sys.executable).resolve(), args.state.resolve()):
        if str(path).startswith('/Volumes/'):
            raise ValueError('Run this guide with /usr/bin/python3 and keep script/state on the Mac.')
    os.chdir('/')
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    print('MAP-03: existing 1 GiB gate. MAP-02 full-detail style and 1.3 GiB gate are unchanged.')
    print('App checkout: ' + str(ROOT))
    print('Acceptance collector: ' + str(RUNNER))
    if args.preflight:
        return preflight()
    if not sys.stdin.isatty():
        raise ValueError('Use an interactive Terminal. Observations cannot be auto-answered.')
    state_path = args.state.resolve()
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    reports = ROOT / 'docs/evidence/maps/map03/m1'
    if state.get('status') in ('finished', 'failed'):
        print('Existing attempt: ' + state['status'] + '. Evidence: ' + state.get('report_dir', 'see SSD reports'))
        print('Preserve this attempt. Use a different --state path only for a deliberate new attempt.')
        return 0 if state.get('accepted') is True else 1
    if not state:
        if preflight():
            return 1
        print('\nSave work, connect power, quit Chrome/heavy apps, and disconnect Wi-Fi, Ethernet, VPN and tethering.')
        print('Keep this Terminal open. The runner will ask about import consent and Catalog/Chat at http://127.0.0.1:8768.')
        print('Answer y only for observations you actually verified; n stops or leaves acceptance incomplete.')
        if input('Type OFFLINE when ready: ').strip() != 'OFFLINE':
            return 1
        before = sorted(str(p.parent) for p in reports.glob('*/evaluation.json'))
        state = {'status': 'running', 'previous_reports': before}
        save_state(state_path, state)
        code = subprocess.run(base_command() + ['--phase', 'run'], cwd='/').returncode
        state['run_exit_code'] = code
        save_state(state_path, state)
    if state['status'] == 'running':
        # On interruption, recover only the uniquely created report; never select "latest" blindly.
        created = [p for p in reports.glob('*/evaluation.json')
                   if str(p.parent) not in state['previous_reports']]
        if len(created) != 1:
            raise ValueError('Cannot uniquely identify this attempt. Inspect SSD evidence before proceeding.')
        report = read_report(created[0])
        state['report_dir'] = str(created[0].parent)
        try:
            require_run_passed(report)
            if state.get('run_exit_code', 0) != 0:
                raise ValueError('Runner exited unsuccessfully; do not eject.')
        except ValueError:
            state['status'] = 'failed'; save_state(state_path, state)
            raise
        state['status'] = 'awaiting_remount'; save_state(state_path, state)
    if state['status'] == 'awaiting_remount':
        remount(state, state_path)
        report_path = Path(state['report_dir']) / 'evaluation.json'
        if report_path.parent.resolve().parent != reports.resolve():
            raise ValueError('Saved report is outside the expected evidence directory.')
        require_run_passed(read_report(report_path))
        print('\nThe runner checks the volume UUID and repeats the offline workflow.')
        print('Its live mount-loss question is a separate observation: a successful eject/remount alone is not a yes.')
        print('If you did not observe Maps unavailable/recovered, answer n; that gate remains open.')
        command = base_command() + ['--phase', 'resume', '--report-dir', state['report_dir']]
        if args.license_review:
            command += ['--license-review', str(args.license_review.resolve())]
        state['status'] = 'resuming'; save_state(state_path, state)
        subprocess.run(command, cwd='/')
    if state['status'] == 'resuming':
        report = read_report(Path(state['report_dir']) / 'evaluation.json')
        if report.get('phase_status') not in ('passed', 'incomplete'):
            raise ValueError('Resume did not finish. Preserve the report for review; no automatic retry.')
        state['status'] = 'finished'
        state['accepted'] = report.get('passed') is True
        save_state(state_path, state)
        print('\nEvidence: ' + state['report_dir'])
        print('Overall acceptance passed: ' + str(report.get('passed', False)))
        print('Resume technical pass: ' + str(report.get('resume_technical', {}).get('technical_passed', False)))
        print('License review: ' + str(report.get('license_review', {}).get('status', 'missing')))
        print('Restore your previous network settings. Return evaluation.json for review.')
        return 0 if report.get('passed') else 1
    raise ValueError('Unknown launcher state. Preserve the state file for review.')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, EOFError, KeyboardInterrupt) as exc:
        print('\nStopped: ' + str(exc), file=sys.stderr)
        print('Evidence/state retained. No network settings or eject actions were performed by this guide.', file=sys.stderr)
        sys.exit(1)

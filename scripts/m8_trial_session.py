#!/usr/bin/env python3
"""Run the M8 sampler and add brief operator observations to its private report."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import m8_trial


class ConsoleTee:
    """Show sampler output while retaining its exact report path."""
    def __init__(self, stream):
        self.stream = stream
        self.lines = []
        self.report_path = None

    def write(self, value):
        self.stream.write(value)
        self.stream.flush()
        self.lines.append(value)
        joined = ''.join(self.lines)
        if '\n' in joined:
            lines = joined.splitlines(keepends=True)
            self.lines = [lines[-1]] if lines and not lines[-1].endswith('\n') else []
            for line in lines:
                match = re.fullmatch(r'Private report: (.+)\s*', line)
                if match:
                    self.report_path = Path(match.group(1))
        return len(value)

    def flush(self):
        self.stream.flush()


def _choice(prompt, choices):
    allowed = '/'.join(choices)
    while True:
        value = input(f'{prompt} [{allowed}]: ').strip().lower()
        if value in choices:
            return value
        print(f'Enter one of: {allowed}.')


def _count(prompt):
    while True:
        value = input(f'{prompt} (number, or Enter if unknown): ').strip()
        if not value:
            return None
        try:
            count = int(value)
        except ValueError:
            count = -1
        if count >= 0:
            return count
        print('Enter a non-negative whole number, or leave blank.')


def _seconds(prompt):
    while True:
        value = input(f'{prompt} seconds (or Enter if not measured): ').strip()
        if not value:
            return None
        try:
            seconds = float(value)
        except ValueError:
            seconds = -1
        if 0 <= seconds < 86400:
            return seconds
        print('Enter seconds from 0 to less than 86400, or leave blank.')


def collect_record():
    print('\nGuided session record. Do not enter prompts, answers, source titles, or personal paths.')
    return {
        'recorded_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'task_counts': {
            'searches': _count('Searches performed'),
            'previews': _count('Previews opened'),
            'chat_requests': _count('Chat requests'),
            'saved_history_reopens': _count('Saved-history items reopened'),
        },
        'approximate_content_scale': input('Approximate library scale (item count or GB; no names): ').strip()[:200] or None,
        'functional_checks': {
            name: _choice(f'{label} result', ('pass', 'fail', 'not_exercised', 'uncertain'))
            for name, label in (
                ('search', 'Search'), ('previews', 'Previews'),
                ('cited_chat', 'Cited Chat answers'), ('saved_history', 'Saved-history reopen'),
            )
        },
        'safari_request_seconds': {
            'search_first_observed': _seconds('Search request, first observed'),
            'search_warm': _seconds('Search request, warm'),
            'chat_first_observed': _seconds('Chat request, first observed'),
            'chat_warm': _seconds('Chat request, warm'),
        },
        'operations': {
            'normal_shutdown': _choice('Normal shutdown', ('pass', 'fail', 'not_exercised', 'uncertain')),
            'restart': _choice('Restart', ('pass', 'fail', 'not_exercised', 'uncertain')),
            'safe_eject': _choice('Safe eject', ('pass', 'fail', 'not_exercised', 'uncertain')),
            'reconnect': _choice('SSD reconnect', ('pass', 'fail', 'not_exercised', 'uncertain')),
        },
        'issues_or_recovery_notes': input('Slowdown, crash, warning, swap, or recovery notes (no private content): ').strip()[:1000] or None,
    }


def save_record(report_path, record):
    expected_runtime = (m8_trial.ROOT / 'runtime').resolve()
    if (report_path.name != 'report.json' or report_path.is_symlink() or
            report_path.resolve().parent.parent != expected_runtime):
        raise RuntimeError('Sampler report path is outside its private runtime session directory.')
    data = json.loads(report_path.read_text())
    data['operator_record'] = record
    fd, temporary = tempfile.mkstemp(prefix='.report-', suffix='.tmp', dir=report_path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(data, stream, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, report_path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-offline', action='store_true', help='Attest that Wi-Fi, Ethernet, VPN, and tethering are disconnected.')
    parser.add_argument('--development', action='store_true', help='Record a development session that never counts toward M1 acceptance.')
    parser.add_argument('--active-seconds', type=int, default=600)
    parser.add_argument('--recovery-seconds', type=int, default=120)
    args = parser.parse_args(argv)
    if not args.confirm_offline and not args.development:
        parser.error('Disconnect networking first, then pass --confirm-offline (operator attestation).')

    print('Before starting: confirm this is the target M1, SSD is connected, networking is physically disconnected, and you will use normal Search, previews, Chat, and saved history.')
    if not args.development and _choice('M1 offline/session conditions confirmed', ('yes', 'no')) != 'yes':
        print('No sampler run started. Reconnect only after the M1 is ready and offline.')
        return 2

    sampler_args = ['m8_trial.py']
    if args.confirm_offline:
        sampler_args.append('--confirm-offline')
    if args.development:
        sampler_args.append('--development')
    sampler_args.extend(['--active-seconds', str(args.active_seconds),
                         '--recovery-seconds', str(args.recovery_seconds)])
    previous_argv = sys.argv
    tee = ConsoleTee(sys.stdout)
    try:
        sys.argv = sampler_args
        with _redirect_stdout(tee):
            sampler_status = m8_trial.main()
    finally:
        sys.argv = previous_argv

    if tee.report_path is None or not tee.report_path.is_file():
        print('Sampler report path was not captured; no guided observations were saved.', file=sys.stderr)
        return sampler_status or 1
    try:
        record = collect_record()
        save_record(tee.report_path, record)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'Could not add guided observations: {type(exc).__name__}: {exc}', file=sys.stderr)
        print(f'Original sampler report remains at: {tee.report_path}', file=sys.stderr)
        return 1
    print(f'Complete session report: {tee.report_path}')
    print('Keep this report for one distinct calendar day of the seven-day trial.')
    return sampler_status


class _redirect_stdout:
    def __init__(self, stream):
        self.stream = stream
        self.original = None

    def __enter__(self):
        self.original = sys.stdout
        sys.stdout = self.stream

    def __exit__(self, exc_type, exc, traceback):
        sys.stdout = self.original


if __name__ == '__main__':
    raise SystemExit(main())

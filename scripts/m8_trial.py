#!/usr/bin/env python3
"""Capture one real-use M1 session plus recovery counters; no prompts or history collected."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_m1 import command, footprint, system_sample
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def classify_processes(raw):
    """Keep only group counters; never persist paths, usernames or command lines."""
    selected = []
    for line in raw.splitlines():
        fields = line.split(None, 2)
        if len(fields) != 3 or not fields[0].isdigit() or not fields[1].isdigit():
            continue
        pid, rss, executable = int(fields[0]), int(fields[1]) * 1024, fields[2]
        if '/Ollama.app/' in executable or Path(executable).name.startswith('ollama'):
            group = 'all_visible_ollama'
        elif '/Safari.app/' in executable or '/com.apple.WebKit.' in executable:
            group = 'safari_and_shared_webkit'
        else:
            continue
        selected.append((pid, group, rss))
    return selected


def sample():
    result = system_sample()
    result['groups'] = {}
    try:
        processes = command(['/bin/ps', '-axo', 'pid=,rss=,comm='])
    except (OSError, subprocess.SubprocessError) as exc:
        result['process_sampling_error'] = type(exc).__name__
        return result
    for pid, group, rss in classify_processes(processes):
        usage = footprint(pid)
        counters = result['groups'].setdefault(group, {'rss_bytes': 0, 'physical_footprint_bytes': 0,
                                                       'processes': 0, 'missing_footprints': 0})
        counters['rss_bytes'] += rss
        counters['processes'] += 1
        if usage is None:
            counters['missing_footprints'] += 1
        else:
            counters['physical_footprint_bytes'] += usage['physical_footprint_bytes']
    for counters in result['groups'].values():
        if counters['missing_footprints']:
            counters['physical_footprint_bytes'] = None
    return result


def summarize(samples):
    if not samples:
        return {'status': 'no_samples'}
    peaks = {}
    for sample in samples:
        for group, values in sample.get('groups', {}).items():
            current = peaks.setdefault(group, {'rss_bytes': 0, 'physical_footprint_bytes': 0})
            current['rss_bytes'] = max(current['rss_bytes'], values['rss_bytes'])
            value = values['physical_footprint_bytes']
            if value is None or current['physical_footprint_bytes'] is None:
                current['physical_footprint_bytes'] = None
            else:
                current['physical_footprint_bytes'] = max(current['physical_footprint_bytes'], value)
    return {'status': 'recorded', 'sample_count': len(samples), 'sampled_group_peaks': peaks,
            'swap_start_bytes': samples[0]['swap_used_bytes'],
            'swap_end_bytes': samples[-1]['swap_used_bytes'],
            'swap_peak_bytes': max(s['swap_used_bytes'] for s in samples),
            'swap_growth_bytes': samples[-1]['swap_used_bytes'] - samples[0]['swap_used_bytes'],
            'pressure_levels_observed': sorted({s['pressure_level'] for s in samples}),
            'pressure_end': samples[-1]['pressure_level']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-offline', action='store_true')
    parser.add_argument('--development', action='store_true', help='Label a non-M1 validation; never counts toward seven M1 days')
    parser.add_argument('--active-seconds', type=int, default=600)
    parser.add_argument('--recovery-seconds', type=int, default=120)
    args = parser.parse_args()
    if not args.confirm_offline and not args.development:
        parser.error('Disconnect networking first, then pass --confirm-offline (operator attestation).')
    if not (1 <= args.active_seconds <= 7200 and 1 <= args.recovery_seconds <= 1800):
        parser.error('Active duration must be 1–7200 seconds; recovery 1–1800 seconds.')
    if platform.system() != 'Darwin':
        parser.error('This sampler requires macOS.')
    chip = command(['/usr/sbin/sysctl', '-n', 'machdep.cpu.brand_string'])
    target = chip == 'Apple M1'
    if not target and not args.development:
        parser.error('Not the target Apple M1; --development records a separate development run.')
    guard = WorkspaceGuard(ROOT)
    runtime = ROOT / 'runtime'
    if runtime.is_symlink():
        parser.error('Symlinked runtime directory refused')
    os.umask(0o077)
    runtime.mkdir(exist_ok=True)
    guard.check()
    destination = Path(tempfile.mkdtemp(prefix='m8-trial-', dir=runtime))
    report = {'schema_version': 1, 'started_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'local_date': dt.date.today().isoformat(), 'chip': chip,
              'macos': platform.mac_ver()[0], 'target_m1': target and not args.development,
              'network': ('development run; physical disconnection not asserted' if args.development else 'operator attestation; not independently verified'),
              'config_sha256': digest(ROOT / 'config/ai.json'),
              'ai_source_sha256': digest(ROOT / 'scripts/ai.py'),
              'requested_active_seconds': args.active_seconds, 'requested_recovery_seconds': args.recovery_seconds,
              'status': 'incomplete', 'errors': 0, 'samples': [],
              'functional_checks': 'pending operator record', 'response_times': 'pending separate measured UI record',
              'limitations': ['Five-second sampled counters, not absolute peaks',
                             'Shared WebKit and visible Ollama can include other sessions',
                             'UI Python process memory is not attributed by this sampler',
                             'Counter capture does not prove functional success or seven distinct days']}
    started = time.monotonic()
    try:
        print('Use normal Search, previews, Chat and history now. No services/settings are changed.', flush=True)
        for phase, duration in [('active', args.active_seconds), ('recovery', args.recovery_seconds)]:
            if phase == 'recovery':
                print('Recovery interval: stop sending requests; leave services/settings unchanged.', flush=True)
            end = time.monotonic() + duration
            while True:
                guard.check()
                try:
                    current = sample()
                    if current.get('process_sampling_error'):
                        report['errors'] += 1
                    report['samples'].append(dict(current, phase=phase, elapsed_seconds=round(time.monotonic()-started, 3)))
                except (OSError, ValueError, subprocess.SubprocessError):
                    report['errors'] += 1
                remaining = end - time.monotonic()
                if remaining <= 0:
                    break
                time.sleep(min(5, remaining))
        report['status'] = 'captured' if not report['errors'] else 'captured_with_errors'
    except KeyboardInterrupt:
        report['status'] = 'interrupted'
    finally:
        report['elapsed_seconds'] = round(time.monotonic() - started, 3)
        report['summary'] = summarize(report['samples'])
        guard.check()
        (destination / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        print('Private report:', destination / 'report.json')
        print('Record functional checks and UI response times separately; this is not an acceptance verdict.')
    return int(report['status'] != 'captured')


if __name__ == '__main__':
    raise SystemExit(main())

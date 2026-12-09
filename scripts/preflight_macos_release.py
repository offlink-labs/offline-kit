"""Read-only preflight of a pinned development archive or distribution DMG.

Uses a disposable directory for extraction or read-only mounting. Does not
sign, submit for notarization, install, launch, or change quarantine.
Exit 2 means release gates remain open; exit 1 means invalid input/probe failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile

try:
    from .audit_macos_runtime import MACH_MAGICS, parse_load_commands, version, external_path
except ImportError:
    from audit_macos_runtime import MACH_MAGICS, parse_load_commands, version, external_path


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(args, *, stdout_only=False):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise ValueError('Apple tool probe failed; no raw output retained')
    return result.stdout if stdout_only else result.stdout + result.stderr


def validate_archive(package):
    seen = set()
    members = package.getmembers()
    if not members or len(members) > 20000 or sum(m.size for m in members) > 1024**3:
        raise ValueError('Archive exceeds development-candidate limits')
    for member in members:
        path = Path(member.name)
        if path.is_absolute() or '..' in path.parts or not path.parts or path.parts[0] != 'Offline Kit.app':
            raise ValueError('Unexpected archive path')
        if member.name in seen or member.islnk() or not (member.isfile() or member.isdir() or member.issym()):
            raise ValueError('Duplicate or unsupported archive member')
        seen.add(member.name)
        if member.issym():
            target = Path(member.linkname)
            if target.is_absolute():
                raise ValueError('Absolute archive symlink')
            parts = list(path.parent.parts)
            for part in target.parts:
                if part == '..':
                    if len(parts) <= 1:
                        raise ValueError('Escaping archive symlink')
                    parts.pop()
                elif part != '.':
                    parts.append(part)


def verify_inventory(app, expected):
    app = app.resolve(strict=True)
    actual = {}
    for path in app.rglob('*'):
        if path.is_symlink():
            if not path.resolve(strict=True).is_relative_to(app):
                raise ValueError('Bundle link escapes application')
        elif path.is_file():
            actual[path.relative_to(app).as_posix()] = digest(path)
    if not actual or actual != expected:
        raise ValueError('Application differs from recorded build inventory')


def identity_counts(output):
    identities = re.findall(r'^\s*\d+\)\s+[A-Fa-f0-9]{40}\s+"([^"]+)"', output, re.M)
    return {'valid': len(identities), 'developer_id_application':
            sum(name.startswith('Developer ID Application:') for name in identities)}


def verify_developer_id(path, team_id, *, app=False):
    requirement = ('anchor apple generic and certificate leaf[field.1.2.840.113635.100.6.1.13] exists '
                   f'and certificate leaf[subject.OU] = "{team_id}"')
    options = ['--deep', '--strict'] if app else ['--strict']
    run(['/usr/bin/codesign', '--verify', *options, f'-R={requirement}', str(path)])
    architecture = ['--architecture', 'arm64'] if app else []
    signature = run(['/usr/bin/codesign', '-d', '--verbose=4', *architecture, str(path)])
    if not re.search(r'^Timestamp=\S', signature, re.M):
        raise ValueError('A secure signing timestamp is required')
    if app and not re.search(r'^CodeDirectory .*\bflags=[^\n]*\([^)]*\bruntime\b', signature, re.M):
        raise ValueError('The app signature must enable Hardened Runtime')


def distribution_preflight(dmg, expected_hash, team_id):
    if not re.fullmatch(r'[A-Z0-9]{10}', team_id):
        raise ValueError('An approved Developer ID Team ID is required')
    if dmg.suffix.lower() != '.dmg' or not re.fullmatch(r'[a-f0-9]{64}', expected_hash):
        raise ValueError('DMG digest mismatch or unsafe input')
    if platform.system() != 'Darwin':
        raise ValueError('Apple verification tools require macOS')
    spctl = '/usr/sbin/spctl'
    assess = [spctl, '--assess', '--ignore-cache', '--no-cache', '--type']
    with tempfile.TemporaryDirectory(prefix='offline-kit-dmg-') as temporary:
        root = Path(temporary).resolve()
        snapshot = root / 'candidate.dmg'
        with os.fdopen(os.open(dmg, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise ValueError('DMG input must be a regular file')
            with snapshot.open('xb') as target:
                shutil.copyfileobj(source, target, length=1024 * 1024)
        if digest(snapshot) != expected_hash:
            raise ValueError('DMG digest mismatch')
        if run([spctl, '--status']).strip() != 'assessments enabled':
            raise ValueError('Gatekeeper assessments must be enabled')
        run(['/usr/bin/hdiutil', 'verify', str(snapshot)])
        verify_developer_id(snapshot, team_id)
        run(['/usr/bin/xcrun', 'stapler', 'validate', str(snapshot)])
        run([*assess, 'open', '--context', 'context:primary-signature', str(snapshot)])
        mount_root = root / 'mounts'
        mount_root.mkdir()
        device = None
        try:
            attached = run(['/usr/bin/hdiutil', 'attach', '-plist', '-readonly', '-nobrowse', '-noautoopen',
                            '-noautofsck', '-mountroot', str(mount_root), str(snapshot)], stdout_only=True)
            entities = plistlib.loads(attached.encode())['system-entities']
            if entities and re.fullmatch(r'/dev/disk\d+', entities[0].get('dev-entry', '')):
                device = entities[0]['dev-entry']
            mounts = [Path(entry['mount-point']) for entry in entities if 'mount-point' in entry]
            if (not device or len(mounts) != 1 or mounts[0].parent != mount_root
                    or mounts[0].is_symlink() or not mounts[0].is_mount()):
                raise ValueError('DMG must mount a single volume in the private mount directory')
            app = mounts[0] / 'Offline Kit.app'
            if app.is_symlink() or not app.is_dir():
                raise ValueError('The DMG must contain a real Offline Kit application')
            verify_developer_id(app, team_id, app=True)
            run(['/usr/bin/xcrun', 'stapler', 'validate', str(app)])
            run([*assess, 'execute', str(app)])
        finally:
            if device:
                run(['/usr/bin/hdiutil', 'detach', device])
            else:
                for mount in mount_root.iterdir():
                    if not mount.is_symlink() and mount.is_mount():
                        run(['/usr/bin/hdiutil', 'detach', str(mount)])
    return {'schema_version': 1, 'dmg_sha256': expected_hash, 'release_ready': False,
            'artifact_checks': {'dmg_integrity': True, 'approved_team_signature': True,
                                'hardened_runtime': True, 'stapled_app_and_dmg': True,
                                'host_gatekeeper_app_and_dmg': True},
            'gates': {'quarantined_clean_device_gatekeeper': 'pending',
                      'clean_macos14_acceptance': 'pending', 'independent_first_users': 'pending'}}


def preflight(archive, expected_hash, build_report):
    if not re.fullmatch('[a-f0-9]{64}', expected_hash) or archive.is_symlink() or digest(archive) != expected_hash:
        raise ValueError('Archive digest mismatch or unsafe input')
    if platform.system() != 'Darwin':
        raise ValueError('Apple verification tools require macOS')
    report = json.loads(build_report.read_text())
    findings = []
    with tempfile.TemporaryDirectory(prefix='offline-kit-release-') as temporary:
        with tarfile.open(archive) as package:
            validate_archive(package)
            package.extractall(temporary, filter='data')
        app = (Path(temporary) / 'Offline Kit.app').resolve(strict=True)
        verify_inventory(app, report['application_files_sha256'])
        run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(app)])
        signature = run(['/usr/bin/codesign', '-d', '--verbose=4', str(app)])
        for path in sorted(app.rglob('*')):
            if not path.is_file() or path.is_symlink():
                continue
            with path.open('rb') as stream:
                if stream.read(4) not in MACH_MAGICS:
                    continue
            arches = run(['/usr/bin/lipo', '-archs', str(path)]).split()
            minimums, dependencies, rpaths = parse_load_commands(run(['/usr/bin/otool', '-l', str(path)]))
            findings.append({'path': path.relative_to(app).as_posix(),
                             'arm64': 'arm64' in arches,
                             'minimum_os_compatible': bool(minimums) and all(version(v) <= version('14.0') for v in minimums),
                             'no_external_absolute_load_paths': not any(external_path(p) for p in dependencies + rpaths)})
        verify_inventory(app, report['application_files_sha256'])
    identities = identity_counts(run(['/usr/bin/security', 'find-identity', '-v', '-p', 'codesigning']))
    native_ok = bool(findings) and all(all(row[k] for k in ('arm64', 'minimum_os_compatible', 'no_external_absolute_load_paths')) for row in findings)
    return {'schema_version': 1, 'archive_sha256': expected_hash,
            'host': {'macos': platform.mac_ver()[0], 'architecture': platform.machine()},
            'artifact_checks': {'inventory_matches': True, 'strict_signature_valid': True,
                                'ad_hoc_signature': 'Signature=adhoc' in signature,
                                'static_macos14_arm64_checks_passed': native_ok},
            'signing_identities': identities, 'native_files': findings,
            'release_ready': False,
            'gates': {'approved_organization_identity': 'pending', 'developer_id_signing': 'pending',
                      'notarization_and_stapling': 'pending', 'quarantined_dmg_gatekeeper': 'pending',
                      'clean_macos14_acceptance': 'pending', 'independent_first_users': 'pending'},
            'limitations': ['Static minimum-OS checks do not establish execution on macOS 14.',
                            'A valid ad-hoc signature is not a distribution signature.',
                            'No signing, notarization request, network access, installation or live-library access performed.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--archive', type=Path)
    inputs.add_argument('--distribution-dmg', type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--build-report', type=Path)
    parser.add_argument('--approved-team-id')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.archive and (not args.build_report or args.approved_team_id):
        parser.error('--archive requires --build-report')
    if args.distribution_dmg and (not args.approved_team_id or args.build_report):
        parser.error('--distribution-dmg requires --approved-team-id')
    try:
        # Reserve new output before doing work; never overwrite another report.
        with args.output.open('x') as output:
            if args.archive:
                report = preflight(args.archive, args.sha256, args.build_report)
            else:
                report = distribution_preflight(args.distribution_dmg, args.sha256, args.approved_team_id)
            json.dump(report, output, indent=2)
            output.write('\n')
        print('Preflight recorded. Release approval requires clean-device evidence.')
        return 2
    except (ValueError, OSError, KeyError, tarfile.TarError, plistlib.InvalidFileException, subprocess.SubprocessError):
        print('Preflight failed; no release approval. Check inputs and Apple tool availability.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

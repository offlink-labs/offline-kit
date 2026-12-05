#!/usr/bin/env python3
"""Read-only inventory and integrity gate for a staged offline Mac rebuild."""

import argparse
import base64
import binascii
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
HASH_CHARS = frozenset('0123456789abcdef')
PUBLISHER_KINDS = {'host_tool', 'runtime', 'model', 'application_installer'}
DERIVED_KINDS = {'cache', 'bundle'}
KINDS = PUBLISHER_KINDS | DERIVED_KINDS | {'lockfile'}


class ProvisionError(ValueError):
    """The provisioning record or staged file cannot be trusted."""


def _digest(value, label):
    if not isinstance(value, str) or len(value) != 64 or set(value) - HASH_CHARS:
        raise ProvisionError(f'{label} must be a lowercase SHA-256 digest')
    return value


def _publisher_integrity(value, label):
    if not isinstance(value, str) or not value.startswith('sha512-'):
        raise ProvisionError(f'{label} must be a sha512-base64 integrity value')
    encoded = value.removeprefix('sha512-')
    try:
        digest = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ProvisionError(f'{label} must be a sha512-base64 integrity value') from exc
    if len(digest) != 64 or base64.b64encode(digest).decode('ascii') != encoded:
        raise ProvisionError(f'{label} must contain a canonical SHA-512 digest')
    return digest.hex()


def _relative_path(value):
    if value is None:
        return None
    if (not isinstance(value, str) or not value or '\\' in value or
            any(ord(character) < 32 or ord(character) == 127 for character in value)):
        raise ProvisionError('artifact path must be a nonempty POSIX relative path')
    parts = value.split('/')
    if value.startswith('/') or any(part in ('', '.', '..') for part in parts):
        raise ProvisionError(f'unsafe artifact path: {value}')
    return PurePosixPath(value).parts


def _version(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'\d+\.\d+(?:\.\d+)?', value):
        raise ProvisionError(f'{label} must be a numeric macOS version')
    pieces = [int(piece) for piece in value.split('.')]
    return tuple((pieces + [0] * 3)[:3])


def _maximum_version(record, field, minimum, label):
    """An omitted upper bound is unbounded; a supplied one is exclusive."""
    if field not in record:
        return None
    maximum = _version(record[field], label)
    if maximum <= minimum:
        raise ProvisionError(f'{label} must be greater than the minimum macOS version')
    return maximum


def _source_url(value, label):
    if value is None:
        return
    if not isinstance(value, str):
        raise ProvisionError(f'{label} must be an HTTPS URL')
    try:
        parsed = urlsplit(value)
        valid = parsed.scheme == 'https' and bool(parsed.hostname) and not parsed.username and not parsed.password
    except ValueError:
        valid = False
    if not valid:
        raise ProvisionError(f'{label} must be an HTTPS URL without credentials')


def load_manifest(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProvisionError(f'cannot read provisioning manifest: {exc}') from exc
    if not isinstance(data, dict) or data.get('schema_version') != 1:
        raise ProvisionError('unsupported provisioning manifest schema')
    target = data.get('target')
    if not isinstance(target, dict) or target.get('os') != 'macos' or target.get('architecture') != 'arm64':
        raise ProvisionError('target must be macos arm64')
    target_version = _version(target.get('minimum_version'), 'target minimum_version')
    target_maximum = _maximum_version(target, 'maximum_version_exclusive', target_version,
                                      'target maximum_version_exclusive')
    artifacts = data.get('artifacts')
    if not isinstance(artifacts, list) or not artifacts:
        raise ProvisionError('artifacts must be a nonempty list')
    seen = set()
    for item in artifacts:
        if not isinstance(item, dict):
            raise ProvisionError('artifact must be an object')
        artifact_id = item.get('id')
        if not isinstance(artifact_id, str) or not artifact_id or artifact_id in seen:
            raise ProvisionError(f'invalid or duplicate artifact id: {artifact_id}')
        seen.add(artifact_id)
        if item.get('kind') not in KINDS:
            raise ProvisionError(f'{artifact_id}: unknown artifact kind')
        if item.get('architecture') not in ('arm64', 'universal', 'any'):
            raise ProvisionError(f'{artifact_id}: invalid architecture')
        if not isinstance(item.get('version'), str) or not item['version']:
            raise ProvisionError(f'{artifact_id}: version is required')
        minimum = _version(item.get('minimum_macos'), f'{artifact_id} minimum_macos')
        maximum = _maximum_version(item, 'maximum_macos_exclusive', minimum,
                                   f'{artifact_id} maximum_macos_exclusive')
        if minimum > target_version:
            raise ProvisionError(f'{artifact_id}: requires newer macOS than target profile')
        if maximum is not None and (target_maximum is None or target_maximum > maximum):
            raise ProvisionError(f'{artifact_id}: does not support the entire target macOS range')
        _relative_path(item.get('path'))
        if item.get('sha256_local') is not None:
            _digest(item['sha256_local'], f'{artifact_id} sha256_local')
        if item.get('publisher_sha256') is not None:
            _digest(item['publisher_sha256'], f'{artifact_id} publisher_sha256')
        if item.get('publisher_integrity') is not None:
            _publisher_integrity(item['publisher_integrity'], f'{artifact_id} publisher_integrity')
        signature = item.get('publisher_signature')
        if signature is not None:
            if (item['kind'] != 'host_tool' or not isinstance(signature, dict) or
                    signature.get('format') != 'apple_pkg' or
                    signature.get('signer') != 'Apple Software' or
                    not isinstance(signature.get('package_name'), str) or
                    not signature['package_name'].endswith('.pkg') or
                    '/' in signature['package_name'] or '\\' in signature['package_name']):
                raise ProvisionError(f'{artifact_id}: invalid Apple package signature evidence')
            _digest(signature.get('certificate_sha256'),
                    f'{artifact_id} publisher_signature certificate_sha256')
        _source_url(item.get('source_url'), f'{artifact_id} source_url')
        _source_url(item.get('publisher_reference'), f'{artifact_id} publisher_reference')
        blockers = item.get('readiness_blockers', [])
        if not isinstance(blockers, list) or any(not isinstance(value, str) or not value.strip()
                                                 for value in blockers):
            raise ProvisionError(f'{artifact_id}: readiness_blockers must be nonempty strings')
        components = item.get('components', [])
        if not isinstance(components, list):
            raise ProvisionError(f'{artifact_id}: components must be a list')
        component_ids = set()
        for component in components:
            if not isinstance(component, dict):
                raise ProvisionError(f'{artifact_id}: component must be an object')
            component_id = component.get('id')
            if not isinstance(component_id, str) or not component_id or component_id in component_ids:
                raise ProvisionError(f'{artifact_id}: invalid or duplicate component id')
            component_ids.add(component_id)
            if not _relative_path(component.get('path')):
                raise ProvisionError(f'{artifact_id} component {component_id}: path is required')
            _digest(component.get('sha256_local'),
                    f'{artifact_id} component {component_id} sha256_local')
            if component.get('publisher_sha256') is not None:
                _digest(component['publisher_sha256'],
                        f'{artifact_id} component {component_id} publisher_sha256')
    return data


def _hash_staged_file(root, relative, algorithm='sha256'):
    """Walk from the supplied root without following any artifact symlink."""
    parts = _relative_path(relative)
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | getattr(os, 'O_NOFOLLOW', 0)
    file_flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | os.O_NONBLOCK
    opened = []
    try:
        directory = os.open(root, directory_flags)
        opened.append(directory)
        for part in parts[:-1]:
            directory = os.open(part, directory_flags, dir_fd=directory)
            opened.append(directory)
        file_fd = os.open(parts[-1], file_flags, dir_fd=directory)
        opened.append(file_fd)
        if not stat.S_ISREG(os.fstat(file_fd).st_mode):
            raise ProvisionError(f'{relative}: staged artifact is not a regular file')
        digest = hashlib.new(algorithm)
        with os.fdopen(os.dup(file_fd), 'rb') as handle:
            while chunk := handle.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()
    finally:
        for descriptor in reversed(opened):
            os.close(descriptor)


def assess(root, manifest, macos_version=None):
    """Return one status per artifact without changing the supplied root."""
    if macos_version is not None:
        actual = _version(macos_version, 'requested macOS version')
        target = manifest['target']
        minimum = _version(target['minimum_version'], 'target minimum_version')
        maximum = _maximum_version(target, 'maximum_version_exclusive', minimum,
                                   'target maximum_version_exclusive')
        if actual < minimum or (maximum is not None and actual >= maximum):
            raise ProvisionError(f'macOS {macos_version} is outside the declared target profile range')
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ProvisionError('provisioning root must be an existing real directory')
    records = []
    for item in manifest['artifacts']:
        problems = []
        relative = item.get('path')
        kind = item['kind']
        if item['version'].startswith('pending'):
            problems.append('version not pinned')
        if not relative:
            problems.append('artifact not staged')
        else:
            try:
                actual = _hash_staged_file(root, relative)
            except (OSError, ProvisionError) as exc:
                problems.append(f'cannot verify staged file: {exc}')
            else:
                expected = item.get('sha256_local')
                if not expected:
                    problems.append('local SHA-256 not recorded')
                elif actual != expected:
                    problems.append('local SHA-256 mismatch')
                publisher = item.get('publisher_sha256')
                if publisher and actual != publisher:
                    problems.append('publisher SHA-256 mismatch')
                integrity = item.get('publisher_integrity')
                if integrity is not None:
                    expected_integrity = _publisher_integrity(integrity, f"{item['id']} publisher_integrity")
                    try:
                        actual_integrity = _hash_staged_file(root, relative, 'sha512')
                    except (OSError, ProvisionError) as exc:
                        problems.append(f'cannot verify publisher integrity: {exc}')
                    else:
                        if actual_integrity != expected_integrity:
                            problems.append('publisher SHA-512 integrity mismatch')
        if kind in PUBLISHER_KINDS:
            if not item.get('source_url'):
                problems.append('source URL not recorded')
            if not item.get('license') or item['license'] == 'unreviewed':
                problems.append('license not reviewed')
            if not item.get('publisher_reference') or not (item.get('publisher_sha256') or
                                                            item.get('publisher_integrity') or
                                                            item.get('publisher_signature')):
                problems.append('publisher authenticity evidence not recorded')
            if item.get('publisher_reviewed') is not True:
                problems.append('publisher evidence not reviewed')
        for blocker in item.get('readiness_blockers', []):
            if not isinstance(blocker, str) or not blocker.strip():
                raise ProvisionError(f"{item['id']}: readiness blockers must be nonempty strings")
            problems.append(blocker)
        components = item.get('components', [])
        if not isinstance(components, list):
            raise ProvisionError(f"{item['id']}: components must be a list")
        component_ids = set()
        for component in components:
            if not isinstance(component, dict):
                raise ProvisionError(f"{item['id']}: component must be an object")
            component_id = component.get('id')
            if not isinstance(component_id, str) or not component_id or component_id in component_ids:
                raise ProvisionError(f"{item['id']}: invalid or duplicate component id")
            component_ids.add(component_id)
            component_path = _relative_path(component.get('path'))
            local_digest = _digest(component.get('sha256_local'),
                                   f"{item['id']} component {component_id} sha256_local")
            publisher_digest = component.get('publisher_sha256')
            if publisher_digest is not None:
                _digest(publisher_digest,
                        f"{item['id']} component {component_id} publisher_sha256")
            try:
                component_actual = _hash_staged_file(root, '/'.join(component_path))
            except (OSError, ProvisionError) as exc:
                problems.append(f"component {component_id} cannot be verified: {exc}")
                continue
            if component_actual != local_digest:
                problems.append(f'component {component_id} local SHA-256 mismatch')
            if publisher_digest and component_actual != publisher_digest:
                problems.append(f'component {component_id} publisher SHA-256 mismatch')
        if kind in DERIVED_KINDS:
            if not item.get('build_provenance'):
                problems.append('offline build provenance not recorded')
            if not item.get('license') or item['license'] == 'unreviewed':
                problems.append('license not reviewed')
        records.append({'id': item['id'], 'kind': kind, 'path': relative,
                        'ready': not problems, 'problems': problems})
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('plan', 'verify'))
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--macos-version', help='Check an explicit target macOS version against the profile')
    args = parser.parse_args(argv)
    manifest_path = args.manifest or args.root / 'config/provisioning.json'
    try:
        records = assess(args.root, load_manifest(manifest_path), args.macos_version)
    except ProvisionError as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2
    for record in records:
        label = 'READY' if record['ready'] else 'BLOCKED'
        print(f"{label} {record['id']} ({record['kind']}): " +
              ('; '.join(record['problems']) if record['problems'] else record['path']))
    ready = sum(record['ready'] for record in records)
    print(f'Provisioning: {ready}/{len(records)} artifacts ready for the declared macOS arm64 profile')
    if args.macos_version is not None:
        print(f'Requested macOS {args.macos_version} is within the declared profile range')
    return 0 if args.command == 'plan' or ready == len(records) else 1


if __name__ == '__main__':
    raise SystemExit(main())

"""Verify a private candidate archive and produce a checksum and inventory.

Automated checks do not replace manual privacy, license or physical review.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tarfile
import tempfile

import build_ui
import check_release
import package_inventory

REQUIRED = {
    'bootstrap.sh', 'Makefile', 'GETTING_STARTED.md', 'TECHNICAL_GUIDE.md',
    'LICENSE', 'THIRD_PARTY_NOTICES.md', 'config/release-dependencies.json',
    'resources/maps/DATA_NOTICE.md',
    'scripts/serve_ui_offline.sh', 'scripts/onboarding_storage.sh', 'scripts/relocate_venv.py',
    'frontend/dist/index.html', 'manual/index.html',
    'docs/onboarding/TROUBLESHOOTING.md',
    'docs/onboarding/STORAGE_COMPATIBILITY.md',
    'docs/releases/v0.1.0-alpha.4.md', 'docs/releases/v0.1.0-alpha.5.md',
    'docs/releases/v0.1.0-alpha.6-rc.1.md', 'docs/knowledge/knowledge-index.md',
    'scripts/upgrade_alpha4.py', 'src/offline_kit/library_selection.py', 'src/offline_kit/knowledge_index_seed.py', 'schemas/dir-ui-observation.schema.json',
    'src/offline_kit/maps/world_api.py', 'scripts/path_bootstrap.py', 'docs/maps/CUSTOM_AREAS.md',
    'frontend/src/App.tsx', 'frontend/index.html', 'packages/ui/src/primitives.tsx',
    'docs/product/fixtures/alpha/catalog.json',
    'docs/site/build_volume.py', 'docs/site/prepare.py', 'docs/site/package-lock.json',
    'docs/site/src/overview.md', 'docs/manual/reference-files.txt',
    'docs/M7_PORTABILITY_RECOVERY.md', 'tests/ui/check_packaged_manual.py',
    *build_ui.BOUND_INPUTS,
    *check_release.ONBOARDING_FILES,
}
PRIVATE = check_release.PRIVATE_ROOTS
LOCAL_PATH = re.compile(rb'/(?:Users|home)/[A-Za-z0-9_.-]+/')
MAX_BYTES = 512 * 1024 * 1024


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _fingerprint(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def verify(archive, out, *, required=REQUIRED, source_commit=None, package_version=None, expected_inventory=None):
    if expected_inventory is not None and package_version is None:
        raise ValueError('An expected inventory requires an explicit package version')
    # Verify and hash the same regular file; never follow a replaced archive path.
    with os.fdopen(os.open(archive, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        initial = os.fstat(stream.fileno())
        if not stat.S_ISREG(initial.st_mode):
            raise ValueError('Archive must be a regular file')
        return _verify(archive, out, stream, initial, required=required,
                       source_commit=source_commit, package_version=package_version, expected_inventory=expected_inventory)


def _verify(archive, out, stream, initial, *, required, source_commit, package_version, expected_inventory):
    # Trust the checkout's manifest, never a replacement supplied by the archive.
    manifest = check_release.ROOT / 'config/map-viewer.json'
    assets = json.loads(manifest.read_text())['assets']
    overview = {'maps/packages/global-overview/' + name: metadata
                for name, metadata in assets.items()}
    notice = (check_release.ROOT / 'resources/maps/DATA_NOTICE.md').read_bytes()
    overview['maps/packages/global-overview/NOTICE.md'] = {
        'bytes': len(notice), 'sha256': hashlib.sha256(notice).hexdigest()}
    gazetteer_path = check_release.ROOT / 'config/map-gazetteer.json'
    gazetteer = json.loads(gazetteer_path.read_text())
    if gazetteer['path'] != 'maps/packages/gazetteer/natural-earth-5.1.2-5.1.1/places.sqlite':
        raise ValueError('Invalid gazetteer destination')
    overview[gazetteer['path']] = {k: gazetteer[k] for k in ('bytes', 'sha256')}
    files = {}
    inventory_paths = package_inventory.InventoryPaths()
    review = []
    total = 0
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        with tarfile.open(fileobj=stream, mode='r:gz') as bundle:
            for member in bundle:
                parts = PurePosixPath(member.name).parts
                if (not member.isfile() or len(parts) < 2 or parts[0] != 'offline-kit'
                        or any(p in ('..', '.') for p in parts)
                        or '\\' in member.name):
                    raise ValueError('Unsafe archive member')
                # Validate the original spelling before PurePosixPath can collapse aliases.
                package_inventory.canonical_path(member.name)
                name = inventory_paths.add('/'.join(parts[1:]))
                if name in files or '.git' in parts:
                    raise ValueError('Duplicate or private history member')
                if ((parts[1] in PRIVATE and name not in check_release.ONBOARDING_FILES
                     and name not in overview)
                        or any(p == '.env' or p.startswith('.env.') for p in parts)
                        or Path(name).suffix in ('.key', '.pem', '.p12', '.pfx')):
                    raise ValueError('Private-data archive member: ' + name)
                total += member.size
                if total > MAX_BYTES or len(files) >= 20000:
                    raise ValueError('Archive exceeds expected bounds')
                raw = bundle.extractfile(member).read()
                for kind, pattern in check_release.SECRET_PATTERNS.items():
                    if pattern.search(raw):
                        raise ValueError('Possible credential pattern: ' + kind + ' in ' + name)
                if LOCAL_PATH.search(raw):
                    review.append({'path': name, 'reason': 'local-path pattern; manual review required'})
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
                files[name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        missing = (required | overview.keys() | {'config/map-viewer.json'}) - files.keys()
        if missing:
            raise ValueError('Missing release files: ' + ', '.join(sorted(missing)))
        if files.get('config/map-gazetteer.json', {}).get('sha256') != digest(gazetteer_path):
            raise ValueError('Unexpected gazetteer manifest')
        if files['config/map-viewer.json']['sha256'] != digest(manifest):
            raise ValueError('Unexpected overview manifest')
        for name, expected in overview.items():
            if files[name] != expected:
                raise ValueError('Incorrect overview asset: ' + name)
        references = {'manual/references/' + name for name in
                      (root / 'docs/manual/reference-files.txt').read_text().splitlines()}
        actual_references = {name for name in files if name.startswith('manual/references/')}
        if references != actual_references:
            raise ValueError('Handbook reference files differ from the distribution allowlist')
        if files['LICENSE']['sha256'] != check_release.LICENSE_SHA256:
            raise ValueError('Unexpected project license')
        for name in ('bootstrap.sh', 'scripts/serve_ui_offline.sh', 'scripts/onboarding_storage.sh'):
            subprocess.run(['bash', '-n', str(root / name)], check=True)
        dependencies = (root / 'config/release-dependencies.json').read_bytes()
    stream.seek(0)
    sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    current = archive.lstat()
    if (not stat.S_ISREG(current.st_mode) or
            _fingerprint(os.fstat(stream.fileno())) != _fingerprint(initial) or
            _fingerprint(current) != _fingerprint(initial)):
        raise ValueError('Archive changed during verification')
    source = source_commit or subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    report = {'source_commit': source, 'archive': archive.name, 'sha256': sha,
              'files': files, 'local_path_review': review, 'automated_checks': 'passed',
              'human_privacy_and_license_review': 'pending',
              'physical_validation': 'pending', 'reproducibility': 'not measured'}
    inventory = package_inventory.build(files=files, source_commit=source,
        package_version=package_version, archive={'name':archive.name, 'bytes':initial.st_size, 'sha256':sha})
    if expected_inventory is not None:
        with os.fdopen(os.open(expected_inventory, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as supplied:
            info = os.fstat(supplied.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 16 * 1024**2:
                raise ValueError('Package inventory must be a bounded regular file')
            raw = supplied.read(16 * 1024**2 + 1)
        if len(raw) > 16 * 1024**2:
            raise ValueError('Package inventory exceeds the size limit')
        package_inventory.validate_against(package_inventory.loads(raw), files=files,
            archive=inventory['archive'], source_commit=source, package_version=package_version)
    (out / 'release-dependencies.json').write_bytes(dependencies)
    (out / (archive.name + '.sha256')).write_text(f'{sha}  {archive.name}\n')
    (out / 'package-inventory.json').write_text(package_inventory.dumps(inventory))
    (out / 'rc-inventory.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(f'{len(files)} files verified; {len(review)} local-path review findings; SHA-256 {sha}')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--package-version', help='Release identity; defaults to revision-<source commit>')
    parser.add_argument('--inventory', type=Path, help='Compare supplied inventory with independently verified bytes; requires --package-version')
    args = parser.parse_args()
    verify(args.archive, args.out, package_version=args.package_version, expected_inventory=args.inventory)

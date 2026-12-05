#!/usr/bin/env python3
"""Print verified, compatible offline CLT installation instructions; never install."""
import platform
from pathlib import Path
import shlex
import subprocess
import sys

from provision import ProvisionError, _version, assess, load_manifest

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ('provisioning-m1.json', 'provisioning-m5-runtime.json', 'provisioning.json')


def staged_installer(root, macos, architecture):
    """Use only the reviewed profiles; no arbitrary filename/version guessing."""
    if architecture != 'arm64':
        raise ProvisionError('No reviewed Command Line Tools profile for this architecture')
    actual = _version(macos, 'current macOS')
    root = Path(root)
    if root.is_symlink() or (root / 'config').is_symlink():
        raise ProvisionError('Symlinked provisioning directories are not accepted')
    problems = []
    for name in PROFILES:
        path = root / 'config' / name
        if path.is_symlink():
            raise ProvisionError('Symlinked provisioning manifest is not accepted')
        if not path.exists():
            continue
        manifest = load_manifest(path)
        target = manifest['target']
        if actual < _version(target['minimum_version'], 'minimum macOS'):
            continue
        maximum = target.get('maximum_version_exclusive')
        if maximum and actual >= _version(maximum, 'maximum macOS'):
            continue
        for item in manifest['artifacts']:
            if item['id'] != 'git-host' or not item.get('publisher_signature'):
                continue
            if not (item.get('path') or '').endswith('.dmg'):
                raise ProvisionError('Reviewed Command Line Tools artifact must be a DMG')
            records = assess(root, {**manifest, 'artifacts': [item]}, macos)
            if records[0]['ready']:
                return root / item['path'], item['publisher_signature']['package_name']
            problems.extend(records[0]['problems'])
    raise ProvisionError('; '.join(problems) or
                         f'No reviewed staged Command Line Tools installer for macOS {macos}')


def main():
    try:
        if platform.system() != 'Darwin':
            raise ProvisionError('Offline Command Line Tools setup requires macOS')
        macos = subprocess.check_output(['sw_vers', '-productVersion'], text=True).strip()
        archive, package = staged_installer(ROOT, macos, platform.machine())
    except (ProvisionError, OSError, subprocess.SubprocessError) as exc:
        print(f'Offline installer unavailable: {exc}', file=sys.stderr)
        return 1
    print(f'Verified staged bytes and recorded Apple signature evidence for macOS {macos}.')
    print('In Finder, press Command-Shift-G and paste this folder:')
    print(f'  {archive.parent}')
    print(f'Open {archive.name} and locate {package} inside it.')
    print('Before installation, open a second Terminal and type: pkgutil --check-signature ')
    print('Drag the mounted package into that Terminal and press Return; require signed Apple Software.')
    print('Stop if Apple reports a signature or compatibility error; do not bypass its checks.')
    print('Follow the installer, accept its license, and enter your Mac administrator password.')
    print('Keep networking disconnected for offline acceptance. Then rerun:')
    print(f'  bash {shlex.quote(str(ROOT / "bootstrap.sh"))} developer-tools')
    print('This checks staged bytes, not installation success or a fresh native signature assessment.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

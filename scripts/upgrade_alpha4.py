"""Upgrade a stopped Alpha.4 folder by atomically exchanging an APFS clone."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

SOURCE = Path(__file__).resolve().parents[1]
MARK = '.alpha5-rollback.json'
ADDITIONS = (
    'schemas/library-selection.schema.json', 'src/offline_kit/library_selection.py',
    'scripts/upgrade_alpha4.py', 'config/alpha4-upgrade.json', 'docs/releases/v0.1.0-alpha.5.md',
    'docs/releases/v0.1.0-alpha.6-rc.1.md', 'config/release-acceptance.json',
    'scripts/run_release_acceptance.py', 'scripts/validate_release_acceptance.py', 'scripts/traffic.mjs',
    'src/offline_kit/diagnostics.py', 'frontend/src/Diagnostics.tsx', 'frontend/src/diagnostics.css',
    'docs/privacy.md', 'docs/UI_PRIVACY_AND_RETENTION.md', 'docs/ui/LOCAL_DIAGNOSTICS.md',
    'resources/maps/DATA_NOTICE.md',
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def native(call, a, b, flags):
    lib = ctypes.CDLL(None, use_errno=True)
    if getattr(lib, call)(os.fsencode(a), os.fsencode(b), flags):
        raise OSError(ctypes.get_errno(), call + ' failed. No folder was exchanged.')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stopped(root):
    result = subprocess.run(['/usr/sbin/lsof', '-nP', '-t', '+D', str(root)],
                            capture_output=True)
    require(result.returncode == 1 and not result.stdout and not result.stderr,
            'Close open files and processes in both kits. Run from outside the kit.')


def checked(root, name):
    path = root / name
    require(path.is_relative_to(root) and path.resolve() == path and not path.is_symlink(),
            'Unsafe path in kit')
    return path


def upgrade(target, rollback=False):
    root = target.absolute()
    require(root.is_dir() and root == root.resolve() and not root.is_mount()
            and root != SOURCE and root not in SOURCE.parents and SOURCE not in root.parents,
            'Choose a separate, real installation folder below the APFS volume root.')
    volume = next(p for p in root.parents if p.is_mount())
    info = plistlib.loads(subprocess.check_output(['/usr/sbin/diskutil','info','-plist',str(volume)]))
    require(info.get('FilesystemType') == 'apfs' and volume.parent == Path('/Volumes'),
            'Use a mounted APFS data volume.')
    backup = root.with_name(root.name + '.alpha4-backup')
    stopped(root)
    if rollback:
        require(backup.is_dir() and not backup.is_symlink(), 'Missing backup folder.')
        stopped(backup)
        marker = json.loads(checked(root, MARK).read_text())
        require(marker == [root.stat().st_ino, backup.stat().st_ino], 'Backup does not match.')
        native('renamex_np', root, backup, 2)  # RENAME_SWAP keeps both copies.
        print('Alpha.4 restored. The backup folder now holds the upgraded workspace.')
        return
    require(not os.path.lexists(backup) and not os.path.lexists(root / MARK),
            'Existing backup or upgrade marker. Keep both folders safe.')
    baseline = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
    for name, sha in baseline.items():
        old = checked(root, name)
        require(old.is_file() and digest(old) == sha, 'Missing or modified Alpha.4 file: ' + name)
    for name in ADDITIONS:
        require(not os.path.lexists(checked(root, name)), 'File already exists: ' + name)
    require(shutil.disk_usage(root).free > 256*1024**2, 'Free at least 256 MiB before upgrading.')
    native('clonefile', root, backup, 1)  # CLONE_NOFOLLOW
    for name in (*baseline, *ADDITIONS):
        src = checked(SOURCE, name)
        dest = checked(backup, name)
        require(src.is_file(), 'Use the extracted release archive.')
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        require(digest(src) == digest(dest), 'Copy failed.')
    for name in ('frontend/dist', 'manual'):
        src = checked(SOURCE, name)
        dest = checked(backup, name)
        require(src.is_dir() and dest.is_dir(), 'Missing packaged interface or manual.')
        previous = checked(backup, name + '.alpha4')
        require(not os.path.lexists(previous), 'Existing saved interface.')
        dest.rename(previous)
        shutil.copytree(src, dest)
    checked(backup, MARK).write_text(json.dumps([backup.stat().st_ino, root.stat().st_ino]))
    stopped(root)
    native('renamex_np', root, backup, 2)
    print('Alpha.6 RC1 ready at the original path. Keep the adjacent .alpha4-backup folder.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path)
    parser.add_argument('--rollback', action='store_true')
    args = parser.parse_args()
    try:
        upgrade(args.target, args.rollback)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))

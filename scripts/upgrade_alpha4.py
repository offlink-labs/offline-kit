"""Upgrade a stopped Alpha.4 folder by atomically exchanging an APFS clone."""
import argparse
import ctypes
import fcntl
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
    'resources/maps/DATA_NOTICE.md', 'scripts/package_inventory.py',
    'schemas/package-inventory-v1.schema.json', 'src/offline_kit/legacy_startup.py',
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


def user_files(root, *, previous=False):
    """Fingerprint data outside the shipped-file manifest.

    Refuse links and nonregular entries: a rollback decision cannot be based on
    an incomplete traversal. The sibling clone must be inspected the same way.
    """
    baseline = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
    expected = baseline if previous else {name: digest(checked(SOURCE, name))
                                         for name in (*baseline, *ADDITIONS)}
    def retained(relative, path):
        value = digest(path)
        return value if value != expected.get(relative) else None
    def walk_error(error):
        raise error
    result = {}
    for child in root.iterdir():
        if child.name in ('frontend', 'manual', 'manual.alpha4') or child.name == MARK:
            continue
        if child.is_symlink():
            raise ValueError('Cannot compare linked workspace data before rollback')
        if child.is_file():
            relative = child.name
            value = retained(relative, child)
            if value is not None:
                result[relative] = value
        elif child.is_dir():
            for current, dirs, files in os.walk(child, followlinks=False, onerror=walk_error):
                for name in dirs + files:
                    path = Path(current) / name
                    if path.is_symlink():
                        raise ValueError('Cannot compare linked workspace data before rollback')
                for name in files:
                    path = Path(current) / name
                    relative = path.relative_to(root).as_posix()
                    if not path.is_file():
                        raise ValueError('Cannot compare non-file workspace data before rollback')
                    value = retained(relative, path)
                    if value is not None:
                        result[relative] = value
        else:
            raise ValueError('Cannot compare non-file workspace data before rollback')
    for name in expected:
        if not (root / name).exists():
            result[name] = '<missing>'
    return result


def verify_baseline(root, baseline):
    """The retained-copy option permits later user edits, never damaged app code."""
    for name, sha in baseline.items():
        old = checked(root, name)
        require(old.is_file() and digest(old) == sha, 'Missing or modified Alpha.4 file: ' + name)


def verify_rollback_trees(root, backup):
    """Compare redundant retained copies; this is not publisher authentication."""
    for name in ('frontend/dist', 'manual'):
        original, retained = checked(backup, name), checked(root, name + '.alpha4')
        require(original.is_dir() and retained.is_dir(),
                'Previous interface or manual is missing. Keep both folders and use a verified prior release.')
        require(tree_hashes(original) == tree_hashes(retained),
                'Previous interface or manual copies differ. Keep both folders and use a verified prior release.')


def upgrade(target, rollback=False, retain_upgraded_copy=False):
    # Pin and lock the parent: the installation inode changes during exchange.
    # No lock file is created, and an interrupted process releases the lock.
    parent = target.absolute().parent
    require(parent.resolve() == parent, 'Choose a real installation parent.')
    fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Another update is using this installation parent.') from exc
        identity = os.fstat(fd)
        _upgrade(target, rollback, retain_upgraded_copy,
                 parent_identity=(identity.st_dev, identity.st_ino))
    finally:
        os.close(fd)


def tree_files(root):
    require(root.is_dir() and not root.is_symlink(), 'Missing real packaged directory.')
    def walk_error(error):
        raise error
    for current, dirs, files in os.walk(root, followlinks=False, onerror=walk_error):
        for name in dirs + files:
            path = Path(current) / name
            require(not path.is_symlink(), 'Packaged trees must not contain links.')
        for name in files:
            path = Path(current) / name
            require(path.is_file(), 'Packaged trees must contain regular files.')
            yield path


def tree_hashes(root):
    return {path.relative_to(root).as_posix(): digest(path) for path in tree_files(root)}


def space_budget(root, names):
    # Conservatively budget a full copy; do not promise APFS clone savings.
    files = list(tree_files(root)) + [checked(SOURCE, name) for name in names]
    for name in ('frontend/dist', 'manual'):
        files.extend(tree_files(checked(SOURCE, name)))
    return sum(((path.stat().st_size + 4095) // 4096) * 4096 for path in files) + 256 * 1024**2


def _upgrade(target, rollback=False, retain_upgraded_copy=False, *, parent_identity=None):
    root = target.absolute()
    require(root.is_dir() and root == root.resolve() and not root.is_mount()
            and root != SOURCE and root not in SOURCE.parents and SOURCE not in root.parents,
            'Choose a separate, real installation folder below the APFS volume root.')
    volume = next(p for p in root.parents if p.is_mount())
    info = plistlib.loads(subprocess.check_output(['/usr/sbin/diskutil','info','-plist',str(volume)]))
    require(info.get('FilesystemType') == 'apfs' and volume.parent == Path('/Volumes'),
            'Use a mounted APFS data volume.')
    require(all(isinstance(info.get(key), str) and info[key] for key in
                ('VolumeUUID', 'DeviceIdentifier')) and info.get('MountPoint') == str(volume),
            'Cannot verify the mounted volume identity.')
    root_identity = (root.stat().st_dev, root.stat().st_ino)
    def unchanged_volume():
        parent = root.parent.stat()
        require(parent_identity == (parent.st_dev, parent.st_ino),
                'Installation parent changed; keep both folders.')
        current = plistlib.loads(subprocess.check_output(
            ['/usr/sbin/diskutil', 'info', '-plist', str(volume)]))
        require(all(current.get(key) == info.get(key) for key in
                    ('VolumeUUID', 'DeviceIdentifier', 'FilesystemType', 'MountPoint'))
                and (root.stat().st_dev, root.stat().st_ino) == root_identity,
                'Installation or volume changed; keep both folders and reconnect the original drive.')
    backup = root.with_name(root.name + '.alpha4-backup')
    stopped(root)
    if rollback:
        require(backup.is_dir() and not backup.is_symlink(), 'Missing backup folder.')
        stopped(backup)
        marker = json.loads(checked(root, MARK).read_text())
        require(marker == [root.stat().st_ino, backup.stat().st_ino], 'Backup does not match.')
        baseline = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
        verify_baseline(backup, baseline)
        verify_rollback_trees(root, backup)
        current_data = user_files(root)
        old_data = user_files(backup, previous=True)
        changed = sorted(name for name in old_data.keys() | current_data.keys()
                         if old_data.get(name) != current_data.get(name))
        if changed and not retain_upgraded_copy:
            raise ValueError(f'{len(changed)} data path(s) changed since upgrade. Rollback is blocked. ' +
                             'Inspect the adjacent copy, then rerun with --retain-upgraded-copy to keep later edits there.')
        stopped(root)
        stopped(backup)
        require(user_files(root) == current_data and user_files(backup, previous=True) == old_data,
                'Workspace data changed during rollback check')
        verify_rollback_trees(root, backup)
        unchanged_volume()
        native('renamex_np', root, backup, 2)  # RENAME_SWAP keeps both copies.
        require(user_files(backup) == current_data,
                'Adjacent upgraded copy differs after rollback; inspect both folders.')
        print('Alpha.4 restored. The backup folder now holds the upgraded workspace.')
        return
    if (root / MARK).is_file() and backup.is_dir():
        marker = json.loads(checked(root, MARK).read_text())
        require(not backup.is_symlink() and marker == [root.stat().st_ino, backup.stat().st_ino],
                'Backup does not match. Keep both folders safe.')
        baseline = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
        require(all(checked(root, name).is_file() and digest(checked(root, name)) == digest(checked(SOURCE, name))
                    for name in (*baseline, *ADDITIONS)),
                'Completed update differs from this release. Keep both folders safe.')
        require(all(tree_hashes(checked(root, name)) == tree_hashes(checked(SOURCE, name))
                    for name in ('frontend/dist', 'manual')),
                'Completed packaged interface or manual differs. Keep both folders safe.')
        unchanged_volume()
        print('This update is already complete. Keep the adjacent .alpha4-backup folder.')
        return
    require(not os.path.lexists(backup) and not os.path.lexists(root / MARK),
            'Existing backup or upgrade marker. Keep both folders safe.')
    baseline = json.loads((SOURCE/'config/alpha4-upgrade.json').read_text())
    verify_baseline(root, baseline)
    for name in ADDITIONS:
        require(not os.path.lexists(checked(root, name)), 'File already exists: ' + name)
    budget = space_budget(root, (*baseline, *ADDITIONS))
    require(shutil.disk_usage(root).free >= budget,
            f'Free at least {budget} bytes for a full recovery copy, replacements and reserve.')
    print(f'Conservative additional space budget: {budget} bytes.')
    original_data = user_files(root, previous=True)
    native('clonefile', root, backup, 1)  # CLONE_NOFOLLOW
    require(user_files(backup, previous=True) == original_data, 'Recovery copy verification failed.')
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
        expected_tree = tree_hashes(src)
        shutil.copytree(src, dest)
        require(tree_hashes(dest) == expected_tree, 'Packaged tree verification failed.')
    checked(backup, MARK).write_text(json.dumps([backup.stat().st_ino, root.stat().st_ino]))
    stopped(root)
    require(user_files(root, previous=True) == original_data, 'Workspace changed during staging.')
    require(user_files(backup) == original_data, 'Staged workspace data differs from the original.')
    unchanged_volume()
    native('renamex_np', root, backup, 2)
    print('Alpha.6 RC1 ready at the original path. Keep the adjacent .alpha4-backup folder.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path)
    parser.add_argument('--rollback', action='store_true')
    parser.add_argument('--retain-upgraded-copy', action='store_true',
                        help='Allow rollback with later edits; they remain in the adjacent upgraded copy')
    args = parser.parse_args()
    try:
        upgrade(args.target, args.rollback, args.retain_upgraded_copy)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))

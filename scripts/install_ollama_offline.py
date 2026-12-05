#!/usr/bin/env python3
"""Install the reviewed staged Ollama ZIP locally, without fetching anything."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import plistlib
import posixpath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MAX_ARCHIVE = 1_000_000_000
MAX_EXPANDED = 3_000_000_000


class SetupError(ValueError):
    pass


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d+(?:\.\d+){1,2}', value):
        raise SetupError('Invalid macOS version in staged metadata')
    return tuple((list(map(int, value.split('.'))) + [0, 0])[:3])


@contextmanager
def staged_file(root, relative):
    """Open a regular SSD file through directory descriptors, without symlinks."""
    parts = PurePosixPath(relative).parts
    if (not parts or relative.startswith('/') or '\\' in relative or
            any(part in ('', '.', '..') for part in relative.split('/'))):
        raise SetupError('Unsafe staged artifact path')
    descriptors = []
    try:
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        descriptors.append(fd)
        device = os.fstat(fd).st_dev
        for part in parts[:-1]:
            fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            descriptors.append(fd)
            if os.fstat(fd).st_dev != device:
                raise SetupError('Staged path crosses the SSD filesystem')
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        descriptors.append(fd)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_dev != device:
            raise SetupError('Staged artifact must be a regular file on the SSD')
        with os.fdopen(os.dup(fd), 'rb') as stream:
            yield stream, info.st_size
    finally:
        for fd in reversed(descriptors):
            os.close(fd)


def artifact_record(root, macos):
    with staged_file(root, 'config/provisioning.json') as (stream, size):
        if size > 1_000_000:
            raise SetupError('Provisioning manifest is too large')
        manifest = json.load(stream)
    if not isinstance(manifest, dict) or not isinstance(manifest.get('artifacts'), list):
        raise SetupError('Provisioning manifest must contain an artifact list')
    matches = [item for item in manifest.get('artifacts', [])
               if isinstance(item, dict) and item.get('id') == 'ollama-host']
    if len(matches) != 1:
        raise SetupError('Exactly one staged ollama-host record is required')
    item = matches[0]
    digest = item.get('publisher_sha256', '')
    if (item.get('publisher_reviewed') is not True or
            not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest) or
            item.get('sha256_local') != digest or item.get('readiness_blockers') or
            item.get('architecture') not in ('arm64', 'universal') or
            item.get('kind') != 'host_tool' or not item.get('license') or
            not str(item.get('source_url', '')).startswith('https://') or
            not str(item.get('publisher_reference', '')).startswith('https://')):
        raise SetupError('Ollama requires reviewed publisher checksum, license and compatible staged metadata')
    if version(macos) < version(item.get('minimum_macos')):
        raise SetupError(f"Staged Ollama requires macOS {item['minimum_macos']} or newer")
    path = item.get('path')
    if not isinstance(path, str) or not path.startswith('installers/') or not path.endswith('.zip'):
        raise SetupError('Ollama ZIP is not registered under installers/')
    return item


def inspect_zip(path):
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if not entries or len(entries) > 10000 or sum(e.file_size for e in entries) > MAX_EXPANDED:
            raise SetupError('Ollama archive exceeds extraction limits')
        names, links = set(), set()
        for entry in entries:
            name = entry.filename.rstrip('/')
            parts = name.split('/')
            if (not name or parts[0] != 'Ollama.app' or '\\' in name or
                    any(part in ('', '.', '..') for part in parts) or name in names or
                    any(ord(ch) < 32 for ch in name) or entry.flag_bits & 1):
                raise SetupError('Unsafe or duplicate path in Ollama archive')
            names.add(name)
            mode = entry.external_attr >> 16
            if stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR, stat.S_IFLNK):
                raise SetupError('Unsupported special file in Ollama archive')
            if stat.S_ISLNK(mode):
                if entry.file_size > 4096:
                    raise SetupError('Oversized archive link')
                target = archive.read(entry).decode('utf-8')
                normalized = posixpath.normpath(posixpath.join(posixpath.dirname(name), target))
                if (not target or target.startswith('/') or '\\' in target or
                        not normalized.startswith('Ollama.app/') or '\x00' in target):
                    raise SetupError('Archive link escapes Ollama.app')
                links.add(name)
        for name in names:
            if any(str(parent) in links for parent in PurePosixPath(name).parents):
                raise SetupError('Archive writes through a symbolic link')
        if 'Ollama.app/Contents/Resources/ollama' not in names:
            raise SetupError('Archive does not contain the Ollama command')
        return sum(e.file_size for e in entries)


def command(args, label):
    result = subprocess.run(args, capture_output=True, text=True, timeout=180)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()[-1200:]
        raise SetupError(f'{label} failed: {detail}. No app was installed; macOS verification was not bypassed.')


def extract_archive(archive, destination):
    command(['/usr/bin/ditto', '-x', '-k', str(archive), str(destination)], 'Archive extraction')


def verify_app(app, item):
    for path in app.rglob('*'):
        if path.is_symlink():
            try:
                path.resolve(strict=True).relative_to(app.resolve())
            except (OSError, ValueError, RuntimeError) as exc:
                raise SetupError('Extracted app contains an unsafe or broken link') from exc
    with (app / 'Contents/Info.plist').open('rb') as stream:
        info = plistlib.load(stream)
    if (info.get('CFBundleIdentifier') != 'com.electron.ollama' or
            info.get('CFBundleShortVersionString') != item['version']):
        raise SetupError('Extracted app identity/version differs from the reviewed artifact')
    binary = app / 'Contents/Resources/ollama'
    if binary.is_symlink() or not binary.is_file() or not os.access(binary, os.X_OK):
        raise SetupError('Extracted Ollama command is missing or not executable')
    command(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(app)], 'Apple code signature check')
    command(['/usr/sbin/spctl', '--assess', '--type', 'execute', str(app)], 'macOS application assessment')


def real_directory(path):
    # Resolve the home directory before calling; reject symlinks below it.
    for node in (path, *path.parents):
        if node.is_symlink():
            raise SetupError(f'Application destination contains a symbolic link: {node}')
    if not path.is_dir():
        raise SetupError('Application destination is not a directory')


def install(root, applications, confirm, *, macos, verify_only=False,
            extract=extract_archive, verify=verify_app):
    root = Path(root)
    identity = root.stat()
    applications = Path(applications)
    destination = applications / 'Ollama.app'
    if not verify_only and os.path.lexists(destination):
        real_directory(applications)
        if destination.is_symlink() or not (destination / 'Contents/Resources/ollama').is_file():
            raise SetupError('An incomplete or unsafe Ollama.app already exists; it will not be replaced')
        print(f'Ollama already exists at {destination}; leaving it unchanged.', flush=True)
        return False
    item = artifact_record(root, macos)
    if not verify_only and not confirm(f"Install staged Ollama {item['version']} into {destination}? "
                                       'No downloads; existing SSD models are kept. [y/N] '):
        raise SetupError('Ollama installation declined. Browsing remains available; Chat needs the local app.')
    # A local temporary copy pins the bytes that were hashed, even if the SSD is removed.
    with tempfile.TemporaryDirectory(prefix='offline-kit-ollama-') as staging:
        staging = Path(staging)
        archive = staging / 'Ollama.zip'
        digest = hashlib.sha256()
        print('Verifying staged Ollama ZIP…', flush=True)
        with staged_file(root, item['path']) as (source, size):
            if size > MAX_ARCHIVE or size > shutil.disk_usage(staging).free:
                raise SetupError('Ollama archive exceeds limits or available local storage')
            with archive.open('xb') as output:
                copied = 0
                while chunk := source.read(1024 * 1024):
                    copied += len(chunk)
                    if copied > MAX_ARCHIVE:
                        raise SetupError('Ollama archive grew beyond the size limit')
                    digest.update(chunk)
                    output.write(chunk)
        if digest.hexdigest() != item['publisher_sha256']:
            raise SetupError('Staged Ollama ZIP does not match the recorded publisher SHA-256')
        current = root.stat()
        if (current.st_dev, current.st_ino) != (identity.st_dev, identity.st_ino):
            raise SetupError('SSD mount changed during verification')
        expanded = inspect_zip(archive)
        if expanded + 100_000_000 > shutil.disk_usage(staging).free:
            raise SetupError('Not enough local storage to extract Ollama')
        if verify_only:
            stage = staging / 'unpacked'
            stage.mkdir()
            extract(archive, stage)
            verify(stage / 'Ollama.app', item)
        else:
            applications.mkdir(mode=0o755, exist_ok=True)
            real_directory(applications)
            if applications.resolve() == root.resolve() or root.resolve() in applications.resolve().parents:
                raise SetupError('Install Ollama in the Mac user Applications folder, not inside the kit')
            if expanded + 100_000_000 > shutil.disk_usage(applications).free:
                raise SetupError('Not enough space in the Applications volume')
            # Stage on the destination filesystem; publish only the verified complete app.
            with tempfile.TemporaryDirectory(prefix='.offline-kit-ollama-', dir=applications) as stage_name:
                stage = Path(stage_name)
                print('Extracting and checking the signed Ollama app…', flush=True)
                extract(archive, stage)
                verify(stage / 'Ollama.app', item)
                if os.path.lexists(destination):
                    raise SetupError('Ollama.app appeared during setup; it was not replaced')
                # renamex_np(RENAME_EXCL) is an atomic, no-overwrite rename on macOS.
                publish_app(stage / 'Ollama.app', destination)
            print(f'Installed {destination}. Models remain on the SSD.', flush=True)
    if verify_only:
        print('Staged Ollama archive, identity and macOS signature assessment passed; nothing installed.', flush=True)
    return True


def publish_app(source, destination):
    import ctypes
    libc = ctypes.CDLL('/usr/lib/libSystem.B.dylib', use_errno=True)
    rename = libc.renamex_np
    rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(os.fsencode(source), os.fsencode(destination), 4):  # RENAME_EXCL
        raise OSError(ctypes.get_errno(), 'Could not install app without replacing an existing destination')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only', action='store_true', help='Validate the archive in temporary storage; do not install')
    args = parser.parse_args(argv)
    try:
        if platform.system() != 'Darwin' or platform.machine() != 'arm64':
            raise SetupError('Offline Ollama setup requires an Apple Silicon Mac')
        def confirm(prompt):
            if not sys.stdin.isatty():
                raise SetupError('Installing Ollama requires confirmation in Terminal; rerun the UI launcher there')
            return input(prompt).strip().lower() in ('y', 'yes')
        install(ROOT, Path.home().resolve() / 'Applications', confirm,
                macos=platform.mac_ver()[0], verify_only=args.verify_only)
        return 0
    except (SetupError, OSError, ValueError, KeyError, TypeError, EOFError,
            zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nOllama setup canceled. No existing app was replaced.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    raise SystemExit(main())

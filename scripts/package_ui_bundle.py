#!/usr/bin/env python3
"""Create a deterministic static UI archive with its shipped runtime licenses."""

import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'frontend/dist'
LOCK = ROOT / 'frontend/package-lock.json'
OUTPUT = ROOT / 'installers/staged/offline-kit-ui-0.1.0.tar.gz'
RUNTIME_PACKAGES = ('react', 'react-dom', 'scheduler')


def _notices():
    lock = json.loads(LOCK.read_text(encoding='utf-8'))
    lines = [
        'OFFLINE-KIT UI third-party notices',
        '',
        'The static bundle contains React and React DOM runtime code. Versions and licenses follow.',
    ]
    for name in RUNTIME_PACKAGES:
        metadata = lock['packages'][f'node_modules/{name}']
        package_dir = ROOT / 'frontend/node_modules' / name
        candidates = sorted(path for path in package_dir.iterdir()
                           if path.is_file() and
                           path.name.lower().startswith(('license', 'copying')))
        if not candidates:
            raise SystemExit(f'Missing license text for bundled dependency {name}')
        lines.extend(('', f"--- {name} {metadata['version']} ({metadata['license']}) ---",
                      candidates[0].read_text(encoding='utf-8', errors='replace').rstrip()))
    return ('\n'.join(lines) + '\n').encode()


def _add_bytes(archive, name, content):
    info = tarfile.TarInfo(name)
    info.size = len(content)
    info.mode = 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = ''
    info.mtime = 0
    archive.addfile(info, io.BytesIO(content))


def build_manual(directory):
    subprocess.run(['make', '-C', str(ROOT), 'manual', f'MANUAL_OUTPUT={directory}'], check=True)


def verify_archive(candidate):
    checker = Path(__file__).resolve().parents[1] / 'tests/ui/check_packaged_manual.py'
    with tempfile.TemporaryDirectory(dir=candidate.parent) as temp:
        with tarfile.open(candidate) as archive:
            archive.extractall(temp, filter='data')
        subprocess.run([sys.executable, '-E', str(checker), str(Path(temp) / 'manual')], check=True)


def main():
    if not DIST.is_dir() or DIST.is_symlink():
        raise SystemExit('Build frontend/dist before packaging the UI bundle')
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    source_files = sorted(path for path in DIST.rglob('*') if path.is_file())
    if not source_files or any(path.is_symlink() for path in DIST.rglob('*')):
        raise SystemExit('UI dist must contain regular files and no symlinks')
    notices = _notices()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=OUTPUT.parent, prefix=OUTPUT.name + '.', delete=False) as raw:
            temporary = Path(raw.name)
            with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0, compresslevel=9) as zipped:
                with tarfile.open(fileobj=zipped, mode='w') as archive:
                    for path in source_files:
                        name = (Path('ui') / path.relative_to(DIST)).as_posix()
                        info = tarfile.TarInfo(name)
                        info.size = path.stat().st_size
                        info.mode = 0o644
                        info.uid = info.gid = 0
                        info.uname = info.gname = ''
                        info.mtime = 0
                        with path.open('rb') as content:
                            archive.addfile(info, content)
                    with tempfile.TemporaryDirectory() as temp:
                        manual = Path(temp) / 'manual'
                        build_manual(manual)
                        for page in sorted(manual.rglob('*')):
                            if page.is_file():
                                _add_bytes(archive, 'manual/' + page.relative_to(manual).as_posix(),
                                           page.read_bytes())
                    _add_bytes(archive, 'THIRD_PARTY_NOTICES.txt', notices)
                    _add_bytes(archive, 'README.txt', (
                        'OFFLINE-KIT static UI bundle\n\n'
                        'Open manual/index.html directly to read the bundled offline guide.\n'
                        'Serve the contents of ui/ with a static HTTP server. No executable or server is included.\n'
                        'Build: npm_config_offline=true npm run build; python3 scripts/package_ui_bundle.py\n'
                        'The build uses frontend/package-lock.json; see THIRD_PARTY_NOTICES.txt for runtime licenses.\n'
                    ).encode())
            raw.flush()
            os.fsync(raw.fileno())
        verify_archive(temporary)
        os.replace(temporary, OUTPUT)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    digest = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    print(f'{OUTPUT.relative_to(ROOT)} {OUTPUT.stat().st_size} bytes SHA-256 {digest}')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Explicit MAP-01 provisioning; no browser-triggered downloads or package updates."""
import argparse
import hashlib
import io
import json
import stat
from pathlib import Path
import subprocess
import shutil
import tempfile
import urllib.request
import zipfile

CONFIG = Path(__file__).resolve().parents[1] / 'config/map-viewer.json'


def verify(folder, config):
    for name, expected in config['assets'].items():
        path = folder / name
        if any(parent.is_symlink() for parent in (path, *path.parents)) or not path.is_file() or path.stat().st_size != expected['bytes']:
            raise ValueError(f'Missing or incorrect asset: {name}')
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected['sha256']:
            raise ValueError(f'Checksum mismatch: {name}')


def prepare(root, tool, confirm=False):
    config = json.loads(CONFIG.read_text())
    if not confirm:
        print(json.dumps({'action': 'plan only', 'source': config['source_url'],
                          'installed_bytes': sum(x['bytes'] for x in config['assets'].values()),
                          'destination': str(root / 'maps/packages/global-overview')}, indent=2))
        return
    # Refuse symlinked directories, including pre-existing parent components.
    root = root.absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError('Choose an existing, non-symlink content root')
    for relative in ('maps', 'maps/staging', 'maps/packages'):
        path = root / relative
        if path.is_symlink():
            raise ValueError('Unsafe map directory')
        path.mkdir(exist_ok=True)
    identities = {path: (path.stat().st_dev, path.stat().st_ino)
                  for path in (root, root / 'maps', root / 'maps/staging', root / 'maps/packages')}
    def guard():
        for path, expected in identities.items():
            current = path.stat(follow_symlinks=False)
            if not stat.S_ISDIR(current.st_mode) or (current.st_dev, current.st_ino) != expected:
                raise ValueError('Content root or map directory changed; reconnect and restart')

    destination = root / 'maps/packages/global-overview'
    if destination.exists() or destination.is_symlink():
        if destination.is_symlink():
            raise ValueError('Unsafe installed package')
        verify(destination, config)
        print('Pinned overview already verified; nothing downloaded')
        return
    if shutil.disk_usage(root).free < 60_000_000:
        raise ValueError('At least 60 MB free space required for staging and assets')
    with tempfile.TemporaryDirectory(prefix='overview-', dir=root / 'maps/staging') as tmp:
        stage = Path(tmp)
        subprocess.run([str(tool), 'extract', config['source_url'], str(stage / 'world.pmtiles'), '--maxzoom=5'], check=True, timeout=180)
        guard()
        url = f"https://codeload.github.com/protomaps/basemaps-assets/zip/{config['asset_commit']}"
        with urllib.request.urlopen(url, timeout=30) as response:
            archive = response.read(20_000_001)
        if len(archive) > 20_000_000:
            raise ValueError('Asset archive exceeds budget')
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            prefix = z.namelist()[0].split('/')[0] + '/'
            for name, expected in config['assets'].items():
                guard()
                if name == 'world.pmtiles':
                    continue
                entry = z.getinfo(prefix + name)
                if entry.file_size > 2_000_000:
                    raise ValueError('Asset exceeds budget')
                data = z.read(entry)
                if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                    # Pinned font aliases are materialized as regular bytes.
                    import posixpath
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(name), data.decode()))
                    if not target.startswith('fonts/') or '..' in target.split('/'):
                        raise ValueError('Unsafe font alias')
                    if z.getinfo(prefix + target).file_size > 2_000_000:
                        raise ValueError('Font alias target exceeds budget')
                    data = z.read(prefix + target)
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        guard()
        verify(stage, config)
        guard()
        # No replacement/deletion of a previous version in MAP-01.
        if destination.exists() or destination.is_symlink():
            raise ValueError('Destination appeared during preparation')
        stage.rename(destination)
    print(f'Installed verified overview at {destination}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--pmtiles-tool', type=Path, default=Path('pmtiles'))
    parser.add_argument('--confirm', action='store_true')
    args = parser.parse_args()
    try:
        prepare(args.root, args.pmtiles_tool, args.confirm)
    except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        parser.exit(1, f'Map preparation failed: {exc}\n')

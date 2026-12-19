#!/usr/bin/env python3
"""Install pinned Intel macOS CI utilities into a private runner directory.

These tools are test dependencies, not kit payloads or licensing approval.
See media-tools.md beside this file for provenance and redistribution caveats.
"""
import gzip
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

BASE_URL = 'https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1'
# Exact publisher asset sizes and SHA-256 digests, compressed then decompressed.
TOOLS = {
    'ffmpeg': (25296431, '929b375c1182d956c51f7ac25e0b2b0411fb01f6f407aa15c9758efeb4242106',
               78862176, 'ebdddc936f61e14049a2d4b549a412b8a40deeff6540e58a9f2a2da9e6b18894'),
    'ffprobe': (25239438, 'd4da574d6e2e197bd259b47d69cf262df9e312af24ad960444f6d806d3d4c186',
                78780408, 'fa3add0ce901f7241abe0dfc0155d958fc834aca3f8ce61f87cc712ae669c1e0'),
}


def verify(path: Path, size: int, digest: str) -> None:
    if path.stat().st_size != size:
        raise ValueError(f'Unexpected size: {path.name}')
    with path.open('rb') as source:
        actual = hashlib.file_digest(source, 'sha256').hexdigest()
    if actual != digest:
        raise ValueError(f'Checksum mismatch: {path.name}')


def download(url: str, destination: Path, size: int, digest: str) -> None:
    # Own the retry budget: curl's --retry can honor unbounded Retry-After values.
    # Each attempt has both a transfer deadline and a process deadline.
    for attempt in range(3):
        destination.unlink(missing_ok=True)
        try:
            subprocess.run(
                ['curl', '--proto', '=https', '--proto-redir', '=https', '-fsSL',
                 '--retry', '0', '--connect-timeout', '10', '--max-time', '60',
                 '--max-filesize', str(size), url, '-o', str(destination)],
                check=True, timeout=65,
            )
            verify(destination, size, digest)
            return
        except (subprocess.SubprocessError, OSError, ValueError):
            destination.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def unpack(archive: Path, destination: Path, size: int, digest: str) -> None:
    # Read through gzip EOF to validate CRC, with a strict decompressed bound.
    created = False
    try:
        with destination.open('xb') as target:
            created = True
            with gzip.open(archive, 'rb') as source:
                total = 0
                while chunk := source.read(min(1024 * 1024, size - total + 1)):
                    total += len(chunk)
                    if total > size:
                        raise ValueError(f'Decompressed size exceeded: {archive.name}')
                    target.write(chunk)
        verify(destination, size, digest)
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise


def install(root: Path) -> Path:
    tools = Path(tempfile.mkdtemp(prefix='ci-media-tools-', dir=root))
    try:
        versions = []
        # Validate both files before executing either of them.
        for name, (compressed_size, compressed_hash, size, digest) in TOOLS.items():
            archive = tools / f'{name}.gz'
            binary = tools / name
            download(f'{BASE_URL}/{name}-darwin-x64.gz', archive,
                     compressed_size, compressed_hash)
            unpack(archive, binary, size, digest)
            archive.unlink()
            subprocess.run(['lipo', str(binary), '-verify_arch', 'x86_64'],
                           check=True, timeout=10)
        for name in TOOLS:
            binary = tools / name
            binary.chmod(0o755)
            output = subprocess.run([str(binary), '-version'], check=True,
                                    timeout=10, capture_output=True, text=True).stdout
            first_line = output.splitlines()[0] if output else ''
            print(first_line, flush=True)
            match = re.match(rf'{name} version (\S+)', first_line)
            if not match:
                raise ValueError(f'Unexpected version output: {name}')
            versions.append(match.group(1))
        if len(set(versions)) != 1:
            raise ValueError('FFmpeg and ffprobe versions differ')
        return tools
    except BaseException:
        shutil.rmtree(tools)
        raise


def main() -> None:
    tools = install(Path(os.environ['RUNNER_TEMP']))
    # Publish PATH only after the complete pair has passed all validations.
    with Path(os.environ['GITHUB_PATH']).open('a') as path_file:
        path_file.write(f'{tools}\n')


if __name__ == '__main__':
    main()

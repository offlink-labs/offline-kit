#!/usr/bin/env python3
"""Check PATH build tools against the reviewed frontend pins without installing."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(root):
    node = (root / 'frontend/.node-version').read_text().strip()
    manager = json.loads((root / 'frontend/package.json').read_text()).get('packageManager', '')
    if not re.fullmatch(r'\d+\.\d+\.\d+', node) or not re.fullmatch(r'npm@\d+\.\d+\.\d+', manager):
        raise ValueError('Frontend Node/npm pins are missing or invalid')
    for command, expected in [('node', f'v{node}'), ('npm', manager.removeprefix('npm@'))]:
        try:
            result = subprocess.run([command, '--version'], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError(f'Cannot read {command} version from PATH: {exc}') from exc
        actual = result.stdout.strip()
        if result.returncode or actual != expected:
            raise ValueError(f'PATH {command} must report {expected}; found {actual or "unavailable"}')
    return node, manager


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        node, manager = check(args.root)
    except (ValueError, OSError) as exc:
        print(f'Build toolchain check failed: {exc}.\n'
              'Select the reviewed staged tools on PATH using docs/OFFLINE_REBUILD.md; '
              'no installation was attempted.', file=sys.stderr)
        return 1
    print(f'Build toolchain ready: Node {node}, {manager}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

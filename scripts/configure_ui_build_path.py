#!/usr/bin/env python3
"""Add or refresh this checkout's guarded UI tool wrappers in ~/.zshrc."""
import argparse
import os
from pathlib import Path
import shlex
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
START = '# >>> OFFLINE-KIT reviewed UI build tools >>>'
END = '# <<< OFFLINE-KIT reviewed UI build tools <<<'
LEGACY = '''# Prefer OFFLINE-KIT reviewed UI build tools when the SSD is mounted.
if [[ -x /Volumes/OFFLINE-KIT/offline-kit/scripts/ui-build-tools/node && -x /Volumes/OFFLINE-KIT/offline-kit/scripts/ui-build-tools/npm ]]; then
  export PATH="/Volumes/OFFLINE-KIT/offline-kit/scripts/ui-build-tools:$PATH"
fi'''


def managed_block(root):
    directory = shlex.quote(str(root / 'scripts/ui-build-tools'))
    node = shlex.quote(str(root / 'scripts/ui-build-tools/node'))
    npm = shlex.quote(str(root / 'scripts/ui-build-tools/npm'))
    return '\n'.join((
        START,
        f'if [[ -x {node} && -x {npm} ]]; then',
        f'  export PATH={directory}:"$PATH"',
        'fi',
        END,
    ))


def update(path, root):
    if path.is_symlink():
        raise ValueError('Refusing to replace a symbolic-link ~/.zshrc')
    current = path.read_text() if path.exists() else ''
    block = managed_block(root)
    if START in current:
        before, rest = current.split(START, 1)
        if END not in rest:
            raise ValueError('Found an incomplete managed block in ~/.zshrc')
        _, after = rest.split(END, 1)
        updated = before.rstrip() + '\n\n' + block + after
    elif LEGACY in current:
        updated = current.replace(LEGACY, block, 1)
    else:
        updated = current.rstrip() + ('\n\n' if current.strip() else '') + block + '\n'
    if updated == current:
        return False
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent,
                                         prefix='.zshrc-offline-kit-', delete=False) as handle:
            temp_name = handle.name
            handle.write(updated)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_name, mode)
        os.replace(temp_name, path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zshrc', type=Path, default=Path.home() / '.zshrc')
    args = parser.parse_args()
    wrappers = ROOT / 'scripts/ui-build-tools'
    if not all((wrappers / name).is_file() and os.access(wrappers / name, os.X_OK)
               for name in ('node', 'npm')):
        print('Version-aware UI tool wrappers are missing or not executable.', file=sys.stderr)
        return 1
    try:
        changed = update(args.zshrc, ROOT)
    except (OSError, ValueError) as exc:
        print(f'Could not update {args.zshrc}: {exc}', file=sys.stderr)
        return 1
    print(('Updated ' if changed else 'Already configured: ') + str(args.zshrc))
    if changed:
        print('Run: source ~/.zshrc')
    return 0


if __name__ == '__main__':
    sys.exit(main())

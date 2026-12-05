#!/usr/bin/env python3
"""Compile and test shared UI semantics using the existing locked compiler."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--node', default='node')
    parser.add_argument('--tsc', type=Path, default=ROOT / 'frontend/node_modules/typescript/bin/tsc')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='offline-kit-ui-contracts-') as temporary:
        out = Path(temporary)
        (out / 'package.json').write_text('{"type":"module"}')
        subprocess.run([args.node, str(args.tsc), '--target', 'ES2022', '--module', 'ESNext',
                        '--moduleResolution', 'bundler', '--strict', '--skipLibCheck', '--rootDir', str(ROOT / 'packages'),
                        '--outDir', str(out), str(ROOT / 'packages/ui/src/preferences.ts'),
                        str(ROOT / 'packages/ui/src/presentation.ts')], check=True)
        subprocess.run([args.node, str(ROOT / 'tests/ui/check_foundations.mjs'), str(out)], check=True)

if __name__ == '__main__':
    main()

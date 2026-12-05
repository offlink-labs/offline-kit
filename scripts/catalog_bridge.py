#!/usr/bin/env python3
"""Preview an explicitly selected export; optionally persist only stable IDs."""
import argparse
import json
import sqlite3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from offline_kit.product.bridge import export_catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--content-root', required=True)
    parser.add_argument('--path', action='append', required=True, help='Explicit SSD-relative indexed file; repeat to select more')
    parser.add_argument('--write-identities', action='store_true', help='Persist IDs/checkpoint under metadata/product; never writes originals or catalog.json')
    args = parser.parse_args()
    try:
        result = export_catalog(args.root, args.content_root, args.path, write_identities=args.write_identities)
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
        print('Catalog bridge refused: ' + (getattr(exc, 'code', None) or type(exc).__name__), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

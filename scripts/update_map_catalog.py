"""Explicit, offline catalog import. Obtain the trusted hash separately from release notes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offline_kit.map_source_catalog import MAX_CATALOG_BYTES, load_catalog, validate_catalog


def apply_update(source, digest, root=ROOT):
    folder = root / 'config'
    target = folder / 'map-source-catalog.json'
    if folder.is_symlink() or not folder.is_dir() or not source.is_file() or source.is_symlink():
        raise ValueError('Unsafe catalog path')
    with source.open('rb') as stream:
        raw = stream.read(MAX_CATALOG_BYTES + 1)
    if len(raw) > MAX_CATALOG_BYTES or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Catalog does not match the trusted release digest')
    new = validate_catalog(json.loads(raw))
    for item in new['artifacts']:
        url = urlsplit(item['source_url'])
        if item['provider_id'] != 'bbbike' or url.netloc != 'data.bbbike.org':
            raise ValueError('Unapproved provider')
    import fcntl
    with (folder / '.map-update.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current = load_catalog(target)
        if (new['catalog_id'] != current['catalog_id']
                or int(new['catalog_revision']) <= int(current['catalog_revision'])):
            raise ValueError('Expected a newer revision of this catalog')
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
            path = Path(tmp.name)
            try:
                tmp.write(raw)
                tmp.flush()
                os.fsync(tmp.fileno())
                os.replace(path, target)
            finally:
                path.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    apply_update(args.source, args.sha256)
    print('Map catalog updated. Reopen Offline Kit.')

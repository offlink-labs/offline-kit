"""Request-local Library provenance. File names and readiness never imply ownership."""
from collections import defaultdict
import json
from pathlib import Path
import stat

from scripts.storage import PinnedDirectory, WorkspaceGuard
from .content_index import snapshot
from .content_install import HEX, InstallStore, MAX_STATE
from .sample_library import bundle_path, load_bundle

_INVALID = (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError, IndexError, OverflowError)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('Ambiguous installation metadata')
    return obj


class _EvidenceStore(InstallStore):
    """Reuse plan and receipt validation, bounding all metadata reads per request."""
    remaining = MAX_STATE
    reads = 0

    def read(self, relative, default=None):
        self.reads += 1
        if self.reads > 512:
            raise ValueError('Too many installation records')
        path = Path(relative)
        try:
            with PinnedDirectory(self.root, path.parent, expected_identity=self.expected_identity) as folder:
                with folder.open(path.name, 'rb') as stream:
                    raw = stream.read(self.remaining + 1)
                folder.check()
        except FileNotFoundError:
            return default
        self.remaining -= len(raw)
        if self.remaining < 0:
            raise ValueError('Installation metadata limit exceeded')
        value = json.loads(raw, object_pairs_hook=_unique)
        if not isinstance(value, dict):
            raise ValueError('Invalid installation metadata')
        return value


def _claims(root, identity, resource_root, personal):
    claims = defaultdict(set)
    # Enrollment is a trusted server input only. The current product has no
    # enrollment writer. Never treat an unmanaged local file as enrolled.
    for path, sha, size in personal:
        if not isinstance(sha, str) or not HEX.fullmatch(sha) or type(size) is not int or size < 0:
            raise ValueError('Invalid personal enrollment')
        claims[path].add((sha, size, 'personal'))

    bundle = (bundle_path(resource_root) if resource_root is not None else
              Path(__file__).resolve().parents[2] / 'resources/sample-library')
    try:
        manifest = load_bundle(bundle)
    except _INVALID:
        manifest = None
    if manifest:
        for item in manifest['documents']:
            claims[item['path']].add((item['sha256'], item['bytes'], 'bundled'))

    store = _EvidenceStore(root, WorkspaceGuard(root, require_mount=False), expected_identity=identity)
    state = snapshot(store)
    for rid, receipt in state['receipts'].items():
        for installed in receipt['assets'].values():
            entry, result = installed['entry'], installed['result']
            if not any(state['packs'].get(pack, {}).get('receipt_id') == rid for pack in entry['packs']):
                continue
            asset, path = entry['asset'], entry['destination']
            sha, size = result['sha256'], result['bytes']
            origin = 'downloaded'
            if asset['connector'] == 'bundled':
                # The sample installer also writes receipts. The shipped
                # manifest must independently corroborate bundled identity.
                origin = 'bundled' if (sha, size, 'bundled') in claims[path] else 'unknown'
            publisher = asset['publisher_checksum']
            if (asset['sha256'] not in (None, sha) or asset['bytes'] not in (None, size)
                    or size > asset['max_bytes'] or (publisher and publisher['sha256'] != sha)):
                origin = 'unknown'
            claims[path].add((sha, size, origin))
    store.check()
    return claims


def library_origins(root, identity, *, resource_root=None, personal=()):
    """Match active evidence to indexed bytes and current, pinned file metadata."""
    if identity is None:
        return lambda row: 'unknown'
    try:
        claims = _claims(root, identity, resource_root, personal)
    except _INVALID:
        # A corrupt registry can hide conflicting evidence.
        return lambda row: 'unknown'

    def classify(row):
        path = row.get('path')
        matches = claims.get(path) if isinstance(path, str) else None
        if not matches or len(matches) != 1:
            return 'unknown'
        sha, size, origin = next(iter(matches))
        if (origin == 'unknown' or row.get('sha256') != sha or type(row.get('size')) is not int
                or row['size'] != size or type(row.get('modified_ns')) is not int):
            return 'unknown'
        try:
            relative = Path(path)
            with PinnedDirectory(root, relative.parent, expected_identity=identity) as folder:
                info = folder.stat(relative.name)
                folder.check()
                if (stat.S_ISREG(info.st_mode) and info.st_dev == folder.device and info.st_nlink == 1
                        and info.st_size == size and info.st_mtime_ns == row['modified_ns']):
                    return origin
        except _INVALID:
            pass
        return 'unknown'

    return classify

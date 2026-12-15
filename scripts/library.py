#!/usr/bin/env python3
"""Offline library packs: safe downloads, verification, refresh, and status."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import stat
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest import load_manifest
from offline_kit.content_catalog import load_catalog
from offline_kit.content_plans import build_plan, legacy_view, validate_plan
from offline_kit.content_install import InstallStore, install_plan, recover_projection
from offline_kit.download_transport import open_https
from scripts.storage import StorageError, WorkspaceGuard, expected_mount, PinnedDirectory

ROOT = Path(__file__).resolve().parent.parent
try:
    MOUNT_ROOT = expected_mount(ROOT)
except StorageError:
    MOUNT_ROOT = Path('/Volumes/OFFLINE-KIT')
MANIFEST = ROOT / 'config/library-packs.json'
STATEFILE = ROOT / 'index/library-state.json'
STATE_SCHEMA_VERSION = 2
RETRYABLE_HTTP_CODES = {408, 429, 500, 502, 503, 504}


def managed_root():
    root, mount = ROOT.resolve(), MOUNT_ROOT.resolve()
    try:
        root.relative_to(mount)
    except ValueError:
        raise RuntimeError(f'Refusing content operation outside mounted SSD: {root}')
    return root


def path_of(asset):
    managed_root()
    rel = Path(asset['path'])
    staging = asset.get('_managed_staging') is True and re.fullmatch(r'runtime/content/staging/[0-9a-f]{64}/[0-9a-f]{64}/payload', str(rel))
    if rel.is_absolute() or '..' in rel.parts or not rel.parts or (not staging and rel.parts[0] not in ('knowledge', 'maps', 'datasets', 'installers')):
        raise ValueError('Unsafe destination: ' + str(rel))
    destination = ROOT / rel
    parent = destination
    while True:
        if parent.exists() and parent.is_symlink():
            raise ValueError('Refusing symlink: ' + str(parent))
        if parent == ROOT:
            break
        parent = parent.parent
    return destination


def _normalise_state(state):
    """Migrate legacy state in memory; writing remains atomic through save()."""
    assets = state.get('assets', {}) if isinstance(state, dict) else {}
    converted = {}
    for key, old in assets.items():
        old = old if isinstance(old, dict) else {}
        converted[key] = {
            'content_id': old.get('content_id', key),
            'source_id': old.get('source_id', old.get('pack_id')),
            'local_path': old.get('local_path', old.get('path')),
            'download_status': old.get('download_status', 'VERIFIED' if old.get('sha256') else 'PLANNED'),
            'bytes': old.get('bytes', 0),
            'local_sha256': old.get('local_sha256', old.get('sha256')),
            'publisher_sha256_verified': old.get('publisher_sha256_verified', old.get('upstream_verified', False)),
            'etag': old.get('etag'), 'last_modified': old.get('last_modified'),
            'retrieved_at': old.get('retrieved_at'), 'checked_at': old.get('checked_at'),
            'source_version': old.get('source_version'), 'license': old.get('license'),
            'error_text': old.get('error_text'), 'retry_count': old.get('retry_count', 0),
            'partial_etag': old.get('partial_etag'), 'partial_last_modified': old.get('partial_last_modified'),
        }
    return {'state_schema_version': STATE_SCHEMA_VERSION, 'assets': converted}


def _validate_state_path():
    if STATEFILE != ROOT / 'index/library-state.json':
        raise RuntimeError('Download state must be inside the workspace index directory')
    root = ROOT.lstat()
    if not stat.S_ISDIR(root.st_mode):
        raise RuntimeError('Workspace root is unsafe')
    for path in (STATEFILE.parent, STATEFILE, STATEFILE.with_suffix('.tmp')):
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        expected = stat.S_ISDIR if path == STATEFILE.parent else stat.S_ISREG
        if not expected(info.st_mode) or info.st_dev != root.st_dev:
            raise RuntimeError('Download state path is unsafe; symlinks and other filesystems are not allowed')


def load_state():
    _validate_state_path()
    if not STATEFILE.exists():
        return {'state_schema_version': STATE_SCHEMA_VERSION, 'assets': {}}
    try:
        return _normalise_state(json.loads(STATEFILE.read_text()))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f'Malformed download state: {exc.msg}') from exc


def _writer_directory(destination, guard):
    relative = destination.relative_to(ROOT)
    if hasattr(guard, 'pin_destination'):
        return guard.pin_destination(relative, root=ROOT)
    # Standalone downloader callers can supply a check-only cancellation guard.
    return PinnedDirectory(ROOT, relative.parent, create=True)


def save(state, guard=None):
    _validate_state_path()
    if guard:
        guard.check()
    with _writer_directory(STATEFILE, guard) as directory:
        temporary = STATEFILE.with_suffix('.tmp').name
        with directory.open(temporary, 'w') as handle:
            handle.write(json.dumps(_normalise_state(state), indent=2, sort_keys=True) + '\n')
        if guard:
            guard.check()
        directory.replace(temporary, STATEFILE.name)




def load():
    manifest = legacy_view(load_catalog(MANIFEST))
    sources_by_pack = {pack['id']: [] for pack in manifest['packs']}
    for source in manifest['sources']:
        asset = {
            'id': source['id'], 'pack_id': source['pack'], 'url': source['source_url'],
            'path': source['destination'], 'max_mb': source['max_bytes'] / 1_000_000,
            'refresh_days': source['refresh_days'], 'license': source['license'],
            'version': source.get('version'), 'connector': source['connector'],
            'edition': source.get('edition'), 'index_policy': source.get('index_policy'),
            'notice': source.get('notice'),
        }
        if 'publisher_sha256' in source:
            asset['sha256'] = source['publisher_sha256']
        if 'reviewed_sha256' in source:
            asset['expected_sha256'] = source['reviewed_sha256']
        sources_by_pack[source['pack']].append(asset)
    packs = []
    for source_pack in manifest['packs']:
        pack = dict(source_pack, files=sources_by_pack[source_pack['id']])
        for asset in pack['files']:
            path_of(asset)
            if urlparse(asset['url']).scheme != 'https':
                raise ValueError('Only HTTPS URLs supported')
            if not 0 < float(asset['max_mb']) <= 20000:
                raise ValueError('Invalid file size cap')
        packs.append(pack)
    return packs, load_state()


def _record(asset, state, **changes):
    old = state['assets'].get(asset['id'], {})
    item = {
        'content_id': asset['id'], 'source_id': asset.get('pack_id'), 'local_path': asset['path'],
        'download_status': 'PLANNED', 'bytes': 0, 'local_sha256': None,
        'publisher_sha256_verified': False, 'etag': None, 'last_modified': None,
        'retrieved_at': None, 'checked_at': None, 'source_version': asset.get('version'),
        'license': asset.get('license'), 'error_text': None, 'retry_count': 0,
        'partial_etag': None, 'partial_last_modified': None,
    }
    item.update(old)
    item.update(changes)
    state['assets'][asset['id']] = item
    return item


def _safe_error(error):
    text = str(error).replace('\n', ' ').replace('\r', ' ')
    text = re.sub(r'(https?://[^\s?]+)\?[^\s]+', r'\1?<redacted>', text)
    return text[:500]


def _validator_matches(record, headers):
    expected_etag, expected_modified = record.get('partial_etag'), record.get('partial_last_modified')
    if expected_etag:
        return headers.get('ETag') == expected_etag
    if expected_modified:
        return headers.get('Last-Modified') == expected_modified
    return False


def _content_range(value, start):
    if not isinstance(value, str) or not value.startswith('bytes '):
        return None
    try:
        range_value, total_value = value[6:].split('/', 1)
        beginning, ending = (int(part) for part in range_value.split('-', 1))
        total = int(total_value)
        return (ending, total) if beginning == start and start <= ending < total else None
    except (ValueError, TypeError):
        return None


def _request(asset, headers):
    # python.org macOS builds can lack the system trust-store bridge.  Prefer a
    # locally installed certifi bundle when available; this still performs full
    # certificate and hostname verification and never falls back to insecure TLS.
    context = None
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    mirror_urls = asset.get('mirror_urls', ()) if asset.get('expected_sha256') else ()
    url = asset['url']
    pinned = asset.get('expected_sha256') or asset.get('sha256')
    if pinned and re.fullmatch(r'https://github\.com/progit/progit2/releases/download/[0-9.]+/progit\.pdf', url):
        mirror_urls = (*mirror_urls, 'https://release-assets.githubusercontent.com/')
    response = open_https(Request(url, headers=headers), timeout=40, context=context,
                          mirror_urls=mirror_urls)
    # Standard Ebooks publishes a small thank-you page with a same-file refresh.
    # Only the publisher-issued token may vary; never follow a URL supplied by HTML.
    if (pinned and re.fullmatch(r'https://standardebooks\.org/ebooks/[a-z0-9-]+/[a-z0-9-]+/downloads/[a-z0-9_-]+\.epub', url)
            and response.headers.get('Content-Type', '').split(';')[0] in ('text/html', 'application/xhtml+xml')):
        with response:
            page = response.read(32769)
        target = re.escape(urlparse(url).path.encode())
        token = re.search(rb'content="0; url=' + target + rb'\?download-token=([0-9]+\.[a-f0-9]{64})"', page)
        if len(page) > 32768 or token is None:
            raise RuntimeError('Unrecognized Standard Ebooks download page')
        return open_https(Request(url + '?download-token=' + token[1].decode('ascii'), headers=headers),
                          timeout=40, context=context)
    return response


def _hash_file(directory, name):
    digest = hashlib.sha256()
    with directory.open(name, 'rb') as file:
        before = os.fstat(file.fileno())
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
        after = os.fstat(file.fileno())
    directory.check()
    signature = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    if signature(before) != signature(after) or signature(after) != signature(directory.stat(name)):
        raise RuntimeError('File changed during verification')
    return digest.hexdigest(), after.st_size


def _verify_cached(asset, state, directory, name):
    record = _record(asset, state)
    # Never carry forward publisher-authentication claims from old state.
    record['publisher_sha256_verified'] = False
    digest, size = _hash_file(directory, name)
    for expected in (asset.get('sha256'), asset.get('expected_sha256'), record.get('local_sha256')):
        if expected and digest.lower() != expected.lower():
            raise RuntimeError('Cached file SHA256 mismatch; existing file preserved')
    if asset.get('expected_bytes') is not None and size != asset['expected_bytes']:
        raise RuntimeError('Cached file does not match planned size')
    if size <= 0 or size > asset.get('max_bytes', int(asset['max_mb'] * 1_000_000)):
        raise RuntimeError('Cached file exceeds size policy')
    _record(asset, state, download_status='VERIFIED', bytes=size,
            local_sha256=digest, publisher_sha256_verified=bool(asset.get('sha256')),
            error_text=None)


def _download_once(asset, state, refresh, budget, guard=None, persist=None):
    if guard:
        guard.check()
    key, destination = asset['id'], path_of(asset)
    with _writer_directory(destination, guard) as directory:
        record = _record(asset, state)
        recovery_part = destination.name + '.part'
        if persist and record.get('download_status') == 'VERIFYING' and directory.exists(recovery_part):
            _verify_cached(asset, state, directory, recovery_part)
            if guard: guard.check()
            directory.replace(recovery_part, destination.name)
            os.fsync(directory.fds[-1])
            (persist or save)(state, guard)
            return 0
        stale = (time.time() - (record.get('checked_at') or 0)) / 86400 >= asset.get('refresh_days', 90)
        if directory.exists(destination.name) and not (refresh and stale):
            _verify_cached(asset, state, directory, destination.name)
            (persist or save)(state, guard)
            print('KEEP:', key)
            return 0
        limit = asset.get('max_bytes', int(asset['max_mb'] * 1_000_000))
        if shutil.disk_usage(ROOT).free < limit + 100_000_000:
            raise RuntimeError('Not enough free space for safe download')
        if guard:
            guard.check()
        temporary = destination.with_name(destination.name + '.part')
        if directory.exists(temporary.name) and stat.S_ISLNK(directory.stat(temporary.name).st_mode):
            raise RuntimeError('Refusing symlinked download staging file')
        start = directory.stat(temporary.name).st_size if directory.exists(temporary.name) and not directory.exists(destination.name) else 0
        headers = {'User-Agent': 'OfflineKit/1.2'}
        if start:
            headers['Range'] = f'bytes={start}-'
            validator = record.get('partial_etag') or record.get('partial_last_modified')
            if validator:
                headers['If-Range'] = validator
        if refresh and directory.exists(destination.name):
            if record.get('etag'):
                headers['If-None-Match'] = record['etag']
            elif record.get('last_modified'):
                headers['If-Modified-Since'] = record['last_modified']
        _record(asset, state, download_status='DOWNLOADING', bytes=start, error_text=None)
        (persist or save)(state, guard)
        try:
            response = _request(asset, headers)
        except HTTPError as error:
            if error.code == 304:
                _verify_cached(asset, state, directory, destination.name)
                _record(asset, state, checked_at=time.time())
                (persist or save)(state, guard)
                print('UP TO DATE:', key)
                return 0
            raise
        with response:
            if urlparse(response.geturl()).scheme != 'https':
                raise RuntimeError('Unsafe redirect from HTTPS')
            status, response_headers = getattr(response, 'status', 200), response.headers
            byte_range = _content_range(response_headers.get('Content-Range'), start) if status == 206 else None
            if start and status == 206 and (not byte_range or not _validator_matches(record, response_headers)):
                # Never append an unidentifiable partial. Re-request from byte zero.
                if guard:
                    guard.check()
                directory.unlink(temporary.name)
                return _download_once(asset, state, refresh, budget, guard, persist)
            if start and status == 206:
                mode, total = 'ab', start
            else:
                mode, total, start = 'wb', 0, 0
            if status == 206 and not byte_range:
                raise RuntimeError('Invalid Content-Range')
            announced = response_headers.get('Content-Length')
            if announced:
                try:
                    announced_bytes = int(announced)
                except ValueError as exc:
                    raise RuntimeError('Invalid Content-Length') from exc
                if announced_bytes < 0 or total + announced_bytes > limit or announced_bytes > budget['remaining']:
                    raise RuntimeError('Download exceeds file or job transfer budget')
            response_etag, response_modified = response_headers.get('ETag'), response_headers.get('Last-Modified')
            _record(asset, state, bytes=total, partial_etag=response_etag, partial_last_modified=response_modified)
            (persist or save)(state, guard)
            new_bytes = 0
            expected_response_bytes = int(announced) if announced else None
            if expected_response_bytes is None and byte_range:
                expected_response_bytes = byte_range[0] - start + 1
            # With no length header, an exact pinned size bounds the read.
            # The size and SHA-256 checks below still gate publication.
            if (expected_response_bytes is None and asset.get('expected_sha256')
                    and asset.get('expected_bytes') == limit):
                expected_response_bytes = limit - total
            if guard:
                guard.check()
            with directory.open(temporary.name, mode) as file:
                while True:
                    # Never probe beyond the remaining transfer budget.
                    if expected_response_bytes is not None and new_bytes >= expected_response_bytes:
                        break
                    remaining = min(budget['remaining'], limit - total)
                    if remaining <= 0:
                        raise RuntimeError('Download exceeds file or job transfer budget')
                    chunk = response.read(min(1024 * 1024, remaining))
                    if guard:
                        guard.check()
                    if not chunk:
                        break
                    if total + len(chunk) > limit or len(chunk) > budget['remaining']:
                        raise RuntimeError('Download exceeds file or job transfer budget')
                    file.write(chunk)
                    total += len(chunk)
                    new_bytes += len(chunk)
                    budget['remaining'] -= len(chunk)
                    _record(asset, state, bytes=total)
                file.flush(); os.fsync(file.fileno())
            if announced and new_bytes != announced_bytes:
                raise RuntimeError('Incomplete download: Content-Length does not match received bytes')
            if byte_range and (new_bytes != byte_range[0] - start + 1 or total != byte_range[1]):
                raise RuntimeError('Incomplete download: Content-Range does not cover the complete file')
            if total == 0:
                raise RuntimeError('Empty download')
            digest, _ = _hash_file(directory, temporary.name)
            expected = asset.get('expected_sha256') or asset.get('sha256')
            if expected and expected.lower() != digest.lower():
                # A complete payload with the wrong digest cannot be resumed.
                # Discard only our staging file, preserving the installed copy.
                directory.unlink(temporary.name)
                _record(asset, state, bytes=0, partial_etag=None, partial_last_modified=None)
                raise RuntimeError('Expected SHA256 mismatch')
            if asset.get('expected_bytes') is not None and total != asset['expected_bytes']:
                directory.unlink(temporary.name)
                _record(asset, state, bytes=0, partial_etag=None, partial_last_modified=None)
                raise RuntimeError('Downloaded file does not match planned size')
            # Persist the hash before publication so a crash cannot lose the
            # integrity baseline for an unpinned legacy download.
            if persist:
                _record(asset, state, download_status='VERIFYING', local_sha256=digest, bytes=total)
                persist(state, guard)
            if guard:
                guard.check()
            directory.replace(temporary.name, destination.name)
            os.fsync(directory.fds[-1])
            _record(asset, state, download_status='VERIFIED', bytes=total, local_sha256=digest,
                    publisher_sha256_verified=bool(asset.get('sha256')), etag=response_etag, last_modified=response_modified,
                    retrieved_at=time.time(), checked_at=time.time(), error_text=None,
                    partial_etag=None, partial_last_modified=None)
            (persist or save)(state, guard)
            print('DOWNLOADED:', key, f'{total / 1e6:.1f} MB', 'SHA256:', digest[:12])
            return new_bytes


def download(asset, state, refresh=False, budget=None, retries=2, guard=None, persist=None):
    """Download one asset with bounded retries; preserve an existing good file."""
    budget = budget if budget is not None else {'remaining': int(asset['max_mb'] * 1_000_000)}
    for attempt in range(retries + 1):
        try:
            return _download_once(asset, state, refresh, budget, guard, persist)
        except KeyboardInterrupt:
            _record(asset, state, download_status='ERROR', error_text='Cancelled', retry_count=attempt)
            (persist or save)(state, guard)
            raise
        except HTTPError as error:
            retryable = error.code in RETRYABLE_HTTP_CODES
            failure = error
        except (URLError, TimeoutError, OSError, RuntimeError) as error:
            retryable = not isinstance(error, RuntimeError)
            failure = error
        _record(asset, state, download_status='ERROR', error_text=_safe_error(failure), retry_count=attempt + 1)
        (persist or save)(state, guard)
        if not retryable or attempt == retries:
            raise failure
    raise AssertionError('unreachable')


def status(asset, state):
    destination = path_of(asset)
    record = state['assets'].get(asset['id'])
    if not record:
        print(f'PLANNED: {asset["id"]} (missing)')
        return
    label = record.get('download_status', 'PLANNED')
    if label == 'VERIFIED' and destination.exists() and (time.time() - (record.get('checked_at') or 0)) / 86400 >= asset.get('refresh_days', 90):
        label = 'STALE'
    location = 'present' if destination.is_file() else 'missing'
    verification = 'publisher hash' if record.get('publisher_sha256_verified') else 'local hash'
    print(f'{label}: {asset["id"]} ({location}, {record.get("bytes", 0)} bytes, {verification})')
    if record.get('error_text'):
        print('  error:', record['error_text'])


def load_from_catalog(path, selections=None):
    registry = legacy_view(load_catalog(path), selections)
    packs = []
    for pack in registry['packs']:
        files = []
        for source in registry['sources']:
            if source['pack'] == pack['id']:
                files.append({'id':source['id'], 'path':source['destination'],
                    'max_mb':source['max_bytes']/1_000_000, 'edition':source.get('edition'),
                    'connector':source['connector'], 'index_policy':source.get('index_policy'),
                    'sha256':source.get('publisher_sha256'), 'expected_sha256':source.get('reviewed_sha256'),
                    'notice':source.get('notice'), 'refresh_days':source['refresh_days']})
        packs.append(dict(pack, files=files))
    return packs, load_state()


def require_current_legacy_pins(plan, catalog_path):
    try:
        current = load_catalog(catalog_path)
    except FileNotFoundError:
        # Standalone saved plans still work when their source registry is absent.
        return
    pins = {(asset['id'], asset['download_url']): asset['sha256'] for asset in current['assets']
            if 'legacy' in asset and asset['sha256']}
    for entry in plan['assets']:
        asset = entry['asset']
        if 'legacy' not in asset:
            continue
        expected = pins.get((asset['id'], asset['download_url']))
        if expected and (asset['sha256'] or (asset['publisher_checksum'] or {}).get('sha256')) != expected:
            raise RuntimeError(f"Reviewed SHA-256 changed for {asset['id']}; create a new download plan")


def planned_command(args, catalog_path):
    if args.plan_id and args.plan_stdin:
        raise ValueError('Choose one saved plan input')
    store = None
    if args.plan_id or args.expected_workspace_identity is not None:
        store = InstallStore(ROOT, WorkspaceGuard(ROOT))
        if args.expected_workspace_identity is not None:
            store.paths.verify_handoff(args.expected_layout_version, args.expected_workspace_identity)
    if args.plan_id:
        plan = store.plan(args.plan_id)
    elif args.plan_stdin:
        raw = sys.stdin.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024: raise ValueError('Plan exceeds size limit')
        plan = validate_plan(json.loads(raw))
    else:
        import secrets
        selections = [{'id':p, **({'edition':args.edition} if args.edition else {})}
                      for p in (args.pack or ['programming'])]
        if args.edition and len(selections) != 1: raise ValueError('--edition selects a single pack')
        plan = build_plan(load_catalog(catalog_path), selections,
                          mode='update' if args.cmd=='update' else 'download',
                          cycle=secrets.token_hex(16) if args.cmd=='update' else '',
                          include_optional=not args.skip_optional)
    if args.plan_id or args.plan_stdin:
        require_current_legacy_pins(plan, catalog_path)
    if args.cmd in ('download','update') and any(e['asset']['connector']=='kiwix_zim' for e in plan['assets']) and not args.enable_kiwix_download:
        raise RuntimeError('Kiwix downloads require --enable-kiwix-download after reviewing the edition and storage budget')
    if args.cmd in ('download', 'update') or args.save_plan:
        store = store or InstallStore(ROOT, WorkspaceGuard(ROOT))
    if args.cmd not in ('download','update'):
        if args.save_plan:
            with store.locked(): store.save_plan(plan)
        print(json.dumps(plan, indent=2) if args.json else 'Plan: ' + plan['id'])
        return 0
    # Resolve this module object even when loaded under a fixture module name.
    from types import SimpleNamespace
    adapter = SimpleNamespace(download=download, load_state=load_state, save=save,
                              _normalise_state=_normalise_state, _safe_error=_safe_error)
    with store.locked():
        recovered = recover_projection(store, plan['id'], adapter)
        result = recovered or install_plan(store, plan, adapter, max_bytes=args.max_bytes,
                                          enable_kiwix=args.enable_kiwix_download)
    print('Plan:',plan['id'], 'State:',result['state'])
    if result.get('receipt_id'): print('Receipt:',result['receipt_id'])
    for error in result.get('errors',{}).values(): print('ERROR:',error, file=sys.stderr)
    return 0 if result['state']=='completed' else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('cmd', choices=['list', 'plan', 'download', 'update', 'verify', 'status'])
    parser.add_argument('--pack', action='append', default=[])
    parser.add_argument('--max-bytes', type=int, default=None, help='shared streaming transfer budget')
    parser.add_argument('--enable-kiwix-download', action='store_true')
    parser.add_argument('--catalog', type=Path, default=None)
    parser.add_argument('--edition', default=None)
    parser.add_argument('--skip-optional', action='store_true')
    parser.add_argument('--plan-id', default=None)
    parser.add_argument('--plan-stdin', action='store_true')
    parser.add_argument('--expected-layout-version', type=int, help=argparse.SUPPRESS)
    parser.add_argument('--expected-workspace-identity', help=argparse.SUPPRESS)
    parser.add_argument('--save-plan', action='store_true')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    if (args.expected_layout_version is None) != (args.expected_workspace_identity is None):
        parser.error('Worker identity and layout version must be provided together')
    if args.expected_workspace_identity is not None and args.cmd not in ('download', 'update'):
        parser.error('Worker identity requires download or update')
    if (args.json or args.save_plan) and args.cmd != 'plan':
        parser.error('--json and --save-plan require plan')
    if args.plan_stdin and args.cmd not in ('download', 'update'):
        parser.error('--plan-stdin requires download or update')
    try:
        guard = None
        catalog_path = args.catalog or MANIFEST
        if args.cmd in ('download', 'update') or args.save_plan or args.json or args.plan_id:
            return planned_command(args, catalog_path)
        if args.catalog or args.edition:
            # Explicit v3 catalogs use the shared compatibility projection for
            # offline list/status/verify without altering the live registry.
            selection = [{'id':p, **({'edition':args.edition} if args.edition else {})} for p in args.pack] or None
            packs, state = load_from_catalog(catalog_path, selection)
        else:
            packs, state = load()
        if args.cmd == 'list':
            for pack in packs:
                print(f'{pack["id"]:16} {len(pack["files"])} automated download(s): {pack["description"]}')
                if pack.get('manual_url'): print('    select manually:', pack['manual_url'])
            return 0
        selected_ids = args.pack or ['programming']
        selected = [pack for pack in packs if pack['id'] in selected_ids]
        if len(selected) != len(set(selected_ids)):
            raise ValueError('Unknown pack: ' + ', '.join(sorted(set(selected_ids) - {pack['id'] for pack in selected})))
        budget = {'remaining': args.max_bytes if args.max_bytes is not None else sum(int(a['max_mb'] * 1_000_000) for p in selected for a in p['files'])}
        if budget['remaining'] <= 0: raise ValueError('--max-bytes must be positive')
        for pack in selected:
            if pack.get('manual_url'): print('MANUAL SELECTION:', pack['manual_url'])
            for asset in pack['files']:
                destination = path_of(asset)
                if args.cmd == 'plan':
                    extra = f" edition {asset['edition']} ({asset['index_policy']})" if asset.get('connector') == 'kiwix_zim' else ''
                    print('EXISTS' if destination.exists() else 'MISSING', asset['id'], 'limit', asset['max_mb'], 'MB ->', asset['path'] + extra)
                    if asset.get('notice'):
                        print('  WARNING:', asset['notice'])
                elif args.cmd == 'status': status(asset, state)
                elif args.cmd == 'verify':
                    record = state['assets'].get(asset['id'], {})
                    if not (asset.get('sha256') or asset.get('expected_sha256') or record.get('local_sha256')):
                        raise RuntimeError('No SHA-256 recorded for: ' + asset['id'])
                    with PinnedDirectory(ROOT, destination.parent.relative_to(ROOT)) as directory:
                        _verify_cached(asset, state, directory, destination.name)
                    verification = ('publisher or reviewed SHA-256' if asset.get('sha256') or asset.get('expected_sha256')
                                    else 'local recorded SHA-256')
                    print('OK:', asset['id'], f'({verification})')
                else:
                    if asset.get('connector') == 'kiwix_zim' and not args.enable_kiwix_download:
                        raise RuntimeError('Kiwix downloads require --enable-kiwix-download after reviewing the edition and storage budget')
                    if guard is None:
                        guard = WorkspaceGuard(ROOT)
                    download(asset, state, refresh=args.cmd == 'update', budget=budget, guard=guard)
            if not pack['files']:
                print('No automatic assets in this pack yet; add a licensed direct HTTPS source to the manifest.')
    except Exception as error:
        print('ERROR:', error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

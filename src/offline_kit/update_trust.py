"""Offline TUF verification for caller-enrolled roots; no network or installation.

Trust enrollment and monotonic clock/release state belong to the update engine.
Direct filesystem writes are disposable ngclient cache/target files. Optional
callbacks let the caller retain authenticated trust progress on later failure.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from urllib.parse import unquote, urlsplit

from scripts import package_inventory
from tuf.api.metadata import Metadata
from tuf.ngclient import Updater
from tuf.ngclient.fetcher import FetcherInterface
from tuf.api import exceptions

METADATA_LIMIT = 16 * 1024**2
ARCHIVE_LIMIT = 512 * 1024**2
INVENTORY_LIMIT = 16 * 1024**2
DESCRIPTOR_LIMIT = 64 * 1024
LIFETIMES = {'root':365, 'targets':90, 'snapshot':30, 'timestamp':7}
ROLE_COUNTS = {'root':(3,2), 'targets':(3,2), 'snapshot':(1,1), 'timestamp':(1,1)}
SHA = re.compile(r'[0-9a-f]{64}')
VERSION = re.compile(r'v[0-9][A-Za-z0-9.+-]{0,126}')
DESCRIPTOR_FIELDS = {'schema_version','package_id','channel','version','source_commit','sequence',
    'platform','min_updater_version','from_versions','from_inventory_sha256','app_layout','data_schema',
    'ui_schema','acceptance_review_id','archive','inventory'}


class TrustError(ValueError):
    """The offline bundle is not authorized by the supplied trust state."""


@dataclass(frozen=True)
class VerifiedRelease:
    _descriptor_bytes: bytes
    archive: bytes
    _inventory_bytes: bytes
    _metadata: tuple[tuple[str, bytes], ...]

    @property
    def descriptor(self):
        return json.loads(self._descriptor_bytes)

    @property
    def inventory(self):
        return json.loads(self._inventory_bytes)

    @property
    def newmetadata(self):
        return dict(self._metadata)


def _json(raw):
    def pairs(entries):
        result = {}
        for key, value in entries:
            if key in result:
                raise TrustError('Duplicate signed JSON field')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def _date(value):
    if not isinstance(value, str) or not value.endswith('Z'):
        raise TrustError('Signed metadata needs a UTC issued_at value')
    try:
        parsed = datetime.fromisoformat(value[:-1] + '+00:00')
    except ValueError:
        raise TrustError('Invalid signed metadata time') from None
    return parsed


def _metadata_policy(raw, role, now):
    if not isinstance(raw, bytes) or len(raw) > METADATA_LIMIT:
        raise TrustError('Metadata exceeds the supported size')
    value = _json(raw)
    metadata = Metadata.from_bytes(raw)
    if type(metadata.signed.version) is not int or metadata.signed.version < 1:
        raise TrustError('Metadata needs a positive integer version')
    if metadata.signed.type != role:
        raise TrustError('Unexpected metadata role')
    issued = _date(value['signed'].get('issued_at'))
    expires = metadata.signed.expires
    if issued > now or not timedelta(0) < expires - issued <= timedelta(days=LIFETIMES[role]):
        raise TrustError('Metadata issuance or lifetime violates policy')
    if role == 'targets' and metadata.signed.delegations is not None:
        raise TrustError('Target delegations are not enabled')
    if role in ('snapshot', 'timestamp'):
        if role == 'snapshot':
            if set(metadata.signed.meta) != {'targets.json'}:
                raise TrustError('Snapshot must bind only the top-level targets role')
            member = metadata.signed.meta['targets.json']
        else:
            member = metadata.signed.snapshot_meta
        if member.length is None or member.length > METADATA_LIMIT or not member.hashes or 'sha256' not in member.hashes:
            raise TrustError('Metadata references need bounded SHA-256 bindings')
    if role == 'root':
        root = metadata.signed
        if set(root.roles) != set(ROLE_COUNTS):
            raise TrustError('Unsupported root role set')
        identifiers, public_keys = set(), set()
        for name, (count, threshold) in ROLE_COUNTS.items():
            entry = root.roles[name]
            if (len(entry.keyids) != count or type(entry.threshold) is not int
                    or entry.threshold != threshold or len(set(entry.keyids)) != count):
                raise TrustError('Root role threshold violates policy')
            for identifier in entry.keyids:
                if identifier in identifiers:
                    raise TrustError('Signing roles must use separate keys')
                identifiers.add(identifier)
                key = root.keys[identifier]
                public = key.keyval.get('public')
                if (key.keytype != 'ed25519' or key.scheme != 'ed25519'
                        or not isinstance(public, str) or not re.fullmatch('[0-9a-fA-F]{64}', public)):
                    raise TrustError('Only Ed25519 role keys are supported')
                # Aliased IDs must not turn one signing key into a quorum.
                normalized = public.lower()
                if normalized in public_keys:
                    raise TrustError('Role public keys must be distinct')
                public_keys.add(normalized)
        if set(root.keys) != identifiers:
            raise TrustError('Unassigned root keys are not supported')
        metadata.verify_delegate('root', metadata)
    return metadata


def _descriptor(raw, expected_platform):
    if len(raw) > DESCRIPTOR_LIMIT:
        raise TrustError('Release descriptor exceeds the supported size')
    value = _json(raw)
    if not isinstance(value, dict) or set(value) != DESCRIPTOR_FIELDS:
        raise TrustError('Unsupported release descriptor fields')
    for field in ('schema_version','min_updater_version','app_layout','data_schema','ui_schema'):
        if type(value[field]) is not int or value[field] != 1:
            raise TrustError('Unsupported release compatibility version')
    if (value['package_id'] != 'offline-kit' or value['channel'] != 'beta'
            or expected_platform != 'macos-arm64' or value['platform'] != expected_platform):
        raise TrustError('Release channel or platform does not match')
    if not isinstance(value['version'], str) or not VERSION.fullmatch(value['version']):
        raise TrustError('Invalid release version')
    if not isinstance(value['source_commit'], str) or not re.fullmatch('[0-9a-f]{40}', value['source_commit']):
        raise TrustError('Invalid release source revision')
    if type(value['sequence']) is not int or value['sequence'] <= 0:
        raise TrustError('Invalid release sequence')
    for field in ('from_inventory_sha256','acceptance_review_id'):
        if not isinstance(value[field], str) or not SHA.fullmatch(value[field]):
            raise TrustError('Invalid release evidence digest')
    sources = value['from_versions']
    if (not isinstance(sources, list) or not sources or len(sources) > 16
            or any(not isinstance(item, str) or not VERSION.fullmatch(item) for item in sources)
            or len(set(sources)) != len(sources)):
        raise TrustError('Invalid supported source versions')
    for field in ('archive', 'inventory'):
        package_inventory.canonical_path(value[field])
    if len({value['archive'],value['inventory'],'release.json'}) != 3:
        raise TrustError('Release targets must have distinct paths')
    return value


class _OfflineFetcher(FetcherInterface):
    def __init__(self, directory_fd, now):
        self.directory_fd = directory_fd
        self.now = now

    def _fetch(self, url):
        parsed = urlsplit(url)
        if parsed.scheme != 'https' or parsed.netloc != 'offline.invalid' or parsed.query or parsed.fragment:
            raise TrustError('Only the offline bundle source is allowed')
        relative = unquote(parsed.path.removeprefix('/'))
        package_inventory.canonical_path(relative)
        parts = relative.split('/')
        if parts[0] not in ('metadata','targets'):
            raise TrustError('Unexpected offline bundle namespace')
        parent = os.dup(self.directory_fd)
        fd = None
        try:
            for part in parts[:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                os.close(parent)
                parent = child
            fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            info = os.fstat(fd)
            limit = METADATA_LIMIT if parts[0] == 'metadata' else ARCHIVE_LIMIT
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
                raise TrustError('Offline bundle file is unsafe or exceeds its size limit')
            if parts[0] == 'metadata':
                match = re.fullmatch(r'(?:[1-9][0-9]*\.)?(root|targets|snapshot|timestamp)\.json', parts[-1])
                if len(parts) != 2 or not match:
                    raise TrustError('Unsupported metadata path')
                raw = bytearray()
                while chunk := os.read(fd, min(65536, limit + 1 - len(raw))):
                    raw.extend(chunk)
                    if len(raw) > limit:
                        raise TrustError('Metadata exceeds its size limit')
                _metadata_policy(bytes(raw), match[1], self.now)
                yield bytes(raw)
            else:
                count = 0
                while chunk := os.read(fd, 65536):
                    count += len(chunk)
                    if count > limit:
                        raise TrustError('Target exceeds its size limit')
                    yield chunk
            current = os.fstat(fd)
            if (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns) != (
                    current.st_dev,current.st_ino,current.st_size,current.st_mtime_ns,current.st_ctime_ns):
                raise TrustError('Offline bundle changed during verification')
        except FileNotFoundError:
            raise exceptions.DownloadHTTPError('Offline bundle file is absent', 404) from None
        finally:
            if fd is not None:
                os.close(fd)
            os.close(parent)


class _CallbackFailure(Exception):
    def __init__(self, error):
        self.error = error


def _notify(callback, value):
    if callback is not None:
        try:
            callback(value)
        except Exception as error:
            raise _CallbackFailure(error) from error


def verify_bundle(bundle_dir, *, trusted_root, trusted_metadata, now, expected_platform,
                  on_trusted_root=None, on_trusted_metadata=None):
    """Verify a release; optional callbacks retain authenticated trust progress.

    Authenticated metadata progress survives later refresh failures and is
    reported before target interpretation/download. Without callbacks verification is pure.
    """
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise TrustError('Verification needs an aware trusted time')
    now = now.astimezone(timezone.utc)
    try:
        _metadata_policy(trusted_root, 'root', now)
        if not isinstance(trusted_metadata, dict) or not set(trusted_metadata) <= {
                'root.json','timestamp.json','snapshot.json','targets.json'}:
            raise TrustError('Unexpected cached trust metadata')
        if 'root.json' in trusted_metadata and trusted_metadata['root.json'] != trusted_root:
            raise TrustError('Cached root differs from the enrolled root')
        for name, raw in trusted_metadata.items():
            _metadata_policy(raw, name.removesuffix('.json'), now)
        directory = Path(bundle_dir)
        if directory.is_symlink():
            raise TrustError('Offline bundle directory must not be linked')
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            with tempfile.TemporaryDirectory(prefix='offline-update-verifier-') as temporary:
                cache = Path(temporary) / 'metadata'
                targets = Path(temporary) / 'targets'
                cache.mkdir()
                targets.mkdir()
                for name, raw in trusted_metadata.items():
                    if name != 'root.json':
                        (cache / name).write_bytes(raw)
                from tuf.ngclient.config import UpdaterConfig
                config = UpdaterConfig(max_root_rotations=32, max_delegations=1,
                    root_max_length=METADATA_LIMIT, timestamp_max_length=METADATA_LIMIT,
                    snapshot_max_length=METADATA_LIMIT, targets_max_length=METADATA_LIMIT)
                updater = Updater(str(cache), 'https://offline.invalid/metadata/', str(targets),
                    'https://offline.invalid/targets/', _OfflineFetcher(fd, now), config,
                    bootstrap=trusted_root)
                # python-tuf 7.0.1 has no public injected-clock parameter. Keep this
                # pinned adapter local; never patch process-global datetime behavior.
                updater._trusted_set.reference_time = now
                progress_notified = False
                try:
                    updater.refresh()
                finally:
                    # ngclient publishes root.json only after old/new signatures
                    # authorize the rotation. Retain it even if later roles fail.
                    root_raw = (cache / 'root.json').read_bytes()
                    current_root = _metadata_policy(root_raw, 'root', now)
                    previous_root = Metadata.from_bytes(trusted_root)
                    if (current_root.signed.version < previous_root.signed.version or
                            (current_root.signed.version == previous_root.signed.version and
                             current_root.signed.to_dict() != previous_root.signed.to_dict())):
                        raise TrustError('Trusted root must not roll back or change without a version increase')
                    if current_root.signed.version > previous_root.signed.version:
                        _notify(on_trusted_root, root_raw)
                    progress = {'root.json': root_raw}
                    for name in ('timestamp.json', 'snapshot.json', 'targets.json'):
                        path = cache / name
                        if not path.exists():
                            continue
                        raw = path.read_bytes()
                        try:
                            current = _metadata_policy(raw, name.removesuffix('.json'), now)
                            if name in trusted_metadata:
                                previous = Metadata.from_bytes(trusted_metadata[name])
                                if (current.signed.version < previous.signed.version or
                                        (current.signed.version == previous.signed.version and
                                         current.signed.to_dict() != previous.signed.to_dict())):
                                    continue
                        except (TrustError, ValueError, KeyError, TypeError, exceptions.RepositoryError):
                            # Preserve prior floors if a cached candidate violates
                            # product policy, including after role key rotation.
                            continue
                        # ngclient writes each role only after authentication;
                        # a later missing role must not discard this progress.
                        progress[name] = raw
                    if any(trusted_metadata.get(name) != raw for name, raw in progress.items()):
                        _notify(on_trusted_metadata, progress)
                        progress_notified = True
                updated = {name:(cache / name).read_bytes() for name in
                           ('root.json','timestamp.json','snapshot.json','targets.json')}
                for name, raw in updated.items():
                    current = _metadata_policy(raw, name.removesuffix('.json'), now)
                    if name in trusted_metadata:
                        previous = Metadata.from_bytes(trusted_metadata[name])
                        if current.signed.version < previous.signed.version:
                            raise TrustError('Trusted metadata version must not decrease')
                        if (current.signed.version == previous.signed.version and
                                current.signed.to_dict() != previous.signed.to_dict()):
                            raise TrustError('Metadata changed without a version increase')
                if not progress_notified:
                    # A successful refresh also authenticates the newer clock,
                    # even when every metadata byte is unchanged.
                    _notify(on_trusted_metadata, dict(updated))
                def target(path, limit):
                    package_inventory.canonical_path(path)
                    item = updater.get_targetinfo(path)
                    if item is None or item.length > limit or 'sha256' not in item.hashes:
                        raise TrustError('Required signed target is absent or exceeds its limit')
                    # Never let target paths determine a local output path.
                    output = targets / hashlib.sha256(path.encode()).hexdigest()
                    return Path(updater.download_target(item, str(output))).read_bytes()
                descriptor_bytes = target('release.json', DESCRIPTOR_LIMIT)
                descriptor = _descriptor(descriptor_bytes, expected_platform)
                inventory_bytes = target(descriptor['inventory'], INVENTORY_LIMIT)
                inventory = package_inventory.loads(inventory_bytes)
                archive = target(descriptor['archive'], ARCHIVE_LIMIT)
                if (inventory['package_id'] != descriptor['package_id'] or
                        inventory['package_version'] != descriptor['version'] or
                        inventory['source_commit'] != descriptor['source_commit'] or
                        inventory['archive']['bytes'] != len(archive) or
                        inventory['archive']['sha256'] != hashlib.sha256(archive).hexdigest() or
                        inventory['archive']['name'] != Path(descriptor['archive']).name):
                    raise TrustError('Signed inventory does not describe this release archive')
                return VerifiedRelease(descriptor_bytes, archive, inventory_bytes, tuple(sorted(updated.items())))
        finally:
            os.close(fd)
    except _CallbackFailure as failure:
        raise failure.error
    except TrustError:
        raise
    except (exceptions.RepositoryError, exceptions.DownloadError, OSError, ValueError, KeyError, TypeError) as error:
        raise TrustError('Offline update signature, metadata or file verification failed') from None

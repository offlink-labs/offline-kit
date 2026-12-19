"""Transactional Beta updates exercised only inside explicitly created fixtures.

Production enrollment is deliberately absent. Trust state lives outside the
application directory and is never exchanged or lowered by application rollback.
"""
from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
import base64
import ctypes
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tarfile
import tempfile
import uuid

from scripts import package_inventory, recovery
from scripts.storage import path_identity, identity_token
from . import update_migrations

MAX_STATE = 128 * 1024**2
APP_PREFIXES = ('src/', 'scripts/', 'frontend/dist/', 'docs/', 'schemas/', 'packages/', 'resources/')
APP_FILES = {'bootstrap.sh', 'Makefile', 'LICENSE', 'THIRD_PARTY_NOTICES.md', 'README.md', 'GETTING_STARTED.md', 'TECHNICAL_GUIDE.md', 'requirements-updater.txt'}
RESERVE = 256 * 1024**2


class UpdateError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise UpdateError(message)


def identity(path):
    return identity_token(path_identity(path))


def regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'Expected an unlinked regular file')
    return info


def read_bytes(path, limit):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= limit,
                'Unsafe or oversized input')
        value = stream.read(limit + 1)
        require(len(value) <= limit, 'Input exceeded its bound')
        return value


def load_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'Duplicate JSON field')
            result[key] = value
        return result
    return json.loads(read_bytes(path, MAX_STATE), object_pairs_hook=pairs,
                      parse_constant=lambda value: require(False, 'Non-finite JSON value'))


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_json(path, value):
    payload = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    require(len(payload) <= MAX_STATE, 'Updater state exceeds its size limit')
    parent_pin = identity(path.parent)
    if os.path.lexists(path):
        regular(path)
    temporary = path.with_name('.' + path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('xb') as stream:
            os.chmod(temporary, 0o600)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        require(identity(path.parent) == parent_pin, 'State directory changed')
        os.replace(temporary, path)
        sync_directory(path.parent)
    finally:
        if temporary.exists() and identity(path.parent) == parent_pin:
            temporary.unlink()


def snapshot(root, *, copy_to=None):
    """Read a pinned tree through no-follow descriptors; optionally copy it."""
    pin = identity(root)
    result = {'files': {}, 'directories': []}
    fingerprint = lambda info: (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
                                info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    with ExitStack() as stack:
        source = recovery._open_directory(root)
        stack.callback(os.close, source)
        device = os.fstat(source).st_dev
        target = None
        if copy_to is not None:
            copy_to.mkdir(mode=0o700)
            target = os.open(copy_to, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            stack.callback(os.close, target)
        def walk(directory, output, prefix):
            directory_before = os.fstat(directory)
            for name in sorted(os.listdir(directory)):
                relative = prefix + name
                before = os.stat(name, dir_fd=directory, follow_symlinks=False)
                require(before.st_dev == device, 'Cross-device entry in installation')
                is_directory = stat.S_ISDIR(before.st_mode)
                require(is_directory or (stat.S_ISREG(before.st_mode) and before.st_nlink == 1),
                        'Linked or special entry in installation')
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                if is_directory:
                    flags |= os.O_DIRECTORY
                with ExitStack() as entry:
                    child = os.open(name, flags, dir_fd=directory)
                    entry.callback(os.close, child)
                    require(fingerprint(os.fstat(child)) == fingerprint(before), 'Installation entry changed')
                    destination = None
                    if output is not None:
                        if is_directory:
                            os.mkdir(name, mode=0o700, dir_fd=output)
                            destination = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=output)
                        else:
                            destination = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                                  0o600, dir_fd=output)
                        entry.callback(os.close, destination)
                    if is_directory:
                        result['directories'].append(relative)
                        walk(child, destination, relative + '/')
                    else:
                        digest, size = hashlib.sha256(), 0
                        while chunk := os.read(child, 1024 * 1024):
                            size += len(chunk)
                            require(size <= before.st_size, 'Installation file grew during capture')
                            digest.update(chunk)
                            if destination is not None:
                                pending = memoryview(chunk)
                                while pending:
                                    written = os.write(destination, pending)
                                    require(written > 0, 'Copy made no progress')
                                    pending = pending[written:]
                        require(size == before.st_size, 'Installation file shrank during capture')
                        result['files'][relative] = {'sha256': digest.hexdigest(), 'bytes': size,
                                                    'mode': stat.S_IMODE(before.st_mode)}
                    if destination is not None:
                        os.fchmod(destination, stat.S_IMODE(before.st_mode))
                        os.fsync(destination)
                    require(fingerprint(os.fstat(child)) == fingerprint(before) and
                            fingerprint(os.stat(name, dir_fd=directory, follow_symlinks=False)) == fingerprint(before),
                            'Installation changed while reading')
            require(fingerprint(os.fstat(directory)) == fingerprint(directory_before),
                    'Installation directory changed while reading')
        walk(source, target, '')
        if target is not None:
            os.fchmod(target, stat.S_IMODE(os.fstat(source).st_mode))
            os.fsync(target)
    result['directories'].sort()
    require(identity(root) == pin, 'Installation identity changed')
    return result


def copy_installation(source, stage):
    return snapshot(source, copy_to=stage)


def application_files(inventory):
    package_inventory.validate(inventory)
    require(inventory['package_id'] == 'offline-kit', 'Wrong package identity')
    result = {}
    for row in inventory['files']:
        name = row['path']
        require(name in APP_FILES or name.startswith(APP_PREFIXES),
                'Application inventory claims workspace-owned data')
        result[name] = row
    return result


def verify_application(root, inventory):
    root_fd = recovery._open_directory(root)
    try:
        for name, row in application_files(inventory).items():
            with recovery._open_file(root_fd, name) as fd:
                info = os.fstat(fd)
                require(info.st_nlink == 1 and info.st_size == row['bytes'], 'Installed application size or links differ')
                with os.fdopen(os.dup(fd), 'rb') as stream:
                    require(hashlib.file_digest(stream, 'sha256').hexdigest() == row['sha256'],
                            'Installed application checksum differs')
                require(recovery._fingerprint(os.fstat(fd)) == recovery._fingerprint(info),
                        'Installed application changed while checking')
        recovery._check_directory(root, root_fd)
    finally:
        os.close(root_fd)


class _BoundedTarStream:
    """Bound all expanded bytes before tarfile parses extended headers."""
    def __init__(self, stream, limit):
        self.stream, self.remaining = stream, limit

    def read(self, size=-1):
        size = self.remaining + 1 if size < 0 else min(size, self.remaining + 1)
        value = self.stream.read(size)
        self.remaining -= len(value)
        require(self.remaining >= 0, 'Expanded archive including metadata exceeds its limit')
        return value


def inventory_digest(inventory):
    return hashlib.sha256(package_inventory.dumps(inventory).encode()).hexdigest()


def exchange(left, right):
    library = ctypes.CDLL(None, use_errno=True)
    if sys.platform == 'darwin':
        function = library.renamex_np
        function.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        result = function(os.fsencode(left), os.fsencode(right), 2)
    elif sys.platform.startswith('linux') and hasattr(library, 'renameat2'):
        function = library.renameat2
        function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        result = function(-100, os.fsencode(left), -100, os.fsencode(right), 2)
    else:
        raise UpdateError('Atomic directory exchange is unavailable')
    if result:
        raise OSError(ctypes.get_errno(), 'Atomic directory exchange failed')
    sync_directory(left.parent)


def _fixture_parent(parent):
    parent = Path(parent).absolute()
    require(parent.resolve() == parent and parent.is_dir(), 'Choose a real fixture directory')
    allowed = {Path(tempfile.gettempdir()).resolve(), Path('/private/tmp').resolve(), Path('/tmp').resolve()}
    require(any(parent != base and parent.is_relative_to(base) for base in allowed),
            'Production enrollment is not configured; fixtures must stay in temporary storage')
    return parent


def initialize_fixture(parent, *, trusted_root, version, inventory):
    """Enroll disposable authority for an existing synthetic kit in temporary storage."""
    parent = _fixture_parent(parent)
    root, state = parent / 'kit', parent / 'trust-state'
    require(not os.path.lexists(parent / '.beta-fixture.json') and not os.path.lexists(state),
            'Fixture is already initialized')
    require(inventory['package_version'] == version, 'Baseline version differs')
    verify_application(root, inventory)
    snapshot(root)
    state.mkdir(mode=0o700)
    instance = uuid.uuid4().hex
    atomic_json(parent / '.beta-fixture.json', {'schema_version': 1, 'instance': instance,
                                               'mode': 'disposable-keys-only'})
    atomic_json(state / 'state.json', {'schema_version': 1, 'instance': instance,
        'trusted_root': base64.b64encode(trusted_root).decode(), 'metadata': {},
        'sequence': 0, 'reserved_archive_sha256': None, 'reserved_release_sha256': None, 'last_seen_time': None,
        'active': {'version': version, 'inventory': inventory, 'identity': identity(root), 'sequence': 0},
        'previous': None, 'abandoned_stages': []})
    return BetaUpdater(parent)


class BetaUpdater:
    """Fixture-bound application of the same verify/stage/exchange protocol."""
    def __init__(self, parent, *, fault=None):
        self.parent = _fixture_parent(parent)
        self.root = self.parent / 'kit'
        self.state_dir = self.parent / 'trust-state'
        marker = load_json(self.parent / '.beta-fixture.json')
        require(marker.get('schema_version') == 1 and marker.get('mode') == 'disposable-keys-only',
                'Production enrollment is not configured')
        self.instance = marker['instance']
        self.parent_pin, self.state_pin = identity(self.parent), identity(self.state_dir)
        self.fault = fault or (lambda point: None)

    def check(self):
        require(identity(self.parent) == self.parent_pin and identity(self.state_dir) == self.state_pin,
                'Fixture volume or state directory changed')

    def state(self):
        self.check()
        value = load_json(self.state_dir / 'state.json')
        require(value.get('schema_version') == 1 and value.get('instance') == self.instance,
                'Updater state does not belong to this fixture')
        return value

    def persist(self, value):
        self.check()
        atomic_json(self.state_dir / 'state.json', value)
        self.check()

    @contextmanager
    def locked(self):
        with ExitStack() as stack:
            for path in (self.parent, self.state_dir):
                fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                stack.callback(os.close, fd)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise UpdateError('Another updater is using this fixture') from exc
            self.check()
            lock = self.root / '.setup.lock'
            if os.path.lexists(lock):
                regular(lock)
                fd = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                stack.callback(os.close, fd)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise UpdateError('Close the app before updating') from exc
            yield

    def journal(self, value):
        self.check()
        atomic_json(self.state_dir / 'transaction.json', value)
        self.fault('after_' + value['phase'])

    def transaction(self):
        path = self.state_dir / 'transaction.json'
        if not os.path.lexists(path):
            return None
        value = load_json(path)
        name = value['stage']
        require(Path(name).name == name and name.startswith('.kit.beta-stage-'), 'Unsafe retained stage')
        return value

    def apply(self, bundle, *, now=None):
        from .update_trust import verify_bundle
        now = now or datetime.now(timezone.utc)
        require(now.tzinfo is not None, 'An aware clock is required')
        with self.locked():
            state = self.state()
            require(not self.transaction(), 'An interrupted transaction exists; resume or abandon it first')
            require(state['last_seen_time'] is None or now.timestamp() >= state['last_seen_time'],
                    'Clock moved backwards; update refused')
            def retain_metadata(metadata):
                # Authentication progress is independent of package eligibility:
                # rejected targets must not restore revoked signing authority.
                state['trusted_root'] = base64.b64encode(metadata['root.json']).decode()
                state['metadata'].update({key:base64.b64encode(value).decode() for key,value in metadata.items()})
                state['last_seen_time'] = now.timestamp()
                self.persist(state)

            release = verify_bundle(Path(bundle), trusted_root=base64.b64decode(state['trusted_root']),
                trusted_metadata={key: base64.b64decode(value) for key, value in state['metadata'].items()},
                now=now, expected_platform='macos-arm64',
                on_trusted_root=lambda raw: retain_metadata({'root.json': raw}),
                on_trusted_metadata=retain_metadata)
            descriptor, inventory = release.descriptor, release.inventory
            archive_sha = hashlib.sha256(release.archive).hexdigest()
            release_sha = hashlib.sha256(json.dumps(
                {'descriptor': descriptor, 'inventory': inventory, 'archive_sha256': archive_sha},
                sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
            require(descriptor['sequence'] > state['sequence'] or
                    (descriptor['sequence'] == state['sequence'] and archive_sha == state['reserved_archive_sha256']
                     and release_sha == state['reserved_release_sha256']),
                    'Release sequence rollback or conflicting package')
            require(identity(self.root) == state['active']['identity'], 'Installation identity changed')
            verify_application(self.root, state['active']['inventory'])
            if state['active']['version'] == descriptor['version']:
                require(inventory_digest(inventory) == inventory_digest(state['active']['inventory']),
                        'Installed release identity conflicts')
                state.update(sequence=descriptor['sequence'], reserved_archive_sha256=archive_sha, reserved_release_sha256=release_sha,
                    last_seen_time=now.timestamp(), trusted_root=base64.b64encode(release.newmetadata['root.json']).decode(),
                    metadata={key:base64.b64encode(value).decode() for key,value in release.newmetadata.items()})
                self.persist(state)
                return {'status': 'already-current', 'version': descriptor['version']}
            require(state['active']['version'] in descriptor['from_versions'] and
                    descriptor['from_inventory_sha256'] == inventory_digest(state['active']['inventory']),
                    'Update does not support this exact installed baseline')
            application_files(inventory)
            plan = update_migrations.inspect_workspace(self.root, state['active']['version'], descriptor['version'])
            before = snapshot(self.root)
            budget = sum(row['bytes'] for row in before['files'].values()) + sum(row['bytes'] for row in inventory['files']) + RESERVE
            require(shutil.disk_usage(self.parent).free >= budget, 'Insufficient space for a complete recovery copy')
            state.update(sequence=descriptor['sequence'], reserved_archive_sha256=archive_sha, reserved_release_sha256=release_sha,
                         last_seen_time=now.timestamp(), trusted_root=base64.b64encode(release.newmetadata['root.json']).decode(),
                         metadata={key:base64.b64encode(value).decode() for key,value in release.newmetadata.items()})
            self.fault('before_reservation')
            self.persist(state)
            self.fault('after_reservation')
            stage = self.parent / ('.kit.beta-stage-' + uuid.uuid4().hex)
            transaction = {'kind':'update', 'phase':'reserved', 'stage':stage.name, 'before':before,
                'before_identity':identity(self.root), 'old_active':state['active'], 'plan':plan,
                'next_active':{'version':descriptor['version'], 'inventory':inventory, 'sequence':descriptor['sequence'],
                               'release_descriptor':descriptor},
                'space_budget_bytes':budget}
            self.journal(transaction)
            self.fault('before_copy')
            require(copy_installation(self.root, stage) == before, 'Copied source differs')
            require(snapshot(stage) == before and snapshot(self.root) == before, 'Recovery copy differs or source changed')
            transaction['stage_identity'] = identity(stage)
            transaction['phase'] = 'copied'
            self.journal(transaction)
            self._replace_application(stage, state['active']['inventory'], inventory, release.archive)
            self.fault('before_migration')
            transaction['migration_verification'] = update_migrations.migrate_workspace(stage, plan)
            transaction['next_active']['migration_verification'] = transaction['migration_verification']
            transaction['phase'] = 'migrated'
            self.journal(transaction)
            verify_application(stage, inventory)
            transaction['after'] = snapshot(stage)
            self._sync_tree(stage)
            transaction['phase'] = 'ready'
            self.journal(transaction)
            return self._switch(state, transaction)

    def _replace_application(self, stage, old_inventory, new_inventory, archive):
        old, new = application_files(old_inventory), application_files(new_inventory)
        seen = {}
        require(sum(row['bytes'] for row in new.values()) <= 512 * 1024**2, 'Expanded application exceeds fixture limit')
        # Allow ordinary GNU/PAX names and padding, but cap metadata independently
        # of compressed size. Streaming prevents tarfile seeking beyond the bound.
        expanded_limit = min(sum(row['bytes'] for row in new.values()) + len(new) * 4096 + 1024**2,
                             544 * 1024**2)
        with gzip.GzipFile(fileobj=io.BytesIO(archive), mode='rb') as expanded:
            bounded = _BoundedTarStream(expanded, expanded_limit)
            with tarfile.open(fileobj=bounded, mode='r|') as bundle:
                paths = package_inventory.InventoryPaths()
                for member in bundle:
                    require(member.isfile() and member.name.startswith('offline-kit/'), 'Unsafe application archive member')
                    name = paths.add(member.name[len('offline-kit/'):])
                    require(name in new, 'Unlisted application archive member')
                    require(member.size == new[name]['bytes'], 'Archive entry size differs')
                    raw = bundle.extractfile(member).read(member.size + 1)
                    require(len(raw) == member.size and hashlib.sha256(raw).hexdigest() == new[name]['sha256'],
                            'Archive entry checksum differs')
                    path = stage / name
                    require(path.resolve() == path, 'Linked staged application path')
                    require(name in old or not os.path.lexists(path), 'New application file conflicts with retained user data')
                    if path.exists():
                        regular(path)
                        path.unlink()
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open('xb') as output:
                        output.write(raw)
                        output.flush()
                        os.fsync(output.fileno())
                    os.chmod(path, 0o755 if member.mode & 0o111 else 0o644)
                    seen[name] = {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}
            # tarfile stops at its end markers: include trailing gzip members/data.
            while bounded.read(65536):
                pass
        package_inventory.validate_against(new_inventory, files=seen,
            archive=new_inventory['archive'], source_commit=new_inventory['source_commit'],
            package_version=new_inventory['package_version'])
        for name in old.keys() - new.keys():
            (stage / name).unlink()

    def _sync_tree(self, root):
        for current, _, files in os.walk(root, topdown=False):
            for name in files:
                fd = os.open(Path(current)/name, os.O_RDONLY | os.O_NOFOLLOW)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            sync_directory(Path(current))
        sync_directory(root.parent)

    def _switch(self, state, transaction):
        # Hold both installation locks across the directory exchange. The launcher
        # opening the new kit path must see a held lock until state is durable.
        with ExitStack() as stack:
            lock = self.parent / transaction['stage'] / '.setup.lock'
            if os.path.lexists(lock):
                regular(lock)
                fd = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                stack.callback(os.close, fd)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as exc:
                    raise UpdateError('Close the retained app before updating') from exc
            return self._switch_locked(state, transaction)

    def _switch_locked(self, state, transaction):
        stage = self.parent / transaction['stage']
        self.check()
        original = (identity(self.root) == transaction['before_identity'] and
                    identity(stage) == transaction['stage_identity'])
        switched = (identity(self.root) == transaction['stage_identity'] and
                    identity(stage) == transaction['before_identity'])
        require(original or switched, 'Installation/stage identity changed; keep both copies')
        if original:
            require(transaction['phase'] == 'ready', 'Partial stage must be abandoned; original is unchanged')
            self.fault('before_exchange')
            require(snapshot(self.root) == transaction['before'] and snapshot(stage) == transaction['after'],
                    'Files changed before exchange; keep both copies')
            self.check()
            require(identity(self.root) == transaction['before_identity'] and
                    identity(stage) == transaction['stage_identity'],
                    'Installation/stage identity changed before exchange; keep both copies')
            exchange(self.root, stage)
            self.fault('after_exchange')
        require(identity(self.root) == transaction['stage_identity'] and
                identity(stage) == transaction['before_identity'], 'Installation/stage identity changed after exchange')
        require(snapshot(self.root) == transaction['after'] and snapshot(stage) == transaction['before'],
                'Post-switch verification failed; keep both copies')
        transaction['phase'] = 'switched'
        self.journal(transaction)
        next_active = dict(transaction['next_active'], identity=identity(self.root))
        state['previous'] = {'path':stage.name, 'identity':identity(stage), 'snapshot':transaction['before'],
                             'active':transaction['old_active'], 'after_snapshot':transaction['after']}
        state['active'] = next_active
        self.fault('before_complete')
        require(identity(self.root) == transaction['stage_identity'] and
                identity(stage) == transaction['before_identity'], 'Installation/stage identity changed before completion')
        require(snapshot(self.root) == transaction['after'] and snapshot(stage) == transaction['before'],
                'Files changed before completion; keep both copies')
        self.persist(state)
        self.fault('after_complete')
        (self.state_dir / 'transaction.json').unlink()
        sync_directory(self.state_dir)
        return {'status':'updated' if transaction['kind'] == 'update' else 'rolled-back',
                'version':next_active['version'], 'retained_copy':stage.name}

    def resume(self):
        with self.locked():
            transaction = self.transaction()
            require(transaction is not None, 'No interrupted update exists')
            require(transaction['phase'] in ('ready', 'switched'),
                    'Partial stage must be abandoned; original is unchanged')
            return self._switch(self.state(), transaction)

    def abandon(self):
        """Clear a pre-switch transaction, retaining every staged byte for inspection."""
        with self.locked():
            transaction = self.transaction()
            require(transaction is not None, 'No interrupted update exists')
            require(identity(self.root) == transaction['before_identity'] and snapshot(self.root) == transaction['before'],
                    'Original changed or exchange completed; do not abandon')
            state = self.state()
            stage = self.parent / transaction['stage']
            if os.path.lexists(stage):
                state['abandoned_stages'].append(stage.name)
            self.persist(state)
            (self.state_dir / 'transaction.json').unlink()
            sync_directory(self.state_dir)
            return {'status':'abandoned', 'retained_stage':stage.name if stage.exists() else None}

    def rollback(self, *, retain_later_edits=False):
        with self.locked():
            state = self.state()
            require(not self.transaction(), 'Resolve the interrupted transaction first')
            previous = state['previous']
            require(previous is not None and previous['active']['sequence'] < state['active']['sequence'],
                    'No older retained installation is available')
            name = previous['path']
            require(Path(name).name == name and name.startswith('.kit.beta-stage-'), 'Unsafe previous copy')
            stage = self.parent / name
            require(identity(self.root) == state['active']['identity'] and identity(stage) == previous['identity'],
                    'Installation or previous copy changed identity')
            require(snapshot(stage) == previous['snapshot'], 'Previous recovery copy is missing or corrupt')
            verify_application(self.root, state['active']['inventory'])
            current = snapshot(self.root)
            require(current == previous['after_snapshot'] or retain_later_edits,
                    'Later edits block rollback; retain the upgraded copy explicitly')
            transaction = {'kind':'rollback', 'phase':'ready', 'stage':name,
                'before':current, 'after':previous['snapshot'], 'before_identity':identity(self.root),
                'stage_identity':identity(stage), 'old_active':state['active'], 'next_active':previous['active']}
            self.journal(transaction)
            return self._switch(state, transaction)

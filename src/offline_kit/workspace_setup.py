"""Non-destructive native-launcher workspace preparation on an external APFS SSD."""
from contextlib import closing, contextmanager
import errno
import fcntl
import json
import os
from pathlib import Path
import plistlib
import re
import signal
import sqlite3
import stat
import struct
import subprocess
import tempfile
import uuid
from urllib.parse import quote

from .paths import PathError, writer_paths
from .sqlite_snapshot import readonly_snapshot, SnapshotLimitError

from scripts.storage import directory_identity, identity_token, path_identity, WorkspaceGuard, StorageError, expected_mount

FORMAT_VERSION = 1
RESERVE_BYTES = 256 * 1024 * 1024
MAX_JSON_BYTES = 32 * 1024


class SetupError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def verify_packaged_runtime(resources):
    """Exercise the required local stack without starting a server or opening a kit."""
    try:
        import uvicorn
        from .web import create_app
        index = resources / 'ui/index.html'
        if (not callable(create_app) or not callable(uvicorn.run) or index.parent.is_symlink()
                or index.is_symlink() or not index.is_file() or not index.stat().st_size):
            raise ValueError('Missing application resources')
        with closing(sqlite3.connect(':memory:')) as database:
            database.execute('CREATE VIRTUAL TABLE probe USING fts5(content)')
    except (ImportError, OSError, AttributeError, ValueError, sqlite3.Error):
        raise SetupError('runtime_unavailable', 'The app could not load its built-in tools. Reinstall Offline Kit and try again.') from None


def _free_bytes(path):
    usage = os.statvfs(path)
    return usage.f_bavail * usage.f_frsize


def checked_path(value):
    if not isinstance(value, (str, Path)) or not str(value) or '\0' in str(value):
        raise SetupError('invalid_path', 'Choose an existing folder on the SSD.')
    path = Path(os.path.abspath(value))
    for item in (path, *path.parents):
        if item.is_symlink() and str(item) not in ('/tmp', '/var'):
            raise SetupError('unsafe_path', 'Choose the real folder, not a symbolic link.')
    if not path.is_dir():
        raise SetupError('drive_unavailable', 'Reconnect and unlock the SSD, then choose its folder again.')
    return path.resolve(strict=True)


def inspect_volume(path):
    try:
        selected_mount = expected_mount(path)
    except StorageError:
        raise SetupError('external_drive_required', 'Choose a mounted external SSD under Locations in Finder.') from None
    if not selected_mount.is_mount() or selected_mount.is_symlink() or not path.is_relative_to(selected_mount):
        raise SetupError('drive_unavailable', 'Choose a mounted external volume.')
    # diskutil accepts a device or mounted volume, not an arbitrary subfolder.
    result = subprocess.run(['/usr/sbin/diskutil', 'info', '-plist', str(selected_mount)],
                            capture_output=True, timeout=15, check=False)
    try:
        info = plistlib.loads(result.stdout)
    except (ValueError, plistlib.InvalidFileException):
        raise SetupError('volume_unavailable', 'macOS could not inspect this drive. Reconnect it and try again.') from None
    if result.returncode or not isinstance(info, dict):
        raise SetupError('volume_unavailable', 'macOS could not inspect this drive. Reconnect it and try again.')
    mount = info.get('MountPoint')
    volume_uuid = info.get('VolumeUUID')
    if (not mount or not volume_uuid or Path(mount) != selected_mount or
            not Path(mount).is_mount() or not path.is_relative_to(Path(mount))):
        raise SetupError('drive_unavailable', 'Choose a mounted external volume.')
    if info.get('Internal') is not False:
        raise SetupError('external_drive_required', 'Choose an external SSD. Internal storage is not supported by this setup.')
    if str(info.get('FilesystemType', '')).lower() != 'apfs':
        raise SetupError('unsupported_filesystem', 'This setup supports APFS volumes. No disk has been changed.')
    if info.get('Writable') is not True or info.get('ReadOnlyVolume') is True or info.get('ReadOnlyMedia') is True:
        raise SetupError('read_only_drive', 'This drive is read-only. Choose a writable APFS volume.')
    return {'filesystem':'apfs', 'external':True, 'volume_uuid':str(volume_uuid).upper(),
            'mount':str(mount), 'encrypted':info.get('Encrypted') if isinstance(info.get('Encrypted'), bool) else None}


def _regular(fd):
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise SetupError('unsafe_workspace', 'Workspace metadata is unsafe. Choose another kit.')
    return info


def _read_json(directory_fd, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
    try:
        if _regular(fd).st_size > MAX_JSON_BYTES:
            raise SetupError('invalid_kit', 'Workspace metadata is too large or damaged.')
        value = json.loads(os.read(fd, MAX_JSON_BYTES + 1))
        if not isinstance(value, dict):
            raise ValueError('not object')
        return value
    finally:
        os.close(fd)


def _publish(directory_fd, name, payload, *, replace=True):
    """Publish only to a pinned directory, without following an existing target."""
    temporary = '.setup-' + uuid.uuid4().hex + '.tmp'
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory_fd)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as output:
            output.write(payload)
            output.flush()
            os.fsync(fd)
        try:
            existing = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if existing is not None and (not replace or not stat.S_ISREG(existing.st_mode) or existing.st_nlink != 1):
            raise SetupError('workspace_conflict', 'Setup found an unexpected file and left it unchanged.')
        if replace:
            os.replace(temporary, name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
        else:
            # link+unlink gives exclusive publication without replacing a raced target.
            os.link(temporary, name, src_dir_fd=directory_fd, dst_dir_fd=directory_fd, follow_symlinks=False)
            os.unlink(temporary, dir_fd=directory_fd)
        os.fsync(directory_fd)
    finally:
        os.close(fd)
        try:
            os.unlink(temporary, dir_fd=directory_fd)
        except FileNotFoundError:
            pass


def _write_json(fd, name, data, *, replace=True):
    _publish(fd, name, (json.dumps(data, sort_keys=True) + '\n').encode(), replace=replace)


@contextmanager
def _initial_claim():
    """Normal cancellation is delivered only after the incomplete-kit marker exists."""
    previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, previous)


class WorkspaceSetup:
    def __init__(self, resource_root, *, volume_inspector=inspect_volume, require_mount=True, progress=None):
        self.resource_root = Path(resource_root).resolve(strict=True)
        self.volume_inspector = volume_inspector
        self.require_mount = require_mount
        self.progress = progress or (lambda phase, message: None)

    def _inspect(self, value):
        path = checked_path(value)
        if path.is_relative_to(self.resource_root) or self.resource_root.is_relative_to(path):
            raise SetupError('application_folder', 'Choose storage outside the application resource folder.')
        volume = self.volume_inspector(path)
        if not os.access(path, os.R_OK | os.W_OK | os.X_OK):
            raise SetupError('permission_denied', 'Allow Offline Kit to read and write this folder or select another folder.')
        guard = WorkspaceGuard(path, require_mount=self.require_mount)
        pin = path_identity(path)
        if self.require_mount:
            try:
                matches = len(pin) > 2 and uuid.UUID(volume['volume_uuid']).bytes == pin[2]
            except (ValueError, KeyError, AttributeError):
                matches = False
            if not matches:
                raise SetupError('drive_changed', 'The drive changed during inspection. Select it again.')
        try:
            selection = writer_paths(path, guard, resources=self.resource_root)
        except PathError as exc:
            raise SetupError(exc.code, 'Setup cannot use this layout. Check the selected folder.') from None
        if selection.workspace_identity != pin:
            raise SetupError('drive_changed', 'The selected workspace changed. Select it again.')
        return path, volume, selection, pin

    def inspect(self, request):
        path, volume, guard, pin = self._inspect(request.get('path'))
        guard.check()
        free = _free_bytes(path)
        from .sample_library import bundle_path, load_bundle
        samples = bundle_path(self.resource_root)
        details = {}
        if self.require_mount or samples.exists() or samples.is_symlink():
            manifest = load_bundle(samples)
            details = {'sample_bytes':sum(d['bytes'] for d in manifest['documents']), 'sample_count':len(manifest['documents'])}
        return {**volume, 'path':str(path), 'parent_identity':identity_token(pin),
                'free_bytes':free, 'required_bytes':RESERVE_BYTES, 'proposed_name':'Offline Kit', **details}

    @contextmanager
    def _pinned(self, path, guard, pin):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            self._check(path, guard, pin)
            if directory_identity(fd) != pin:
                raise SetupError('drive_changed', 'The selected drive changed. Select it again.')
            yield fd
        finally:
            os.close(fd)

    def _check(self, path, guard, pin):
        try:
            guard.check()
        except PathError as exc:
            raise StorageError('The selected workspace changed. Select it again.') from exc
        if path_identity(path) != pin:
            raise SetupError('drive_changed', 'The selected workspace changed. Select it again.')

    @contextmanager
    def _lock(self, root_fd, *, create=False):
        flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
        if create:
            flags |= os.O_CREAT | os.O_EXCL
        fd = os.open('.setup.lock', flags, 0o600, dir_fd=root_fd)
        try:
            _regular(fd)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SetupError('workspace_busy', 'Another setup is using this workspace. Wait and try again.') from None
            yield
        finally:
            os.close(fd)

    def _kit(self, root_fd):
        try:
            data = _read_json(root_fd, 'kit.json')
        except FileNotFoundError:
            raise SetupError('unrecognized_kit', 'This is not a recognized kit. Create a new kit in a separate folder.') from None
        if (any(type(data.get(name)) is not int for name in ('format_version','min_reader_version','min_writer_version')) or
                data.get('format_version') != FORMAT_VERSION or data.get('min_reader_version') != 1 or
                data.get('min_writer_version') != 1):
            raise SetupError('incompatible_kit', 'This kit needs a different app version. It has not been changed.')
        try:
            uuid.UUID(data['kit_id'])
        except (KeyError, ValueError, TypeError, AttributeError):
            raise SetupError('invalid_kit', 'Workspace identity is damaged. It has not been changed.') from None
        if data.get('state') not in ('incomplete', 'ready'):
            raise SetupError('invalid_kit', 'Workspace setup state is damaged.')
        return data

    @staticmethod
    def _pending_catalog_work(index_fd):
        pending = False
        for name in ('catalog.sqlite-journal', 'catalog.sqlite-wal', 'catalog.sqlite-shm'):
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=index_fd)
            except FileNotFoundError:
                continue
            try:
                info = _regular(fd)
                pending = pending or (name != 'catalog.sqlite-shm' and info.st_size > 0)
            finally:
                os.close(fd)
        return pending

    def _recover_catalog(self, path, root_fd, guard, pin):
        """Explicit SQLite rollback/WAL recovery only; never create/reset a catalog."""
        index_fd = os.open('index', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
        try:
            database_fd = os.open('catalog.sqlite', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=index_fd)
            try:
                original = _regular(database_fd)
                from .sqlite_snapshot import MAX_SNAPSHOT_BYTES
                if original.st_size > MAX_SNAPSHOT_BYTES:
                    raise SetupError('catalog_too_large', str(SnapshotLimitError()))
                if not self._pending_catalog_work(index_fd):
                    return
                self._check(path, guard, pin)
                if os.pread(database_fd, 16, 0) != b'SQLite format 3\x00':
                    raise SetupError('catalog_needs_repair', 'The catalog is damaged. Your files were preserved; no reset was attempted.')
                cold_journal = False
                sidecar_identities = {}
                database_page_size = int.from_bytes(os.pread(database_fd, 2, 16), 'big')
                database_page_size = 65536 if database_page_size == 1 else database_page_size
                for name, signatures in (
                        ('catalog.sqlite-journal', (bytes.fromhex('d9d505f920a163d7'),)),
                        ('catalog.sqlite-wal', (bytes.fromhex('377f0682'), bytes.fromhex('377f0683')))):
                    try:
                        sidecar = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=index_fd)
                    except FileNotFoundError:
                        continue
                    try:
                        info = _regular(sidecar)
                        sidecar_identities[name] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
                        header = os.pread(sidecar, 28, 0)
                        valid = not info.st_size or header[:len(signatures[0])] in signatures
                        if not valid and name == 'catalog.sqlite-journal' and len(header) == 28 and header[:12] == b'\0' * 12:
                            # An interrupted transaction that never spilled pages leaves
                            # SQLite's zeroed cold header. Accept only a complete, sane
                            # journal layout for this exact unchanged catalog size.
                            pages, sector, page_size = struct.unpack('>III', header[16:28])
                            cold_journal = (page_size == database_page_size and 512 <= page_size <= 65536 and
                                page_size & (page_size - 1) == 0 and 512 <= sector <= 65536 and
                                sector & (sector - 1) == 0 and pages * page_size == original.st_size and
                                info.st_size >= sector and (info.st_size - sector) % (page_size + 8) == 0)
                            valid = cold_journal
                        if not valid:
                            raise SetupError('catalog_needs_repair', 'Interrupted database metadata could not be verified. It was preserved; restore a known-good catalog or choose another kit.')
                    finally:
                        os.close(sidecar)
                index_info = os.fstat(index_fd)
                def check(*, before_open=False):
                    self._check(path, guard, pin)
                    linked_index = os.stat('index', dir_fd=root_fd, follow_symlinks=False)
                    linked_database = os.stat('catalog.sqlite', dir_fd=index_fd, follow_symlinks=False)
                    if ((linked_index.st_dev, linked_index.st_ino) != (index_info.st_dev, index_info.st_ino) or
                            (linked_database.st_dev, linked_database.st_ino) != (original.st_dev, original.st_ino)):
                        raise SetupError('drive_changed', 'The selected catalog changed. Its contents were preserved.')
                    self._pending_catalog_work(index_fd)  # Revalidate every existing sidecar before SQLite opens it.
                    if before_open:
                        for name, expected in sidecar_identities.items():
                            current = os.stat(name, dir_fd=index_fd, follow_symlinks=False)
                            if (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns, current.st_ctime_ns) != expected:
                                raise SetupError('drive_changed', 'Interrupted database metadata changed. Reopen the kit before recovery.')
                check(before_open=True)
                self.progress('recover_catalog', 'Recovering interrupted database work')
                # mode=rw refuses a missing catalog. No CREATE/schema/index reset statements.
                # Standard SQLite recovery restores the prior committed transaction.
                connection = None
                try:
                    check(before_open=True)
                    connection = sqlite3.connect('file:' + quote(str(path / 'index/catalog.sqlite')) + '?mode=rw', uri=True, timeout=1)
                    check()
                    if connection.execute('PRAGMA quick_check(1)').fetchone() != ('ok',):
                        raise SetupError('catalog_needs_repair', 'The catalog could not be recovered safely. Keep the kit and restore a known-good catalog; no reset was attempted.')
                    if cold_journal:
                        check()
                        version = connection.execute('PRAGMA user_version').fetchone()[0]
                        connection.execute('BEGIN IMMEDIATE')
                        # Rewriting the same SQLite metadata value asks SQLite itself
                        # to commit/delete its cold journal; no rows/schema are changed.
                        connection.execute('PRAGMA user_version=' + str(int(version)))
                        connection.commit()
                    if connection.execute('PRAGMA journal_mode').fetchone()[0].lower() == 'wal':
                        checkpoint = connection.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
                        if checkpoint[0] != 0:
                            raise SetupError('workspace_busy', 'The catalog is still in use. Close other applications using this kit and retry recovery.')
                        if connection.execute('PRAGMA journal_mode=DELETE').fetchone()[0].lower() != 'delete':
                            raise SetupError('catalog_needs_repair', 'The catalog could not finish checkpointing. Keep the kit connected and retry recovery.')
                    check()
                except sqlite3.Error:
                    raise SetupError('catalog_needs_repair', 'The catalog could not be recovered safely. Keep the kit and restore a known-good catalog; no reset was attempted.') from None
                finally:
                    if connection is not None:
                        connection.close()
                check()
            finally:
                os.close(database_fd)
        finally:
            os.close(index_fd)

    def _ready(self, root_fd):
        try:
            index_fd = os.open('index', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
        except FileNotFoundError:
            return False
        try:
            if self._pending_catalog_work(index_fd):
                raise SetupError('catalog_recovery_required', 'Interrupted database work needs recovery before this kit can open.')
            try:
                database_fd = os.open('catalog.sqlite', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=index_fd)
            except FileNotFoundError:
                return False
            try:
                _regular(database_fd)
                # Snapshot the pinned descriptor: Darwin SQLite cannot safely reopen /dev/fd.
                with readonly_snapshot(database_fd) as con:
                    names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
                    return {'files', 'files_fts', 'chunks'}.issubset(names) and con.execute('PRAGMA quick_check(1)').fetchone() == ('ok',)
            except SnapshotLimitError as error:
                raise SetupError('catalog_too_large', str(error)) from None
            except sqlite3.Error:
                return False
            finally:
                os.close(database_fd)
        finally:
            os.close(index_fd)

    def _result(self, path, volume, pin, data, ready, *, pending_catalog=False):
        if pending_catalog:
            return {'workspace':str(path), 'kit_id':data['kit_id'], 'state':'incomplete',
                    'volume_uuid':volume['volume_uuid'], 'workspace_identity':identity_token(pin),
                    'sample_library_installed':False, 'sample_repair_needed':True,
                    'recovery_status':'catalog_recovery_required',
                    'recovery_message':'Recover interrupted work to let SQLite restore its committed catalog, then check the included examples. Existing documents are not reset.'}
        from .sample_library import bundle_path
        installed = self._samples_ready(path, guard=WorkspaceGuard(path, require_mount=self.require_mount), pin=pin, data=data)
        bundled = bundle_path(self.resource_root).exists()
        repair = bool(ready and bundled and not installed)
        status = 'setup_incomplete' if not ready else 'samples_need_repair' if repair else 'ready'
        message = ('Continue the interrupted setup using the files already prepared.' if not ready else
                   'The included examples need checking. Repair examples restores missing files and rebuilds only their search entries. Edited files are preserved.' if repair else
                   'Workspace and catalog checked. Your library is ready to open.')
        return {'workspace':str(path), 'kit_id':data['kit_id'], 'state':'ready' if ready else 'incomplete',
                'volume_uuid':volume['volume_uuid'], 'workspace_identity':identity_token(pin),
                'sample_library_installed':installed, 'sample_repair_needed':repair,
                'recovery_status':status, 'recovery_message':message}

    def _samples_ready(self, path, *, guard, pin, data):
        from .sample_library import SampleLibrary, SampleError
        try:
            status = SampleLibrary(self.resource_root,path,guard=guard,expected_identity=pin).status()
            return all(status[k] for k in ('files_verified','reading_available','search_checked'))
        except (SampleError,OSError,ValueError):
            return False

    def create(self, request):
        parent, volume, parent_guard, parent_pin = self._inspect(request.get('parent'))
        if request.get('expected_parent_identity') != identity_token(parent_pin):
            raise SetupError('drive_changed', 'The selected drive changed. Review the selection again.')
        name = request.get('name')
        if (not isinstance(name, str) or not name.strip() or len(name.encode('utf-8')) > 180 or
                name in ('.', '..') or name.startswith('.') or re.search(r'[/\\\x00-\x1f:]', name)):
            raise SetupError('invalid_name', 'Use a simple folder name without slashes or special path characters.')
        if _free_bytes(parent) < RESERVE_BYTES:
            raise SetupError('insufficient_space', 'At least 256 MiB of free space is required to prepare a kit.')
        self.progress('prepare', 'Creating the workspace folder')
        with _initial_claim(), self._pinned(parent, parent_guard, parent_pin) as parent_fd:
            try:
                os.mkdir(name, 0o700, dir_fd=parent_fd)
            except FileExistsError:
                raise SetupError('folder_exists', 'That folder already exists. Open it as a kit or choose a new name.') from None
            child_fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
            try:
                child_pin = directory_identity(child_fd)
                data = {'format_version':1, 'kit_id':str(uuid.uuid4()), 'min_reader_version':1,
                        'min_writer_version':1, 'created_app_version':'mac-01.2-development',
                        'sample_pack_version':None, 'state':'incomplete'}
                with self._lock(child_fd, create=True):
                    _write_json(child_fd, 'kit.json', data, replace=False)
            finally:
                os.close(child_fd)
            self._check(parent, parent_guard, parent_pin)
        path = parent / name
        return self.resume({'path':str(path), 'expected_workspace_identity':identity_token(child_pin),
                            'expected_kit_id':data['kit_id'], 'expected_volume_uuid':volume['volume_uuid']})

    def _existing(self, request):
        path, volume, guard, pin = self._inspect(request.get('path'))
        token = request.get('expected_workspace_identity')
        if token is not None and token != identity_token(pin):
            raise SetupError('drive_changed', 'This is not the workspace that was selected. Select it again.')
        expected_volume = request.get('expected_volume_uuid')
        if expected_volume is not None and not isinstance(expected_volume, str):
            raise SetupError('invalid_request', 'The saved volume reference is invalid. Select the drive again.')
        if expected_volume and expected_volume.upper() != volume['volume_uuid'].upper():
            raise SetupError('drive_changed', 'This kit is on a different volume. Select it explicitly to continue.')
        return path, volume, guard, pin

    def open(self, request):
        path, volume, guard, pin = self._existing(request)
        with self._pinned(path, guard, pin) as root_fd:
            data = self._kit(root_fd)
            if request.get('expected_kit_id') and request['expected_kit_id'] != data['kit_id']:
                raise SetupError('kit_changed', 'This folder contains a different kit. Select it explicitly to continue.')
            with self._lock(root_fd):
                try:
                    catalog_ready = self._ready(root_fd)
                except SetupError as error:
                    if error.code != 'catalog_recovery_required':
                        raise
                    self._check(path, guard, pin)
                    return self._result(path, volume, pin, data, False, pending_catalog=True)
                if not catalog_ready and (data['state'] == 'ready' or (path / 'index/catalog.sqlite').exists()):
                    raise SetupError('catalog_needs_repair', 'The search catalog could not be verified. Your files were preserved. Restore a known-good catalog or choose another kit; example repair cannot reset this catalog.')
                ready = data['state'] == 'ready' and catalog_ready
                self._check(path, guard, pin)
                return self._result(path, volume, pin, data, ready)

    def start(self, request):
        """Read-only readiness decision shared by the setup bridge and launcher."""
        selected = self.open(request)
        if selected.get('recovery_status') == 'catalog_recovery_required':
            raise SetupError('catalog_recovery_required', selected['recovery_message'])
        if selected['state'] != 'ready':
            raise SetupError('setup_incomplete', 'Setup is incomplete. Select this kit and resume setup before starting it.')
        return selected

    def resume(self, request):
        if not isinstance(request.get('expected_workspace_identity'), str):
            raise SetupError('selection_required', 'Select and review the workspace before resuming setup.')
        path, volume, guard, pin = self._existing(request)
        with self._pinned(path, guard, pin) as root_fd, self._lock(root_fd):
            data = self._kit(root_fd)
            if request.get('expected_kit_id') and request['expected_kit_id'] != data['kit_id']:
                raise SetupError('kit_changed', 'This folder contains a different kit.')
            if data['state'] == 'ready':
                if not self._ready(root_fd):
                    raise SetupError('catalog_needs_repair', 'The catalog could not be verified. Restore a known-good catalog or choose another kit.')
                return self._result(path, volume, pin, data, True)
            usage = os.fstatvfs(root_fd)
            if usage.f_bavail * usage.f_frsize < RESERVE_BYTES:
                raise SetupError('insufficient_space', 'At least 256 MiB of free space is required to resume setup.')
            self._check(path, guard, pin)
            _write_json(root_fd, 'setup-state.json', {'version':1, 'kit_id':data['kit_id'], 'phase':'initializing'})
            for name in ('knowledge', 'index', 'runtime', 'config', 'logs'):
                self._check(path, guard, pin)
                try:
                    os.mkdir(name, 0o700, dir_fd=root_fd)
                except FileExistsError:
                    pass
                fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
                try:
                    if os.fstat(fd).st_dev != os.fstat(root_fd).st_dev:
                        raise SetupError('unsafe_workspace', 'A workspace folder points to another filesystem.')
                finally:
                    os.close(fd)
            self.progress('catalog', 'Preparing the local search catalog')
            self._check(path, guard, pin)
            index_fd = os.open('index', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
            try:
                if not self._ready(root_fd):
                    try:
                        os.stat('catalog.sqlite', dir_fd=index_fd, follow_symlinks=False)
                    except FileNotFoundError:
                        from scripts.index import db_connect
                        with tempfile.TemporaryDirectory(prefix='offline-kit-empty-index-') as temporary:
                            temporary_root = Path(temporary)
                            connection = db_connect(temporary_root)
                            connection.close()
                            payload = (temporary_root / 'index/catalog.sqlite').read_bytes()
                        self._check(path, guard, pin)
                        linked = os.stat('index', dir_fd=root_fd, follow_symlinks=False)
                        pinned = os.fstat(index_fd)
                        if (linked.st_dev, linked.st_ino) != (pinned.st_dev, pinned.st_ino):
                            raise SetupError('drive_changed', 'The index folder changed. Select the workspace again.')
                        _publish(index_fd, 'catalog.sqlite', payload, replace=False)
                    else:
                        raise SetupError('catalog_conflict', 'The existing catalog needs repair. Setup left it unchanged.')
            finally:
                os.close(index_fd)
            self.progress('verify', 'Checking workspace readiness')
            if not self._ready(root_fd):
                raise SetupError('catalog_unavailable', 'The local catalog could not be verified. Retry setup.')
            self._check(path, guard, pin)
            from .sample_library import SampleLibrary, bundle_path
            samples = bundle_path(self.resource_root)
            if self.require_mount or samples.exists() or samples.is_symlink():
                prepared = SampleLibrary(self.resource_root,path,guard=guard,expected_identity=pin).install(progress=self.progress)
                data['sample_pack_version'] = prepared['version']
                self._check(path,guard,pin)
            # Publish the authoritative ready marker last so journal failures remain resumable.
            _write_json(root_fd, 'setup-state.json', {'version':1, 'kit_id':data['kit_id'], 'phase':'ready'})
            data['state'] = 'ready'
            _write_json(root_fd, 'kit.json', data)
            return self._result(path, volume, pin, data, True)

    def repair_samples(self, request):
        required = ('expected_workspace_identity', 'expected_kit_id', 'expected_volume_uuid')
        if any(not isinstance(request.get(key), str) or not request[key] for key in required):
            raise SetupError('selection_required', 'Reopen and verify the selected kit before repairing examples.')
        path, volume, guard, pin = self._existing(request)
        with self._pinned(path, guard, pin) as root_fd, self._lock(root_fd):
            data = self._kit(root_fd)
            if request['expected_kit_id'] != data['kit_id']:
                raise SetupError('kit_changed', 'This folder contains a different kit. Its files were preserved.')
            pending_catalog = False
            try:
                catalog_ready = self._ready(root_fd)
            except SetupError as error:
                if error.code != 'catalog_recovery_required':
                    raise
                pending_catalog = True
                catalog_ready = False
            if data['state'] != 'ready' and not pending_catalog:
                raise SetupError('setup_incomplete', 'Resume the interrupted setup before repairing examples.')
            if not catalog_ready and not pending_catalog:
                raise SetupError('catalog_needs_repair', 'The search catalog could not be verified. Your files were preserved; example repair cannot reset this catalog.')
            usage = os.fstatvfs(root_fd)
            if usage.f_bavail * usage.f_frsize < RESERVE_BYTES:
                raise SetupError('insufficient_space', 'At least 256 MiB of free space is required to repair examples. No files were changed.')
            if pending_catalog:
                self._recover_catalog(path, root_fd, guard, pin)
                if not self._ready(root_fd):
                    raise SetupError('catalog_needs_repair', 'The recovered catalog could not be verified. Your documents were preserved; no reset was attempted.')
                if data['state'] != 'ready':
                    return self._result(path, volume, pin, data, False)
            from .sample_library import SampleLibrary, SampleError
            self._check(path, guard, pin)
            try:
                SampleLibrary(self.resource_root,path,guard=guard,expected_identity=pin).install(progress=self.progress)
            except SampleError as error:
                raise SetupError(error.code, str(error)) from None
            self._check(path, guard, pin)
            return self._result(path, volume, pin, data, True)

    def dispatch(self, request):
        if not isinstance(request, dict) or request.get('action') not in ('inspect','create','open','start','resume','repair_samples'):
            raise SetupError('invalid_request', 'Choose a supported setup action.')
        from .sample_library import SampleError, load_bundle
        try:
            if self.require_mount:
                verify_packaged_runtime(self.resource_root.parent)
                if request['action'] in ('create', 'resume', 'repair_samples'):
                    load_bundle(self.resource_root.parent / 'samples')
            return getattr(self, request['action'])(request)
        except SampleError as error:
            raise SetupError(error.code, str(error)) from None
        except subprocess.TimeoutExpired:
            raise SetupError('volume_unavailable', 'Drive inspection timed out. Reconnect the drive and try again.') from None
        except PermissionError:
            raise SetupError('permission_denied', 'Allow Offline Kit to read and write this folder or select another folder.') from None
        except OSError as error:
            if error.errno in (errno.ENOSPC, errno.EDQUOT):
                raise SetupError('insufficient_space', 'Free at least 256 MiB on this drive and retry setup.') from None
            if error.errno == errno.EROFS:
                raise SetupError('read_only_drive', 'This drive is read-only. Choose a writable APFS volume.') from None
            raise

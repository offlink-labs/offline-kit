"""Local, consented installation of catalog-pinned regional search indexes."""
from contextlib import ExitStack, contextmanager
from pathlib import Path
import hashlib
import json
import os
import re
import sqlite3
import stat
import threading
import uuid

from fastapi import HTTPException
from scripts.storage import directory_identity

from .map_registry import SEARCH, change_registry, read_registry

_NAME = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')
_EDITION = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
HEADROOM = 20 * 1024 * 1024


class IncompatibleIndex(HTTPException):
    def __init__(self, detail):
        super().__init__(409, detail)


def supported_schema(item, *, global_index=False):
    version = item.get('schema_version', 1)  # Early catalogs used the original layout.
    return type(version) is int and version in ((1,) if global_index else (1, 2, 3))


def require_supported_schema(item, *, global_index=False):
    if not supported_schema(item, global_index=global_index):
        raise IncompatibleIndex(f"Unsupported search index schema {item.get('schema_version')}; "
                                "use a compatible reviewed edition or update the app")


def validate_index_layout(conn, *, global_index=False):
    columns = 'id, name, lon, lat, kind, country, admin1, rank' if global_index else 'id, name, lon, lat, category, region'
    try:
        conn.execute(f'SELECT {columns} FROM places LIMIT 0')
        conn.execute("SELECT id, name FROM names WHERE names MATCH 'test' LIMIT 0")
        if global_index:
            conn.execute('SELECT place_id, name FROM aliases LIMIT 0')
    except sqlite3.DatabaseError as exc:
        raise IncompatibleIndex('Unsupported search index layout; restore a compatible reviewed edition') from exc


def validate_catalog_item(item):
    if not isinstance(item, dict) or not _NAME.fullmatch(str(item.get('region', ''))):
        raise ValueError('Invalid regional index ID')
    if not _EDITION.fullmatch(str(item.get('edition', ''))):
        raise ValueError('Invalid regional index edition')
    expected = f"maps/packages/places-index/{item['region']}/{item['edition']}/places.sqlite"
    if (item.get('path') != expected or not isinstance(item.get('bytes'), int) or
            isinstance(item['bytes'], bool) or not 0 < item['bytes'] <= 100 * 1024 * 1024):
        raise ValueError('Invalid regional index path or size')
    if not isinstance(item.get('sha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', item['sha256']):
        raise ValueError('Invalid regional index hash')


def _directory(root, identity, parts, create=False):
    stack = ExitStack()
    try:
        try:
            fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        except OSError as exc:
            raise HTTPException(503, 'SSD mount unavailable; restart service after remount') from exc
        stack.callback(os.close, fd)
        st = os.fstat(fd)
        if identity is None or directory_identity(fd) != identity:
            raise HTTPException(503, 'SSD mount changed; restart service')
        for part in parts:
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            if os.fstat(child).st_dev != identity[0]:
                os.close(child)
                raise HTTPException(409, 'Index directory left the mounted SSD')
            stack.callback(os.close, child)
            fd = child
        return stack, fd
    except FileNotFoundError as exc:
        stack.close()
        raise HTTPException(404, 'Index directory is missing') from exc
    except OSError as exc:
        stack.close()
        raise HTTPException(409, 'Index directory is unsafe or unavailable') from exc
    except Exception:
        stack.close()
        raise


class IndexLifecycle:
    def __init__(self, root, identity, open_file, catalog, updates=None):
        self.root, self.identity, self.open_file, self.catalog = root, identity, open_file, catalog
        self.updates = updates or {}
        for region, editions in self.updates.items():
            if region not in catalog:
                raise ValueError('Update region is not in the base catalog')
            for edition, item in editions.items():
                validate_catalog_item(item)
                if item['region'] != region or item['edition'] != edition or edition == catalog[region]['edition']:
                    raise ValueError('Invalid regional index update')
        self.lock = threading.RLock()

    def _item(self, region):
        item = self.catalog.get(region)
        if item is None:
            raise HTTPException(404, 'Unknown regional index')
        return item

    def active_item(self, region):
        """Resolve a trusted active pointer; malformed/crash-torn pointers use the base edition."""
        base = self._item(region)
        try:
            stack, directory = _directory(self.root, self.identity, ('maps', 'packages', 'regions'))
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
        else:
            with stack:
                records = read_registry(directory).get(SEARCH, {})
            if region in records:
                pointer = records[region]
                for candidate in (base, *self.updates.get(region, {}).values()):
                    if pointer == {'edition': candidate['edition'], 'sha256': candidate['sha256']}:
                        return candidate, None
                raise HTTPException(409, 'Unrecognized regional index registry record')
        # Pre-registry installations remain readable until explicitly migrated.
        try:
            stack, parent_fd = _directory(self.root, self.identity,
                                          ('maps', 'packages', 'places-index', region))
        except HTTPException as exc:
            if exc.status_code == 404:
                return base, None
            raise
        try:
            try:
                fd = os.open('active.json', os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent_fd)
            except FileNotFoundError:
                return base, None
            except OSError:
                return base, 'invalid_active_pointer'
            try:
                data = os.read(fd, 513)
                if len(data) > 512 or os.fstat(fd).st_dev != self.identity[0]:
                    return base, 'invalid_active_pointer'
                pointer = json.loads(data)
            except (ValueError, UnicodeError):
                return base, 'invalid_active_pointer'
            finally:
                os.close(fd)
            candidate = self.updates.get(region, {}).get(pointer.get('edition')) if isinstance(pointer, dict) else None
            if candidate is None or pointer != {'edition': candidate['edition'], 'sha256': candidate['sha256']}:
                return base, 'invalid_active_pointer'
            return candidate, None
        finally:
            stack.close()

    def _write_active(self, region, item):
        stack, directory = _directory(self.root, self.identity, ('maps', 'packages', 'regions'), create=True)
        def select(data):
            records = data.setdefault(SEARCH, {})
            if item is None:
                records.pop(region, None)
            else:
                records[region] = {'edition': item['edition'], 'sha256': item['sha256']}
        with stack:
            change_registry(directory, select)

    def install(self, region, consent, digest):
        with self.lock:
            item = self._item(region)
            result = self._install_item(item, consent, digest)
            self._write_active(region, item)
            return result

    def _verify_activation_target(self, item):
        require_supported_schema(item)
        with self.open_file(self.root, self.identity, item['path'], 'maps') as (fd, _, st):
            if st.st_size != item['bytes']:
                raise HTTPException(409, 'Installed edition has changed')
            data = bytearray()
            while len(data) < st.st_size:
                chunk = os.read(fd, min(256 * 1024, st.st_size - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
            if len(data) != st.st_size or hashlib.sha256(data).hexdigest() != item['sha256']:
                raise HTTPException(409, 'Installed edition failed verification')
        check = sqlite3.connect(':memory:')
        try:
            check.deserialize(data)
            validate_index_layout(check)
        except sqlite3.DatabaseError as exc:
            raise HTTPException(409, 'Installed edition is invalid') from exc
        finally:
            check.close()

    def migrate(self, region, consent, digest):
        """Adopt the selected legacy edition only after checking its catalog hash."""
        with self.lock:
            item, recovery = self.active_item(region)
            if recovery or consent is not True or digest != item['sha256']:
                raise HTTPException(409, 'Confirm a valid installed edition and its checksum')
            self._verify_activation_target(item)
            self._write_active(region, item)
            return {'region': region, 'edition': item['edition'], 'registered': True}

    def update(self, region, edition, consent, digest):
        self._item(region)
        item = self.updates.get(region, {}).get(edition)
        if item is None:
            raise HTTPException(404, 'Unknown reviewed index update')
        require_supported_schema(item)
        with self.lock:
            base = self.catalog[region]
            try:
                with self.open_file(self.root, self.identity, base['path'], 'maps') as (fd, _, st):
                    if st.st_size != base['bytes']:
                        raise HTTPException(409, 'Previous index is not verified')
                    observed = hashlib.sha256()
                    while chunk := os.read(fd, 256 * 1024):
                        observed.update(chunk)
                    if observed.hexdigest() != base['sha256']:
                        raise HTTPException(409, 'Previous index is not verified')
            except HTTPException as exc:
                if exc.status_code == 404:
                    raise HTTPException(409, 'Previous index is missing') from exc
                raise
            self._install_item(item, consent, digest)
            # The old edition is retained. If this step is interrupted, the
            # old pointer remains active; a retry can complete promotion.
            self._write_active(region, item)
            return {'updated': True, 'region': region, 'edition': edition,
                    'previous_edition_preserved': True, 'sha256': item['sha256']}

    def rollback(self, region, consent):
        self._item(region)
        if consent is not True:
            raise HTTPException(400, 'Explicit consent is required to roll back the regional index')
        with self.lock:
            base = self.catalog[region]
            try:
                self._verify_activation_target(base)
            except HTTPException as exc:
                if exc.status_code == 404:
                    raise HTTPException(409, 'Previous index is missing') from exc
                raise
            self._write_active(region, base)
            return {'rolled_back': True, 'region': region,
                    'edition': self.catalog[region]['edition'], 'updated_file_preserved': True}

    @contextmanager
    def _source(self, item):
        region, edition = item['region'], item['edition']
        if item.get('bundled_fixture'):
            path = Path(__file__).resolve().parents[2] / 'config/maps/fixtures' / f'{region}-{edition}.mapindex'
            with path.open('rb') as source:
                yield source.fileno(), path, os.fstat(source.fileno())
        else:
            relative = f'maps/imports/places-index/{region}/{edition}/places.sqlite'
            with self.open_file(self.root, self.identity, relative, 'maps') as opened:
                yield opened

    def _install_item(self, item, consent, digest):
        region = item['region']
        if consent is not True or digest != item['sha256']:
            raise HTTPException(400, 'Confirm installation with the previewed SHA-256')
        require_supported_schema(item)
        with self.lock:
            # The source and managed destination coexist. Leave room for a
            # complete staged copy and a small filesystem safety margin.
            try:
                free = os.statvfs(self.root)
            except OSError as exc:
                raise HTTPException(503, 'SSD storage is unavailable') from exc
            if free.f_bavail * free.f_frsize < item['bytes'] + HEADROOM:
                raise HTTPException(507, 'Insufficient free space for the staged index and safety margin')
            try:
                with self._source(item) as (source_fd, _, source_st):
                    if source_st.st_size != item['bytes']:
                        raise HTTPException(409, 'Import size differs from the reviewed index')
                    chunks = []
                    digest_now = hashlib.sha256()
                    remaining = source_st.st_size
                    while remaining:
                        chunk = os.read(source_fd, min(256 * 1024, remaining))
                        if not chunk:
                            break
                        chunks.append(chunk)
                        digest_now.update(chunk)
                        remaining -= len(chunk)
                    after = os.fstat(source_fd)
                    if (remaining or digest_now.hexdigest() != item['sha256'] or
                            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) !=
                            (source_st.st_dev, source_st.st_ino, source_st.st_size, source_st.st_mtime_ns)):
                        raise HTTPException(409, 'Import changed or failed checksum verification')
            except HTTPException as exc:
                if exc.status_code == 404:
                    raise HTTPException(404, 'Reviewed index import is missing or unsafe') from exc
                raise
            data = b''.join(chunks)
            if not data.startswith(b'SQLite format 3\x00'):
                raise HTTPException(409, 'Import is not a SQLite index')
            check = sqlite3.connect(':memory:')
            try:
                check.deserialize(data)
                if check.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise HTTPException(409, 'Import SQLite integrity check failed')
                validate_index_layout(check)
            except sqlite3.DatabaseError as exc:
                raise HTTPException(409, 'Import search schema is invalid') from exc
            finally:
                check.close()
            parts = ('maps', 'packages', 'places-index', region, item['edition'])
            stack, parent_fd = _directory(self.root, self.identity, parts, create=True)
            stage = '.' + uuid.uuid4().hex + '.part'
            try:
                fd = os.open(stage, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=parent_fd)
                try:
                    for chunk in chunks:
                        view = memoryview(chunk)
                        while view:
                            view = view[os.write(fd, view):]
                    os.fsync(fd)
                finally:
                    os.close(fd)
                verify_fd = os.open(stage, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent_fd)
                try:
                    staged = os.fstat(verify_fd)
                    staged_hash = hashlib.sha256()
                    while chunk := os.read(verify_fd, 256 * 1024):
                        staged_hash.update(chunk)
                    if staged.st_size != item['bytes'] or staged_hash.hexdigest() != item['sha256']:
                        raise HTTPException(409, 'Staged index failed verification')
                finally:
                    os.close(verify_fd)
                try:
                    existing = os.stat('places.sqlite', dir_fd=parent_fd, follow_symlinks=False)
                except FileNotFoundError:
                    existing = None
                if existing is not None and not stat.S_ISREG(existing.st_mode):
                    raise HTTPException(409, 'Installed index path is unsafe')
                os.replace(stage, 'places.sqlite', src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
                os.fsync(parent_fd)
            finally:
                try:
                    os.unlink(stage, dir_fd=parent_fd)
                except FileNotFoundError:
                    pass
                stack.close()
            return {'installed': True, 'region': region, 'edition': item['edition'], 'sha256': item['sha256'],
                    'source_preserved': True}

    def remove(self, region, consent):
        if consent is not True:
            raise HTTPException(400, 'Explicit consent is required to remove the regional index')
        with self.lock:
            base = self._item(region)
            removed = False
            # Remove known update files first. A retry can finish from the base
            # edition after an interruption, even if the active file is gone.
            for item in (*self.updates.get(region, {}).values(), base):
                parts = ('maps', 'packages', 'places-index', region, item['edition'])
                try:
                    stack, fd = _directory(self.root, self.identity, parts)
                except HTTPException as exc:
                    if exc.status_code == 404:
                        continue
                    raise
                with stack:
                    try:
                        existing = os.stat('places.sqlite', dir_fd=fd, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    if not stat.S_ISREG(existing.st_mode) or existing.st_dev != self.identity[0]:
                        raise HTTPException(409, 'Installed index path is unsafe')
                    os.unlink('places.sqlite', dir_fd=fd)
                    os.fsync(fd)
                    removed = True
            try:
                stack, fd = _directory(self.root, self.identity, ('maps', 'packages', 'places-index', region))
            except HTTPException as exc:
                if exc.status_code == 404:
                    return {'removed': False, 'region': region, 'source_preserved': True}
                raise
            with stack:
                try:
                    os.unlink('active.json', dir_fd=fd)
                    os.fsync(fd)
                except FileNotFoundError:
                    pass
            self._write_active(region, None)
            return {'removed': removed, 'region': region, 'source_preserved': True}

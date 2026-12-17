"""Bounded local operational records. No arbitrary text or remote transport."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import fcntl
import json
import platform
import re
import threading

from scripts.storage import PinnedDirectory, path_identity

MAX_EVENTS = 2000
MAX_BYTES = 512 * 1024  # Current file + atomic replacement stay below 1 MiB.
EVENTS = {
    'backend_started': ('backend', 'info'),
    'backend_stopped': ('backend', 'info'),
    'index_completed': ('index', 'info'),
    'index_failed': ('index', 'error'),
    'index_cancelled': ('index', 'info'),
}


def utc_now():
    return datetime.now(timezone.utc)


def serialize(value):
    return json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False) + '\n'


def valid_event(row):
    if not isinstance(row, dict) or set(row) not in (
            {'timestamp', 'component', 'code', 'severity'},
            {'timestamp', 'component', 'code', 'severity', 'duration_ms'}):
        return False
    if not isinstance(row['code'], str) or row['code'] not in EVENTS:
        return False
    if (row['component'], row['severity']) != EVENTS[row['code']]:
        return False
    stamp = row['timestamp']
    if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00', stamp):
        return False
    try:
        datetime.fromisoformat(stamp)
    except ValueError:
        return False
    return ('duration_ms' not in row or
            (type(row['duration_ms']) is int and 0 <= row['duration_ms'] <= 604800000))


class DiagnosticStore:
    """Best-effort, no-follow atomic file with nonblocking cross-process locking.

    Read/write failures expose only an unavailable status. Retention is resolved
    under the store lock on every operation; unknown policy fails closed.
    """

    def __init__(self, root, *, retention=lambda: 90, now=utc_now, guard=lambda: None):
        self.root, self.retention, self.now, self.guard = root, retention, now, guard
        self.identity = path_identity(root)
        self.lock = threading.Lock()

    @contextmanager
    def _directory(self):
        if not self.lock.acquire(blocking=False):
            raise BlockingIOError('Diagnostics busy')
        try:
            self.guard()
            with PinnedDirectory(self.root, 'runtime/ui/diagnostics', create=True,
                                 expected_identity=self.identity) as directory:
                with directory.open('store.lock', 'ab') as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    try:
                        # A process can stop before the atomic replacement. Never
                        # replay its staging file, including after a clear.
                        directory.unlink('events.next')
                        yield directory
                    finally:
                        fcntl.flock(lock, fcntl.LOCK_UN)
        finally:
            self.lock.release()

    def _read(self, directory):
        try:
            with directory.open('events.json', 'rb') as source:
                raw = source.read(MAX_BYTES + 1)
        except FileNotFoundError:
            return []
        if len(raw) > MAX_BYTES:
            raise ValueError('Diagnostic size limit')
        rows = json.loads(raw)
        if not isinstance(rows, list) or len(rows) > MAX_EVENTS or not all(map(valid_event, rows)):
            raise ValueError('Invalid diagnostic records')
        return rows

    def _retained(self, rows):
        days = self.retention()
        if type(days) is not int or not 1 <= days <= 3650:
            raise ValueError('Retention unavailable')
        now = self.now()
        cutoff = now - timedelta(days=days)
        return [row for row in rows if cutoff < datetime.fromisoformat(row['timestamp']) <= now]

    def _write(self, directory, rows):
        rows = rows[-MAX_EVENTS:]
        raw = serialize(rows).encode('utf-8')
        while len(raw) > MAX_BYTES:
            rows = rows[1:]
            raw = serialize(rows).encode('utf-8')
        try:
            with directory.open('events.next', 'wb') as destination:
                destination.write(raw)
                destination.flush()
            self.guard()
            directory.replace('events.next', 'events.json')
        finally:
            directory.unlink('events.next')
        return rows

    def record(self, code, *, duration_ms=None):
        if not isinstance(code, str) or code not in EVENTS:
            return False
        try:
            component, severity = EVENTS[code]
            row = dict(timestamp=self.now().isoformat(timespec='seconds'),
                       component=component, code=code, severity=severity)
            if duration_ms is not None:
                row['duration_ms'] = duration_ms
            if not valid_event(row):
                return False
            with self._directory() as directory:
                rows = self._retained(self._read(directory))
                self._write(directory, [*rows, row])
            return True
        except Exception:
            # This boundary must never expose raw exceptions or break app work.
            return False

    def snapshot(self):
        try:
            with self._directory() as directory:
                rows = self._read(directory)
                retained = self._retained(rows)
                if retained != rows:
                    retained = self._write(directory, retained)
                return {'status': 'available', 'events': retained}
        except Exception:
            return {'status': 'unavailable', 'events': []}

    def clear(self):
        try:
            with self._directory() as directory:
                self._write(directory, [])
            return True
        except Exception:
            return False


def diagnostic_snapshot(value):
    """Revalidate and copy at export, even if a caller bypasses the store."""
    unavailable = {'status': 'unavailable', 'events': []}
    if (not isinstance(value, dict) or set(value) != {'status', 'events'}
            or value['status'] != 'available'):
        return unavailable
    rows = value['events']
    if (not isinstance(rows, list) or len(rows) > MAX_EVENTS
            or not all(map(valid_event, rows))):
        return unavailable
    if len(serialize(rows).encode('utf-8')) > MAX_BYTES:
        return unavailable
    return {'status': 'available', 'events': [dict(row) for row in rows]}


def support_report(health, diagnostics, *, packaged=False):
    """Project health into a closed schema; never copy runtime/config payloads."""
    catalog = health.get('catalog_status')
    allowed = {'ready', 'catalog_empty', 'catalog_missing', 'catalog_unsafe',
               'catalog_unreadable', 'catalog_incompatible'}
    connected = health.get('drive_status') == 'connected'
    storage = {}
    for key in ('free_bytes', 'total_bytes'):
        value = health.get(key)
        storage[key.replace('_bytes', '_gb')] = (
            round(value / 1_000_000_000) if type(value) is int and 0 <= value < 10**18 else None)
    architecture = platform.machine()
    os_version = platform.mac_ver()[0]
    return {
        'schema_version': 1,
        'created_at': utc_now().isoformat(timespec='seconds'),
        'application': {'name': 'Offline Kit', 'mode': 'packaged' if packaged else 'development',
                        'build': 'not_recorded'},
        'system': {'os': 'macOS' if platform.system() == 'Darwin' else 'other',
                   'os_version': os_version if re.fullmatch(r'\d+(?:\.\d+){0,3}', os_version) else None,
                   'architecture': architecture if architecture in {'arm64', 'aarch64', 'x86_64', 'AMD64'} else 'other'},
        'workspace': {'status': 'connected' if connected else 'unavailable', **storage},
        'components': {'catalog': catalog if catalog in allowed else 'unavailable',
                       'model_service': ('not_enabled' if packaged else
                                         'available' if health.get('model_service_available') is True else 'unavailable'),
                       'selected_model': ('not_enabled' if packaged else
                                          'available' if health.get('model_available') is True else 'unavailable')},
        'diagnostics': diagnostic_snapshot(diagnostics),
    }

"""Disposable synthetic workspace recovery rehearsal; never reads a real library.

The large mode writes 20 GiB of real file data. All work stays in a newly created
TemporaryDirectory beneath --work-dir and is removed when the rehearsal ends.
A same-filesystem source rename is not a physical separate-drive restore test.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import tempfile
import time

try:
    from . import recovery
except ImportError:
    import recovery

SMALL_DOCUMENTS = 100
SMALL_ASSET_BYTES = 1024**2
LARGE_DOCUMENTS = 10000
LARGE_ASSET_BYTES = 20 * 1024**3
RESERVE_BYTES = 256 * 1024**2


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def file_inventory(root, names):
    return {name:{'bytes':(root / name).stat().st_size, 'sha256':digest(root / name)}
            for name in names}


def inventory_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def footprint(root):
    files = [path for path in root.rglob('*') if path.is_file()]
    return {'files':len(files), 'logical_bytes':sum(p.stat().st_size for p in files),
            'allocated_bytes':sum(p.stat().st_blocks * 512 for p in files)}


def fixture(root, documents, asset_bytes):
    for name in ('knowledge/docs', 'models', 'config', 'index', 'runtime/ui', 'projects'):
        (root / name).mkdir(parents=True)
    (root / 'config/settings.json').write_text('{"fixture":true,"offline":true}\n')
    (root / 'projects/fixture.txt').write_text('Synthetic project preserved by recovery.\n')
    with closing(sqlite3.connect(root / 'index/catalog.sqlite')) as con, con:
        con.execute('CREATE VIRTUAL TABLE fixture_search USING fts5(path, content)')
        for number in range(documents):
            name = f'knowledge/docs/fixture-{number:05d}.txt'
            content = f'Synthetic offline recovery document {number}. amber compass marker{number:05d}.\n'
            (root / name).write_text(content)
            con.execute('INSERT INTO fixture_search VALUES(?,?)', (name, content))
    with closing(sqlite3.connect(root / 'runtime/ui/state.sqlite')) as con, con:
        con.execute('CREATE TABLE settings (retention_days INTEGER, auto_save INTEGER)')
        con.execute('INSERT INTO settings VALUES(30,0)')
        con.execute('CREATE TABLE fixture_private (kind TEXT, value TEXT)')
        con.executemany('INSERT INTO fixture_private VALUES(?,?)',
                        [('chat','synthetic saved answer'), ('playlist','synthetic road list')])
        con.execute('PRAGMA user_version=1')
    # Write every byte; no truncate, sparse seek, clone or external assets.
    with (root / 'models/synthetic-asset.bin').open('xb') as stream:
        remaining, block = asset_bytes, 0
        while remaining:
            count = min(1024**2, remaining)
            stream.write(hashlib.shake_256(f'offline-recovery-fixture-{block}'.encode()).digest(count))
            remaining -= count
            block += 1
        stream.flush()
        os.fsync(stream.fileno())


def query_checks(root, documents):
    with closing(sqlite3.connect(f'{(root / "index/catalog.sqlite").as_uri()}?mode=ro', uri=True)) as con:
        count = con.execute('SELECT COUNT(*) FROM fixture_search').fetchone()[0]
        hits = con.execute('SELECT path FROM fixture_search WHERE fixture_search MATCH ?',
                           (f'marker{documents-1:05d}',)).fetchall()
        if count != documents or hits != [(f'knowledge/docs/fixture-{documents-1:05d}.txt',)]:
            raise AssertionError('Restored fixture search differs')
    with closing(sqlite3.connect(f'{(root / "runtime/ui/state.sqlite").as_uri()}?mode=ro', uri=True)) as con:
        settings = con.execute('SELECT * FROM settings').fetchall()
        private = con.execute('SELECT * FROM fixture_private ORDER BY kind').fetchall()
        if settings != [(30, 0)] or private != [('chat','synthetic saved answer'), ('playlist','synthetic road list')]:
            raise AssertionError('Restored fixture settings or private records differ')
    return {'sqlite_search':True, 'settings':True, 'private_rows':True,
            'note':'Synthetic SQLite schemas; this does not qualify application migrations or model inference.'}


def rejection_checks(backup, base, name):
    target = base / 'rejected-restore'
    target.mkdir()
    identity = target.stat().st_ino
    sentinel = base / 'unrelated-fixture.txt'
    sentinel.write_bytes(b'preserve unrelated fixture')
    path = backup / name
    original = path.read_bytes()
    outcomes = {}
    for failure in ('tampered', 'missing'):
        if failure == 'tampered':
            path.write_bytes(b'tampered synthetic backup entry')
        else:
            path.unlink()
        try:
            try:
                recovery.restore(backup, target, recovery.MountGuard(base, require_mount=False),
                                 acknowledge_private_data=True)
            except (recovery.RecoveryError, OSError):
                if list(target.iterdir()) or target.stat().st_ino != identity:
                    raise AssertionError('Rejected restore changed its target')
                if sentinel.read_bytes() != b'preserve unrelated fixture':
                    raise AssertionError('Rejected restore changed unrelated data')
                if any(base.glob('.offline-kit-restore-*')):
                    raise AssertionError('Rejected restore left staging files')
                outcomes[failure] = True
            else:
                raise AssertionError('Invalid backup was accepted')
        finally:
            path.write_bytes(original)
    return outcomes


def rehearse(work_dir, *, documents=SMALL_DOCUMENTS, asset_bytes=SMALL_ASSET_BYTES):
    if type(documents) is not int or not 1 <= documents <= LARGE_DOCUMENTS:
        raise ValueError('Document count is outside fixture bounds')
    if type(asset_bytes) is not int or not 1 <= asset_bytes <= LARGE_ASSET_BYTES:
        raise ValueError('Asset size is outside fixture bounds')
    work_dir = Path(work_dir).resolve(strict=True)
    if not work_dir.is_dir():
        raise ValueError('Choose an existing work directory')
    required = 3 * (asset_bytes + documents * 4096) + RESERVE_BYTES
    free = shutil.disk_usage(work_dir).free
    if free < required:
        raise ValueError(f'Fixture needs at least {required} available bytes; no fixture was created')
    started = time.monotonic()
    timings = {}
    with tempfile.TemporaryDirectory(prefix='offline-recovery-rehearsal-', dir=work_dir) as temporary:
        base = Path(temporary).resolve()
        source, backup, output = base / 'source', base / 'backup', base / 'restored'
        phase = time.monotonic()
        fixture(source, documents, asset_bytes)
        timings['fixture_seconds'] = time.monotonic() - phase
        asset_allocated = (source / 'models/synthetic-asset.bin').stat().st_blocks * 512
        if asset_allocated < asset_bytes:
            raise AssertionError('Synthetic asset is not fully allocated on this filesystem')
        plan = recovery.plan(source, scope='workspace')
        before = file_inventory(source, plan['files'])
        source_size = footprint(source)
        phase = time.monotonic()
        count = recovery.create(source, backup, recovery.MountGuard(source, require_mount=False), scope='workspace')
        timings['backup_seconds'] = time.monotonic() - phase
        backup_size = footprint(backup)
        manifest_digest = digest(backup / 'manifest.json')
        copied = file_inventory(backup, plan['files'])
        if before != copied:
            raise AssertionError('Backup bytes differ from synthetic inputs')
        source.rename(base / 'source-unavailable')
        if source.exists():
            raise AssertionError('Original source remains at its restore-time path')
        phase = time.monotonic()
        restored = recovery.restore(backup, output, recovery.MountGuard(base, require_mount=False),
                                    acknowledge_private_data=True)
        timings['restore_seconds'] = time.monotonic() - phase
        phase = time.monotonic()
        after = file_inventory(output, plan['files'])
        if before != after or count != restored or count != len(plan['files']):
            raise AssertionError('Restored files differ from synthetic inputs')
        checks = query_checks(output, documents)
        timings['verify_output_seconds'] = time.monotonic() - phase
        output_size = footprint(output)
        phase = time.monotonic()
        failures = rejection_checks(backup, base, 'config/settings.json')
        timings['rejection_seconds'] = time.monotonic() - phase
        report = {'schema_version':1, 'result':'passed', 'synthetic_only':True,
            'physical_separate_drive_acceptance':False, 'source_path_unavailable_during_restore':True,
            'recorded_at':datetime.now(timezone.utc).isoformat(), 'python':platform.python_version(),
            'documents':documents, 'asset_bytes':asset_bytes, 'asset_allocated_bytes':asset_allocated,
            'asset_nonsparse':True, 'capacity_required_bytes':required,
            'capacity_available_bytes':free, 'backup_estimate_bytes':plan['bytes'],
            'source':source_size, 'backup':backup_size, 'output':output_size,
            'observed_three_copy_logical_bytes':sum(size['logical_bytes'] for size in (source_size,backup_size,output_size)),
            'observed_three_copy_allocated_bytes':sum(size['allocated_bytes'] for size in (source_size,backup_size,output_size)),
            'inventory_sha256':{'input':inventory_digest(before), 'backup':inventory_digest(copied),
                                'output':inventory_digest(after)}, 'backup_manifest_sha256':manifest_digest,
            'checks':checks, 'rejected_backups':failures, 'elapsed':timings,
            'code_sha256':{'rehearsal':digest(Path(__file__)), 'recovery':digest(Path(recovery.__file__))}}
    report['elapsed']['total_seconds'] = time.monotonic() - started
    report['fixture_removed'] = True
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-dir', type=Path, default=Path(tempfile.gettempdir()))
    parser.add_argument('--large', action='store_true', help='Write 10000 documents and 20 GiB of synthetic asset bytes')
    args = parser.parse_args()
    print(json.dumps(rehearse(args.work_dir,
        documents=LARGE_DOCUMENTS if args.large else SMALL_DOCUMENTS,
        asset_bytes=LARGE_ASSET_BYTES if args.large else SMALL_ASSET_BYTES), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()

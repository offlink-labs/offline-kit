"""Read-only MAP-14 baseline for five pinned M4 source/derived pairs."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import platform
import sqlite3
import stat
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CENTERS = {
    'us-georgia': (-84.388, 33.749),
    'us-new-york-city': (-73.985, 40.758),
    'uk-london': (-0.128, 51.507),
    'es-valencia': (-0.376, 39.470),
    'pt-lisbon': (-9.139, 38.722),
}
LAYERS = ('points', 'lines', 'multipolygons')
LIMIT = 32
RADIUS = .01
REPEATS = 5


def probe(fd, center):
    """Require real R-trees, structural consistency and bounded feature lookups."""
    x, y = center
    box = (x-RADIUS, x+RADIUS, y-RADIUS, y+RADIUS)
    samples = {}
    with closing(sqlite3.connect(f'file:/dev/fd/{fd}?mode=ro&immutable=1', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA cache_size=-4096')
        db.execute('PRAGMA mmap_size=0')
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1048576)
        for table in LAYERS:
            deadline = time.monotonic() + 45
            db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            layer = db.execute('SELECT column_name,srs_id FROM gpkg_geometry_columns WHERE table_name=?',
                               (table,)).fetchone()
            if layer != ('geom', 4326):
                raise ValueError(f'{table}: missing WGS84 geometry')
            index = f'rtree_{table}_geom'
            row = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (index,)).fetchone()
            if not row or 'using rtree' not in ' '.join(row[0].lower().split()):
                raise ValueError(f'{table}: missing R-tree')
            if db.execute('SELECT rtreecheck(?)', (index,)).fetchone() != ('ok',):
                raise ValueError(f'{table}: corrupt R-tree')
            query = f'''SELECT r.id, p.fid, substr(p.geom,1,2)
                        FROM {index} r LEFT JOIN {table} p ON p.fid=r.id
                        WHERE r.maxx>=? AND r.minx<=? AND r.maxy>=? AND r.miny<=?
                        LIMIT {LIMIT}'''
            plan = db.execute('EXPLAIN QUERY PLAN '+query, box).fetchall()
            if not any('VIRTUAL TABLE INDEX' in step[-1] for step in plan):
                raise ValueError(f'{table}: missing indexed query plan')
            latencies = []
            for _ in range(REPEATS):
                deadline = time.monotonic() + 2
                start = time.perf_counter_ns()
                rows = db.execute(query, box).fetchall()
                latencies.append((time.perf_counter_ns()-start)/1e6)
                if not rows or any(fid != ident or magic != b'GP' for ident, fid, magic in rows):
                    raise ValueError(f'{table}: empty sample, orphaned index or invalid geometry prefix')
            samples[table] = {'rtreecheck': 'ok', 'sample_count': len(rows),
                              'query_ms': [round(ms, 3) for ms in latencies]}
    return samples


def inspect(root, relative, digest, center=None):
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts or path.parts[:1] != ('maps',):
        raise ValueError('unsafe registry path')
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
    directory = os.open(root, flags)
    try:
        device = os.fstat(directory).st_dev
        for component in path.parts[:-1]:
            child = os.open(component, flags, dir_fd=directory)
            os.close(directory)
            directory = child
            if os.fstat(directory).st_dev != device:
                raise ValueError('unexpected volume')
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            before = os.fstat(fd)
            if before.st_dev != device or not stat.S_ISREG(before.st_mode):
                raise ValueError('unexpected file type or volume')
            h = hashlib.sha256()
            offset = 0
            while offset < before.st_size:
                block = os.pread(fd, min(1024 * 1024, before.st_size-offset), offset)
                if not block:
                    raise ValueError('short read')
                h.update(block)
                offset += len(block)
            if h.hexdigest() != digest:
                raise ValueError('SHA-256 mismatch')
            result = {'bytes': before.st_size, 'sha256': digest}
            if center is not None:
                result['indexed_samples'] = probe(fd, center)
            after = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
            if (not os.path.samestat(before, after) or before.st_size != after.st_size
                    or before.st_ctime_ns != after.st_ctime_ns or before.st_mtime_ns != after.st_mtime_ns):
                raise ValueError('file changed during read')
            return result
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def benchmark(root, regions):
    results = []
    for key, center in CENTERS.items():
        matches = [r for r in regions if r['id'] == key]
        row = {'id': key, 'center_lon_lat': list(center), 'errors': []}
        results.append(row)
        if len(matches) != 1:
            row['errors'].append('missing or ambiguous configured region')
            continue
        item = matches[0]
        row.update(edition=item['source_edition'], retrieved_at=item['retrieved_at'])
        for kind, prefix in [('osm_pbf', 'raw'), ('geopackage', 'derived')]:
            try:
                row[kind] = inspect(root, item[prefix+'_path'], item[prefix+'_sha256'],
                                    center if prefix == 'derived' else None)
            except (OSError, sqlite3.Error, ValueError) as exc:
                reason = exc.strerror if isinstance(exc, OSError) else str(exc)
                row['errors'].append(f'{kind}: {reason}')
        if not row['errors']:
            row['retained_file_bytes'] = row['osm_pbf']['bytes'] + row['geopackage']['bytes']
    passed = all(not row['errors'] for row in results)
    totals = None
    if passed:
        totals = {key: sum(row[key]['bytes'] for row in results) for key in ('osm_pbf','geopackage')}
        totals['retained_file_bytes'] = sum(totals.values())
    return {'schema_version': 1, 'benchmark': 'MAP-14 M4 baseline', 'baseline_passed': passed,
            'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'host': {'system': platform.system(), 'architecture': platform.machine(),
                     'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version},
            'method': {'radius_degrees': RADIUS, 'row_limit_per_layer': LIMIT, 'runs_per_layer': REPEATS,
                       'query': 'R-tree intersection and feature ID plus geometry prefix, after hash and index checks'},
            'scope': 'Logical bytes of retained PBF and derived GeoPackage only. No equivalent regional PMTiles comparison or release approval.',
            'unmeasured': ['network transfer', 'conversion and peak disk', 'render and pan', 'region switch',
                           'search p95', 'memory and swap', 'M1 acceptance', 'PMTiles savings'],
            'regions': results, 'totals': totals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path, help='Workspace containing maps/raw and maps/derived')
    args = parser.parse_args()
    regions = json.loads((ROOT/'config/map-regions.json').read_text())['regions']
    report = benchmark(args.root, regions)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['baseline_passed'] else 1


if __name__ == '__main__':
    sys.exit(main())

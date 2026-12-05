"""Bounded, read-only rendering of registered WGS84 OSM GeoPackages."""
from contextlib import closing, contextmanager
import json
import hashlib
import math
import os
from pathlib import Path
import sqlite3
import stat
import struct
import threading
import time
import uuid

from fastapi import HTTPException, Query, Request
from starlette.responses import JSONResponse
from .atlanta_tiles import PROFILES, read_tiles

CENTERS = {'us-georgia': [-84.388, 33.749], 'us-new-york-city': [-73.985, 40.748],
           'uk-london': [-0.128, 51.507], 'es-valencia': [-0.377, 39.470],
           'pt-lisbon': [-9.139, 38.722]}
LAYERS = {'lines': ('highway', 'waterway', 'railway'),
          'multipolygons': ('building', 'natural', 'landuse'),
          'points': ('place', 'highway', 'barrier')}
MAX_VERTICES = 60000
LAYER_LIMITS = {'lines': 2000, 'multipolygons': 1500, 'points': 500}
LAYER_FILTERS = {
    'lines': '(p.highway IS NOT NULL OR p.waterway IS NOT NULL OR p.railway IS NOT NULL)',
    'multipolygons': '(p.building IS NOT NULL OR p.natural IS NOT NULL OR p.landuse IS NOT NULL)',
    'points': 'p.name IS NOT NULL',
}


def timed_rows(connection, sql, params, timings):
    """Time SQLite stepping without buffering rows or retaining geometries."""
    started = time.perf_counter()
    cursor = connection.execute(sql, params)
    timings['sql'] += (time.perf_counter() - started) * 1000
    while True:
        started = time.perf_counter()
        row = cursor.fetchone()
        timings['sql'] += (time.perf_counter() - started) * 1000
        if row is None:
            break
        yield row


def feature_response(payload, timings):
    started = time.perf_counter()
    response = JSONResponse(payload)
    timings['encode'] = (time.perf_counter() - started) * 1000
    response.headers['Server-Timing'] = ', '.join(f'{key};dur={value:.3f}' for key, value in timings.items())
    return response


def geometry(blob):
    """Decode bounded 2D WKB only; reject extensions and malformed geometries."""
    if not isinstance(blob, bytes) or len(blob) < 13 or len(blob) > 262144:
        raise ValueError('Invalid geometry size')
    if blob[:3] != b'GP\x00' or blob[3] & 0xf0:
        raise ValueError('Unsupported GeoPackage geometry')
    envelope = (blob[3] >> 1) & 7
    if envelope > 4 or struct.unpack_from('<i' if blob[3] & 1 else '>i', blob, 4)[0] != 4326:
        raise ValueError('Expected WGS84 geometry')
    offset = 8 + (0, 32, 48, 48, 64)[envelope]
    vertices = 0

    def unpack(fmt):
        nonlocal offset
        size = struct.calcsize(fmt)
        if offset + size > len(blob):
            raise ValueError('Truncated geometry')
        value = struct.unpack_from(fmt, blob, offset)
        offset += size
        return value

    def parse(depth=0):
        nonlocal vertices
        if depth > 8:
            raise ValueError('Geometry nesting limit')
        order, = unpack('B')
        if order not in (0, 1):
            raise ValueError('Invalid byte order')
        endian = '<' if order else '>'
        kind, = unpack(endian + 'I')

        def count():
            n, = unpack(endian + 'I')
            if n > 10000:
                raise ValueError('Geometry component limit')
            return n

        def point():
            nonlocal vertices
            vertices += 1
            if vertices > 10000:
                raise ValueError('Geometry vertex limit')
            x, y = unpack(endian + 'dd')
            if not math.isfinite(x) or not math.isfinite(y) or not -180 <= x <= 180 or not -90 <= y <= 90:
                raise ValueError('Invalid coordinate')
            return [x, y]

        if kind == 1:
            return {'type': 'Point', 'coordinates': point()}
        if kind == 2:
            coordinates = [point() for _ in range(count())]
            if len(coordinates) < 2:
                raise ValueError('Invalid line')
            return {'type': 'LineString', 'coordinates': coordinates}
        if kind == 3:
            rings = [[point() for _ in range(count())] for _ in range(count())]
            if not rings or any(len(r) < 4 or r[0] != r[-1] for r in rings):
                raise ValueError('Invalid polygon')
            return {'type': 'Polygon', 'coordinates': rings}
        types = {4: ('MultiPoint', 'Point'), 5: ('MultiLineString', 'LineString'), 6: ('MultiPolygon', 'Polygon')}
        if kind not in types:
            raise ValueError('Unsupported geometry type')
        name, child_type = types[kind]
        children = [parse(depth + 1) for _ in range(count())]
        if any(child['type'] != child_type for child in children):
            raise ValueError('Invalid multi geometry')
        return {'type': name, 'coordinates': [child['coordinates'] for child in children]}

    result = parse()
    if offset != len(blob):
        raise ValueError('Unexpected trailing geometry data')
    return result, vertices


def register_regional_maps(app, root, identity, open_file, require_write=None):
    config = json.loads((Path(__file__).resolve().parents[2] / 'config/map-regions.json').read_text())
    regions = {region['id']: region for region in config['regions']}
    slots = threading.BoundedSemaphore(1)

    def gpkg_installs():
        """Read the small registry of explicitly installed legacy GeoPackages."""
        directory = root / 'maps/packages/geopackages'
        for path in (root / 'maps', root / 'maps/packages', directory):
            if path.is_symlink():
                raise HTTPException(409, 'GeoPackage install registry is unsafe')
            if not path.exists():
                return {}
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            registry_fd = os.open('registry.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                  dir_fd=directory_fd)
        except FileNotFoundError:
            os.close(directory_fd)
            return {}
        except OSError as exc:
            os.close(directory_fd)
            raise HTTPException(409, 'GeoPackage install registry is unsafe') from exc
        try:
            with os.fdopen(registry_fd, 'r', encoding='utf-8') as stream:
                registry_stat = os.fstat(stream.fileno())
                if not stat.S_ISREG(registry_stat.st_mode) or registry_stat.st_size > 64 * 1024:
                    raise HTTPException(409, 'GeoPackage install registry is unsafe')
                value = json.load(stream)
            if not isinstance(value, dict):
                raise ValueError('registry must be an object')
            return value
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            raise HTTPException(409, 'GeoPackage install registry is corrupt') from exc
        finally:
            os.close(directory_fd)

    def update_gpkg_registry(region_id, record):
        from .map_registry import change_registry
        directory_path = root / 'maps/packages/geopackages'
        for path in (root / 'maps', root / 'maps/packages', directory_path):
            if path.exists() and path.is_symlink():
                raise HTTPException(409, 'GeoPackage install path is unsafe')
            path.mkdir(exist_ok=True)
        directory = os.open(directory_path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            def edit(registry):
                if registry.get(region_id) != record:
                    registry[region_id] = record
            change_registry(directory, edit)
        finally:
            os.close(directory)

    @app.get('/api/maps/geopackages')
    def geopackage_list():
        installed = gpkg_installs()
        results = []
        for region in regions.values():
            try:
                with open_file(root, identity, region['derived_path'], 'maps') as (fd, _, before):
                    size = before.st_size
                    fingerprint = [before.st_dev, before.st_ino, before.st_size,
                                   before.st_mtime_ns, before.st_ctime_ns]
                    prior = installed.get(region['id'])
                    is_installed = (isinstance(prior, dict) and prior.get('sha256') == region['derived_sha256']
                                    and prior.get('fingerprint') == fingerprint)
                    state = 'installed' if is_installed else 'downloaded'
            except (OSError, KeyError, HTTPException):
                size, fingerprint, state = 0, None, 'missing'
            results.append({'id': region['id'], 'name': region['name'], 'edition': region['source_edition'],
                            'path': region['derived_path'], 'bytes': size, 'sha256': region['derived_sha256'],
                            'license': region['license'], 'attribution': region.get('attribution', config.get('attribution','')),
                            'source_page': region['source_page'], 'source_snapshot_date': region.get('retrieved_at'),
                            'state': state, 'installed': state == 'installed'})
        return {'geopackages': results}

    @app.post('/api/maps/geopackages/{region_id}/install')
    def geopackage_install(region_id: str, body: dict, request: Request):
        if require_write is None:
            raise HTTPException(503, 'Map install confirmation is not configured')
        require_write(request)
        if body.get('consent') is not True:
            raise HTTPException(400, 'Explicit user consent is required before GeoPackage installation')
        region = regions.get(region_id)
        if region is None:
            raise HTTPException(404, 'Unknown local GeoPackage')
        if body.get('sha256') != region.get('derived_sha256'):
            raise HTTPException(409, 'GeoPackage identity changed; refresh the list before installation')
        digest = hashlib.sha256()
        with open_file(root, identity, region['derived_path'], 'maps') as (fd, _, before):
            if not stat.S_ISREG(before.st_mode) or before.st_size < 8:
                raise HTTPException(409, 'GeoPackage file is unavailable or invalid')
            offset = 0
            while offset < before.st_size:
                chunk = os.pread(fd, min(1024 * 1024, before.st_size - offset), offset)
                if not chunk:
                    raise HTTPException(409, 'GeoPackage changed during verification')
                digest.update(chunk)
                offset += len(chunk)
            after = os.fstat(fd)
            signature = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
            if signature(before) != signature(after) or digest.hexdigest() != region['derived_sha256']:
                raise HTTPException(409, 'GeoPackage failed its configured SHA-256 check')
            try:
                with closing(sqlite3.connect(f'file:/dev/fd/{fd}?mode=ro&immutable=1', uri=True)) as connection:
                    connection.execute('PRAGMA query_only=ON')
                    connection.execute('PRAGMA trusted_schema=OFF')
                    connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1048576)
                    for table in LAYERS:
                        geometry_column = connection.execute('SELECT column_name,srs_id FROM gpkg_geometry_columns WHERE table_name=?', (table,)).fetchone()
                        if geometry_column != ('geom', 4326) or connection.execute('SELECT type FROM sqlite_master WHERE name=?', (table,)).fetchone() != ('table',):
                            raise ValueError('Unsupported GeoPackage layer')
                    bounds = connection.execute("SELECT min(min_x),min(min_y),max(max_x),max(max_y) FROM gpkg_contents WHERE table_name IN ('points','lines','multipolygons')").fetchone()
                    if any(value is None or not math.isfinite(value) for value in bounds):
                        raise ValueError('GeoPackage bounds are missing')
            except (sqlite3.Error, ValueError) as exc:
                raise HTTPException(409, 'GeoPackage schema or WGS84 layers are not supported') from exc
            if signature(before) != signature(os.fstat(fd)):
                raise HTTPException(409, 'GeoPackage changed while it was being installed')
            record = {'name': region['name'], 'edition': region['source_edition'],
                      'path': region['derived_path'], 'bytes': before.st_size,
                      'sha256': region['derived_sha256'],
                      'fingerprint': [before.st_dev, before.st_ino, before.st_size,
                                      before.st_mtime_ns, before.st_ctime_ns]}
        update_gpkg_registry(region_id, record)
        return {'id': region_id, 'state': 'installed', 'installed': True,
                'bytes': record['bytes'], 'path': record['path']}

    @contextmanager
    def database(region_id):
        region = regions.get(region_id)
        if region is None:
            raise HTTPException(404, 'Unknown map region')
        if not slots.acquire(timeout=1):
            raise HTTPException(503, 'Regional map is busy; retry shortly')
        try:
            with open_file(root, identity, region['derived_path'], 'maps') as (fd, _, before):
                # SQLite opens the already validated file descriptor, never a client path.
                with closing(sqlite3.connect(f'file:/dev/fd/{fd}?mode=ro&immutable=1', uri=True)) as connection:
                    connection.execute('PRAGMA query_only=ON')
                    connection.execute('PRAGMA trusted_schema=OFF')
                    connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1048576)
                    deadline = time.monotonic() + 2
                    connection.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
                    for table in LAYERS:
                        record = connection.execute('SELECT column_name,srs_id FROM gpkg_geometry_columns WHERE table_name=?', (table,)).fetchone()
                        if record != ('geom', 4326):
                            raise ValueError('Unsupported map schema')
                        if connection.execute("SELECT type FROM sqlite_master WHERE name=?", (table,)).fetchone() != ('table',):
                            raise ValueError('Expected feature table')
                    yield connection, region
                after = os.fstat(fd)
                if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                    raise HTTPException(409, 'Regional map changed; retry')
                with open_file(root, identity, region['derived_path'], 'maps') as (_, _, current):
                    if (current.st_dev, current.st_ino) != (before.st_dev, before.st_ino):
                        raise HTTPException(409, 'Regional map replaced; retry')
        except (sqlite3.Error, ValueError, OSError) as exc:
            raise HTTPException(409, 'Regional GeoPackage unavailable or unsupported; restore the registered conversion') from exc
        finally:
            slots.release()

    @app.get('/api/maps/regions/{region_id}')
    def region_info(region_id: str):
        with database(region_id) as (connection, region):
            bounds = connection.execute("SELECT min(min_x),min(min_y),max(max_x),max(max_y) FROM gpkg_contents WHERE table_name IN ('points','lines','multipolygons')").fetchone()
            if any(v is None or not math.isfinite(v) for v in bounds):
                raise ValueError('Invalid bounds')
            return {'id': region_id, 'name': region['name'], 'bounds': bounds,
                    'center': CENTERS.get(region_id, [(bounds[0]+bounds[2])/2, (bounds[1]+bounds[3])/2]),
                    'source_edition': region['source_edition'], 'license': region['license'],
                    'overview_tiles': region_id in PROFILES and (root / PROFILES[region_id][0]).is_file()}

    @app.get('/api/maps/regions/{region_id}/features')
    def features(region_id: str, west: float = Query(..., ge=-180, le=180),
                 south: float = Query(..., ge=-90, le=90), east: float = Query(..., ge=-180, le=180),
                 north: float = Query(..., ge=-90, le=90),
                 zoom: float = Query(18, ge=8, le=18), prepared: bool = True, previous: str | None = None):
        started = time.perf_counter()
        if not all(math.isfinite(v) for v in (west, south, east, north)) or west >= east or south >= north:
            raise HTTPException(422, 'Invalid map bounds')
        if zoom < 14 or (prepared and region_id in PROFILES and (root / PROFILES[region_id][0]).is_file()):
            if region_id not in PROFILES or region_id not in regions:
                raise HTTPException(422, 'Wider regional tiles are not installed')
            if not slots.acquire(timeout=1):
                raise HTTPException(503, 'Regional map is busy; retry shortly')
            try:
                with open_file(root, identity, PROFILES[region_id][0], 'maps') as (fd, _, cache_stat):
                    with closing(sqlite3.connect(f'file:/dev/fd/{fd}?mode=ro&immutable=1',uri=True)) as cache:
                        cache.execute('PRAGMA query_only=ON');cache.execute('PRAGMA trusted_schema=OFF')
                        cache.execute('PRAGMA cache_size=-2048');cache.execute('PRAGMA mmap_size=0')
                        cache.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,1048576)
                        deadline=time.monotonic()+2
                        cache.set_progress_handler(lambda:int(time.monotonic()>deadline),1000)
                        meta=json.loads(cache.execute('SELECT data FROM metadata').fetchone()[0])
                        with open_file(root, identity, regions[region_id]['derived_path'], 'maps') as (_, _, current):
                            if (current.st_size,current.st_mtime_ns)!=(meta['bytes'],meta['mtime_ns']):
                                raise ValueError('Overview tiles need rebuilding after source change')
                        if tuple(meta['coverage']) != PROFILES[region_id][1]:
                            raise ValueError('Overview coverage mismatch')
                        cw,cs,ce,cn=PROFILES[region_id][1]
                        if zoom < 14 or (14 in meta.get('levels',[]) and cw<=west<east<=ce and cs<=south<north<=cn):
                            # Schema 2's builder emits minzoom 8/10/12 only.
                            # Reuse within those bands; unknown schemas retain exact zoom.
                            payload = read_tiles(cache,(west,south,east,north),zoom,PROFILES[region_id][1],
                                                 previous, (cache_stat.st_ino, cache_stat.st_size, cache_stat.st_mtime_ns),
                                                 max(z for z in (8,10,12) if z<=zoom) if meta.get('schema')==2 else None)
                            payload['serverMs'] = (time.perf_counter()-started)*1000
                            return feature_response(payload, {'prepared': payload['serverMs']})
            except (sqlite3.Error, ValueError, OSError, KeyError, TypeError) as exc:
                if zoom < 14:
                    raise HTTPException(409, 'Regional overview tiles unavailable; rebuild the local cache') from exc
            finally:
                slots.release()
        if east-west > .5 or north-south > .5:
            raise HTTPException(422, 'Zoom in to load regional detail')
        result, vertices, limited = [], 0, False
        timings = {'sql': 0.0, 'geometry': 0.0}
        with database(region_id) as (connection, _):
            midx, midy = (west+east)/2, (south+north)/2
            cells = [(west, midx, south, midy), (midx, east, south, midy),
                     (west, midx, midy, north), (midx, east, midy, north)]
            priorities = {
                'lines': "(p.waterway IS NOT NULL OR p.highway IN ('motorway','trunk','primary','secondary','tertiary'))",
                'multipolygons': '(p.natural IS NOT NULL OR p.landuse IS NOT NULL)',
                'points': 'p.place IS NOT NULL',
            }
            for table, fields in LAYERS.items():
                limit = LAYER_LIMITS[table]
                if table == 'points' and zoom < 16:
                    limit = 128
                visible = LAYER_FILTERS[table]
                if table == 'multipolygons' and zoom < 16:
                    visible = priorities[table]
                if table == 'points' and zoom < 15:
                    visible = priorities[table]
                # Assign each intersecting feature to one cell by its clipped bbox
                # midpoint. No full-viewport sort or unbounded candidate collection.
                for left, right, bottom, top in cells:
                    cell_vertices, cell_count = 0, 0
                    cell_limit = limit // 4
                    # Clamping a midpoint to the viewport cannot change which
                    # side of its interior midpoint owns it. Keep the R-tree
                    # intersection and traversal order, but avoid twelve scalar
                    # min/max calls per candidate row.
                    ownership = f"(r.minx+r.maxx)/2 {'<' if left == west else '>='} ? AND (r.miny+r.maxy)/2 {'<' if bottom == south else '>='} ?"
                    params = (left, right, bottom, top, midx, midy)
                    for preferred in ((True,) if visible == priorities[table] else (True, False)):
                        remaining = cell_limit-cell_count
                        if remaining <= 0 or cell_vertices >= 5000:
                            limited = True
                            break
                        priority = priorities[table]
                        predicate = f'coalesce({priority},0) {"!=" if preferred else "="} 0'
                        sql = f'''SELECT p.fid, CASE WHEN length(p.geom)<=262144 THEN p.geom END,
                            substr(p.name,1,160), {', '.join('substr(p.'+f+',1,80)' for f in fields)}
                            FROM rtree_{table}_geom r CROSS JOIN {table} p ON p.fid=r.id
                            WHERE r.maxx>=? AND r.minx<=? AND r.maxy>=? AND r.miny<=?
                            AND {ownership} AND {visible} AND {predicate} LIMIT {remaining+1}'''
                        for index, row in enumerate(timed_rows(connection, sql, params, timings)):
                            if index == remaining:
                                limited = True
                                break
                            decode_started = time.perf_counter()
                            try:
                                shape, count = geometry(row[1])
                            except ValueError:
                                limited = True
                                continue
                            finally:
                                timings['geometry'] += (time.perf_counter() - decode_started) * 1000
                            if vertices+count > MAX_VERTICES or cell_vertices+count > 5000:
                                limited = True
                                continue
                            vertices += count
                            cell_vertices += count
                            cell_count += 1
                            properties = dict(zip(fields, row[3:]))
                            properties.update(name=row[2] or '', layer=table)
                            result.append({'type': 'Feature', 'id': f'{table}-{row[0]}', 'geometry': shape, 'properties': properties})
        return feature_response({'type': 'FeatureCollection', 'features': result, 'limited': limited, 'serverMs': (time.perf_counter()-started)*1000}, timings)

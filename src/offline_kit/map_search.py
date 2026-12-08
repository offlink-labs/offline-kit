"""Bounded, offline MAP-05 country/city search over a pinned SQLite index."""
import hashlib
import json
import os
import re
import sqlite3
import threading
import unicodedata
from datetime import date
from pathlib import Path

from fastapi import Depends, HTTPException, Request

from .map_index_lifecycle import (
    IncompatibleIndex, IndexLifecycle, require_supported_schema, supported_schema,
    validate_catalog_item, validate_index_layout,
)

MAX_INDEX_BYTES = 25 * 1024 * 1024

# Product-selected defaults for unqualified names in the Natural Earth gazetteer.
PREFERRED_CITY_BY_NAME = {
    'london': 'city:1159151577', 'sydney': 'city:1159151623', 'valencia': 'city:1159150791',
}

# Reviewed regional destinations must still match the query in the active index.
PREFERRED_REGIONAL_PLACE = {
    ('pt-lisbon', 'oriente'): 'pt-lisbon:point:6297158592',
    ('pt-lisbon-addresses', 'oriente'): 'pt-lisbon-addresses:point:6297158592',
}


def snapshot_date(item, field='source_snapshot_date'):
    value = item.get(field)
    return date.fromisoformat(value) if value is not None else None


def snapshot_status(item, latest):
    current = snapshot_date(item)
    stale = current is not None and latest is not None and current < latest
    return {'state': 'stale' if stale else 'verified',
            'source_snapshot_date': item.get('source_snapshot_date'),
            'latest_source_snapshot_date': latest.isoformat() if latest else None}


def _fold(value):
    return ''.join(character for character in unicodedata.normalize('NFKD', value.casefold())
                   if not unicodedata.combining(character))


def _fts_expression(words, exact_numbers=False):
    # Keep a street name adjacent to its house number in the indexed label.
    if exact_numbers and len(words) > 1 and re.fullmatch(r'\d+[a-zA-Z]?', words[-1]):
        return '"' + ' '.join(words) + '"'
    return ' '.join('"' + word + '"' + ('' if exact_numbers and any(char.isdigit() for char in word) else '*')
                    for word in words)


class VerifiedIndex:
    """One bounded, hash-verified in-memory SQLite connection per package."""
    def __init__(self, root, identity, open_file, item, missing_message, *, global_index=False):
        self.root, self.identity, self.open_file = root, identity, open_file
        self.item, self.missing_message = item, missing_message
        self.global_index = global_index
        self.lock = threading.RLock()
        self.signature = None
        self.connection = None

    def close(self):
        if self.connection is not None:
            self.connection.close()
        self.connection = None
        self.signature = None

    def checked_connection(self):
        # Caller holds the lock through each query. Reopen the SSD path on
        # every request so mount loss, symlink replacement and removal fail.
        require_supported_schema(self.item, global_index=self.global_index)
        try:
            with self.open_file(self.root, self.identity, self.item['path'], 'maps') as (fd, _, st):
                signature = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
                if st.st_size != self.item['bytes']:
                    self.close()
                    raise HTTPException(409, 'Search index changed; restore the verified package')
                if self.connection is not None and self.signature == signature:
                    return self.connection
                digest = hashlib.sha256()
                data = bytearray()
                while len(data) < st.st_size:
                    chunk = os.read(fd, min(256 * 1024, st.st_size - len(data)))
                    if not chunk:
                        break
                    data.extend(chunk)
                    digest.update(chunk)
                after = os.fstat(fd)
                if (len(data) != st.st_size or digest.hexdigest() != self.item['sha256'] or
                        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != signature):
                    self.close()
                    raise HTTPException(409, 'Search index integrity check failed')
                candidate = sqlite3.connect(':memory:', check_same_thread=False)
                try:
                    candidate.deserialize(data)
                    candidate.create_function('map_fold', 1, _fold, deterministic=True)
                    candidate.execute('PRAGMA query_only=ON')
                    validate_index_layout(candidate, global_index=self.global_index)
                except IncompatibleIndex:
                    candidate.close()
                    self.close()
                    raise
                except sqlite3.DatabaseError as exc:
                    candidate.close()
                    self.close()
                    raise HTTPException(409, 'Search index schema invalid') from exc
                self.close()
                self.connection, self.signature = candidate, signature
                return candidate
        except HTTPException as exc:
            if exc.status_code == 404:
                self.close()
                raise HTTPException(503, self.missing_message) from exc
            raise


def register_map_search(app, root, identity, open_file, *, global_manifest=None,
                        regional_manifest=None, require_write=None):
    def require_index_write(request: Request):
        if require_write is None:
            raise HTTPException(503, 'Map index write confirmation is not configured')
        require_write(request)

    index_write = [Depends(require_index_write)]
    manifest_path = Path(__file__).resolve().parents[2] / 'config' / 'map-gazetteer.json'
    manifest = global_manifest if global_manifest is not None else json.loads(manifest_path.read_text())
    relative = manifest['path']
    if not relative.startswith('maps/packages/gazetteer/') or not relative.endswith('/places.sqlite'):
        raise ValueError('Invalid gazetteer path')
    if not 0 < manifest['bytes'] <= MAX_INDEX_BYTES:
        raise ValueError('Invalid gazetteer size')

    global_index = VerifiedIndex(root, identity, open_file, manifest,
                                 'Gazetteer not installed; install the verified Natural Earth index', global_index=True)
    global_snapshot = snapshot_status(manifest, snapshot_date(manifest, 'latest_source_snapshot_date'))

    @app.get('/api/maps/search/status')
    def search_status():
        try:
            with global_index.lock:
                global_index.checked_connection()
        except HTTPException as exc:
            return {'ready': False, 'state': 'incompatible' if isinstance(exc, IncompatibleIndex) else
                    'missing' if exc.status_code == 503 else 'corrupt',
                    'detail': exc.detail, 'scope': 'cities and countries'}
        return {'ready': True, **global_snapshot,
                'detail': ('Use the newer reviewed catalog and its matching verified gazetteer'
                           if global_snapshot['state'] == 'stale' else None),
                'scope': 'cities and countries', 'edition': manifest['edition'],
                'record_count': manifest['record_count'], 'coverage': manifest['coverage'],
                'attribution': manifest['attribution'], 'license': manifest['license']}

    @app.get('/api/maps/search')
    def search(q: str = ''):
        query = q.strip()
        if not query or len(query) > 80 or len(query.split()) > 8:
            raise HTTPException(400, 'Enter 1–80 characters and at most eight words')
        words = re.findall(r'\w+', query, flags=re.UNICODE)
        if not words:
            raise HTTPException(400, 'Search requires letters or numbers')
        expression = _fts_expression(words)
        try:
            with global_index.lock:
                conn = global_index.checked_connection()
                rows = conn.execute('''SELECT p.id,p.kind,p.name,p.country,p.admin1,p.lon,p.lat,p.rank,
                   CASE WHEN lower(p.name)=lower(?) THEN 'exact' WHEN EXISTS
                     (SELECT 1 FROM aliases a WHERE a.place_id=p.id AND lower(a.name)=lower(?)) THEN 'alias' ELSE 'partial' END AS match
                   FROM names n JOIN places p ON p.id=n.id WHERE names MATCH ?
                   ORDER BY CASE WHEN lower(p.name)=lower(?) THEN 0 WHEN EXISTS
                     (SELECT 1 FROM aliases a WHERE a.place_id=p.id AND lower(a.name)=lower(?)) THEN 1 ELSE 2 END,
                     CASE WHEN p.id=? THEN 0 ELSE 1 END, p.rank,p.name,p.id LIMIT 10''',
                    (query, query, expression, query, query, PREFERRED_CITY_BY_NAME.get(query.casefold()))).fetchall()
        except sqlite3.DatabaseError as exc:
            raise HTTPException(409, 'Gazetteer schema invalid; restore the verified index') from exc
        return {**global_snapshot, 'scope': 'cities and countries', 'edition': manifest['edition'],
                'coverage': manifest['coverage'], 'attribution': manifest['attribution'],
                'results': [{'id': r[0], 'kind': r[1], 'name': r[2], 'country': r[3],
                             'admin1': r[4], 'lon': r[5], 'lat': r[6], 'match': r[8]}
                            for r in rows]}

    regional = regional_manifest if regional_manifest is not None else json.loads(
        (manifest_path.parent / 'map-places.json').read_text())
    packages = {item['region']: item for item in regional['packages']}
    if len(packages) != len(regional['packages']):
        raise ValueError('Duplicate places index region')
    for region, item in packages.items():
        validate_catalog_item(item)
    update_items = regional.get('updates', [])
    updates = {}
    for item in update_items:
        region, edition = item.get('region'), item.get('edition')
        if region in updates and edition in updates[region]:
            raise ValueError('Duplicate regional index update')
        updates.setdefault(region, {})[edition] = item
    lifecycle = IndexLifecycle(root, identity, open_file, packages, updates)

    regional_indexes = {(item['region'], item['edition']): VerifiedIndex(
                        root, identity, open_file, item,
                        'Places index unavailable; install the verified regional index')
                        for item in [*packages.values(), *update_items]}

    latest_snapshots = {}
    for region, base in packages.items():
        dates = [snapshot_date(item) for item in [base, *updates.get(region, {}).values()]
                 if supported_schema(item) and item.get('source_snapshot_date')]
        latest_snapshots[region] = max(dates, default=None)

    def with_region_index(region, operation, selection=None):
        with lifecycle.lock:
            item, recovery = selection or lifecycle.active_item(region)
            incompatible = None
            candidates = [item]
            if item is not packages[region]:
                candidates.append(packages[region])
            for candidate in candidates:
                index = regional_indexes[(region, candidate['edition'])]
                try:
                    with index.lock:
                        return operation(index.checked_connection(), candidate), candidate, recovery
                except HTTPException as exc:
                    if candidate is packages[region]:
                        if incompatible is not None and exc.status_code in (409, 503):
                            raise incompatible from exc
                        raise
                    if isinstance(exc, IncompatibleIndex):
                        incompatible = exc
                        recovery = 'incompatible_schema'
                    else:
                        recovery = 'updated_index_unavailable'
            raise HTTPException(503, 'Regional index unavailable')

    @app.get('/api/maps/search/regions')
    def search_regions():
        results = []
        for base in packages.values():
            region = base['region']
            item = base
            selected = base
            recovery = None
            detail = None
            with lifecycle.lock:
                try:
                    selected, recovery = lifecycle.active_item(region)
                    item = selected
                    _, item, recovery = with_region_index(region, lambda conn, current: None,
                                                          (selected, recovery))
                    state = snapshot_status(item, latest_snapshots[region])['state']
                except HTTPException as exc:
                    state = ('incompatible' if isinstance(exc, IncompatibleIndex) else
                             'missing' if exc.status_code == 503 else 'corrupt')
                    detail = exc.detail
            results.append({'region': region, 'name': item.get('name', region),
                            'state': state, 'edition': item['edition'],
                            'bundled_fixture': bool(base.get('bundled_fixture')), 'base_edition': base['edition'], 'base_compatible': supported_schema(base),
                            'selected_edition': selected['edition'], 'detail': detail,
                            'record_count': item['record_count'], 'coverage': item['coverage'],
                            'bytes': item['bytes'], 'sha256': item['sha256'],
                            'disk_required_bytes': item['bytes'] + 20 * 1024 * 1024,
                            'content_classes': item.get('content_classes', []),
                            'source_snapshot_date': item.get('source_snapshot_date'),
                            'latest_source_snapshot_date': (latest_snapshots[region].isoformat()
                                                            if latest_snapshots[region] else None),
                            'license': item['license'], 'attribution': item['attribution'],
                            'recovery': recovery,
                            'reviewed_updates': [{'edition': update['edition'], 'sha256': update['sha256'],
                                                  'bytes': update['bytes'], 'license': update['license'],
                                                  'source_snapshot_date': update.get('source_snapshot_date')}
                                                 for update in updates.get(region, {}).values()
                                                 if supported_schema(update) and not
                                                 (update is selected and (state == 'incompatible' or
                                                                          recovery == 'incompatible_schema'))]})
        return {'indexes': results}

    @app.post('/api/maps/search/regions/{region}/migrate', dependencies=index_write)
    def migrate_region_index(region: str, body: dict):
        return lifecycle.migrate(region, body.get('consent'), body.get('sha256'))

    @app.post('/api/maps/search/regions/{region}/install', dependencies=index_write)
    def install_region_index(region: str, body: dict):
        return lifecycle.install(region, body.get('consent'), body.get('sha256'))

    @app.post('/api/maps/search/regions/{region}/remove', dependencies=index_write)
    def remove_region_index(region: str, body: dict):
        return lifecycle.remove(region, body.get('consent'))

    @app.post('/api/maps/search/regions/{region}/update', dependencies=index_write)
    def update_region_index(region: str, body: dict):
        return lifecycle.update(region, body.get('edition'), body.get('consent'), body.get('sha256'))

    @app.post('/api/maps/search/regions/{region}/rollback', dependencies=index_write)
    def rollback_region_index(region: str, body: dict):
        return lifecycle.rollback(region, body.get('consent'))

    @app.get('/api/maps/search/regions/{region}')
    def search_region(region: str, q: str = ''):
        if region not in packages:
            raise HTTPException(404, 'Unknown places index region')
        query = q.strip()
        if not query or len(query) > 80 or len(query.split()) > 8:
            raise HTTPException(400, 'Enter 1–80 characters and at most eight words')
        words = re.findall(r'\w+', query, flags=re.UNICODE)
        if not words:
            raise HTTPException(400, 'Search requires letters or numbers')
        expression = _fts_expression(words, exact_numbers=True)
        try:
            def query_rows(conn, item):
                if item.get('bundled_fixture'):
                    locality = "p.admin1" if item.get('schema_version') == 3 else "''"
                    alias_match = ("EXISTS (SELECT 1 FROM aliases a WHERE a.place_id=p.id AND map_fold(a.name)=map_fold(:q))"
                                   if item.get('schema_version') == 3 else "0")
                    return conn.execute(f'''SELECT p.id,p.name,p.category,p.lon,p.lat,
                    CASE WHEN map_fold(p.name)=map_fold(:q) THEN 'exact' WHEN {alias_match} THEN 'alias' ELSE 'partial' END, {locality}
                    FROM names n JOIN places p ON p.id=n.id WHERE names MATCH :expr AND p.region=:region
                    ORDER BY CASE WHEN map_fold(p.name)=map_fold(:q) THEN 0 WHEN {alias_match} THEN 1 ELSE 2 END,p.name,p.id LIMIT 10''',
                    {'q':query, 'expr':expression, 'region':region}).fetchall()
                folded = _fold(query)
                preferred = PREFERRED_REGIONAL_PLACE.get((region, folded))
                if item.get('schema_version') == 3:
                    # Each FTS row is one name. Group before limiting so a feature
                    # matching several aliases appears only once.
                    return conn.execute("""
                        WITH hits AS (
                            SELECT id, MAX(map_fold(name) = :query) AS full_match
                            FROM names WHERE names MATCH :expression GROUP BY id
                        )
                        SELECT p.id, p.name, p.category, p.lon, p.lat,
                               CASE WHEN map_fold(p.name) = :query THEN 'exact'
                                    WHEN h.full_match THEN 'alias' ELSE 'partial' END
                        FROM hits h JOIN places p ON p.id = h.id WHERE p.region = :region
                        ORDER BY (p.id = :preferred) DESC, h.full_match DESC,
                                 CASE WHEN NOT h.full_match THEN 3
                                     WHEN p.category IN ('city', 'town', 'village', 'square', 'attraction',
                                         'museum', 'place_of_worship', 'monument', 'memorial', 'castle',
                                         'viewpoint') THEN 0
                                     WHEN p.category IN ('place', 'hamlet', 'suburb', 'quarter',
                                         'neighbourhood', 'locality') THEN 1 ELSE 2 END,
                                 (map_fold(p.name) = :query) DESC, p.name, p.id LIMIT 10
                    """, {'query': folded, 'expression': expression, 'region': region,
                          'preferred': preferred}).fetchall()
                return conn.execute('''SELECT p.id,p.name,p.category,p.lon,p.lat,
                CASE WHEN map_fold(p.name)=map_fold(?) THEN 'exact' ELSE 'partial' END
                FROM names n JOIN places p ON p.id=n.id WHERE names MATCH ? AND p.region=?
                ORDER BY (p.id = ?) DESC, CASE WHEN map_fold(p.name) != map_fold(?) THEN 2
                              WHEN p.category IN ('place', 'attraction', 'museum', 'place_of_worship',
                                                  'monument', 'memorial', 'castle', 'viewpoint') THEN 0
                              ELSE 1 END, p.name, p.id LIMIT 10''',
                (query, expression, region, preferred, query)).fetchall()
            rows, item, recovery = with_region_index(region, query_rows)
        except sqlite3.DatabaseError as exc:
            raise HTTPException(409, 'Places index schema invalid') from exc
        return {**snapshot_status(item, latest_snapshots[region]), 'scope': 'regional search', 'region': region, 'edition': item['edition'],
                'coverage': item['coverage'], 'attribution': item['attribution'], 'recovery': recovery, 'snapshot': item.get('source_snapshot_date'),
                'results': [{'id': r[0], 'kind': r[2], 'name': r[1], 'country': '', 'admin1': (r[6] if len(r)>6 and r[6] else item.get('name', region)),
                             'lon': r[3], 'lat': r[4], 'match': r[5]} for r in rows]}

    return search

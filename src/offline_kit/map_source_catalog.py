"""Curated location-to-provider map catalog (metadata only; no network access)."""
from __future__ import annotations

import copy
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOG = ROOT / 'config/map-source-catalog.json'
DEFAULT_SCHEMA = ROOT / 'config/map-source-catalog.schema.json'
MAX_CATALOG_BYTES = 2 * 1024 * 1024
MAX_RECORDS = 20_000
_ID = re.compile(r'^[a-z0-9][a-z0-9-]{0,95}$')
_SHA = re.compile(r'^[a-f0-9]{64}$')


class CatalogError(ValueError):
    """Raised when catalog metadata is malformed or unsafe to use."""


def _https(value, label):
    parsed = urlsplit(value)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise CatalogError(f'{label}: must be an HTTPS URL without credentials or fragment')


def _records(values, label):
    found = {}
    for record in values:
        key = record['id']
        if key in found:
            raise CatalogError(f'{label}: duplicate id {key}')
        found[key] = record
    return found


def _validate_shape(data):
    """Validate the published schema with stdlib checks in the offline runtime."""
    def obj(value, required, allowed, label):
        if not isinstance(value, dict) or not set(required) <= value.keys():
            raise CatalogError(f'{label}: invalid object fields')
        if value.keys() - set(allowed):
            raise CatalogError(f'{label}: Additional properties are not allowed')
    def text(value, label, minimum=1, maximum=1000):
        if not isinstance(value, str) or not minimum <= len(value) <= maximum:
            raise CatalogError(f'{label}: invalid text')
    def sequence(value, label, maximum=MAX_RECORDS):
        if not isinstance(value, list) or len(value) > maximum:
            raise CatalogError(f'{label}: invalid list')
    def coverage(value, label):
        obj(value, ('type','coordinates'), ('type','coordinates'), label)
        if value['type'] != 'Polygon': raise CatalogError(f'{label}: only Polygon coverage is supported')
        sequence(value['coordinates'], label+'.coordinates', 100)
        if not value['coordinates']: raise CatalogError(f'{label}: coverage is empty')
        for ring in value['coordinates']:
            sequence(ring, label+'.ring', 100_000)
            if len(ring) < 4: raise CatalogError(f'{label}: invalid polygon ring')
            for point in ring:
                if (not isinstance(point, list) or len(point) != 2 or
                    any(not isinstance(n, (int,float)) or isinstance(n,bool) for n in point) or
                    not -180 <= point[0] <= 180 or not -90 <= point[1] <= 90):
                    raise CatalogError(f'{label}: invalid coordinate')
            if ring[0] != ring[-1]: raise CatalogError(f'{label}: polygon ring must be closed')
    obj(data, ('schema_version','catalog_id','catalog_revision','published_at','locations','providers','artifacts'),
        ('schema_version','catalog_id','catalog_revision','published_at','locations','providers','artifacts'), 'catalog')
    if data['schema_version'] != 1: raise CatalogError('catalog: unsupported schema version')
    text(data['catalog_id'],'catalog_id',1,64); text(data['catalog_revision'],'catalog_revision',1,64)
    if data['published_at'] is not None: _datetime(data['published_at'],'published_at')
    for key in ('locations','providers','artifacts'): sequence(data[key],key)
    for item in data['locations']:
        obj(item,('id','name','kind','aliases','coverage'),('id','name','kind','aliases','coverage','parent_id'),'location')
        _identifier(item['id'],'location id');text(item['name'],'location name',1,160)
        if item['kind'] not in ('city','region','country','custom'): raise CatalogError('location: invalid kind')
        sequence(item['aliases'],'location aliases',500)
        for alias in item['aliases']: text(alias,'location alias',1,160)
        if 'parent_id' in item: _identifier(item['parent_id'],'parent id')
        coverage(item['coverage'],'location coverage')
    for item in data['providers']:
        obj(item,('id','name','source_page','status'),('id','name','source_page','status','reviewed_at'),'provider')
        _identifier(item['id'],'provider id');text(item['name'],'provider name',1,160);_https(item['source_page'],'provider source_page')
        if item['status'] not in ('candidate','reviewed'): raise CatalogError('provider: invalid review status')
        if item.get('reviewed_at') is not None: _datetime(item['reviewed_at'],'provider reviewed_at')
    for item in data['artifacts']:
        required=('id','location_id','provider_id','name','source_url','source_page','edition','source_snapshot_date','license','attribution','format','bytes','max_bytes','sha256','integrity_basis','coverage','installer_profile','capabilities','verification','enabled')
        obj(item,required,(*required,'overlap_ids','archive_member','renderer_profile','inner_bytes','inner_sha256','inner_md5'),'artifact')
        overlaps = item.get('overlap_ids', [])
        sequence(overlaps, 'artifact overlap locations', 500)
        for other in overlaps:
            _identifier(other, 'overlap location')
        if len(set(overlaps)) != len(overlaps) or item['location_id'] in overlaps:
            raise CatalogError('duplicate overlap location')
        for key in ('id','location_id','provider_id'): _identifier(item[key],key)
        for key,maximum in (('name',200),('edition',100),('license',200),('attribution',500)): text(item[key],key,1,maximum)
        _https(item['source_url'],'artifact source_url');_https(item['source_page'],'artifact source_page')
        text(item['format'],'artifact format',1,32)
        if item['source_snapshot_date'] is not None: _date(item['source_snapshot_date'],'source_snapshot_date')
        if item['bytes'] is not None and (type(item['bytes']) is not int or item['bytes'] < 1): raise CatalogError('artifact bytes: invalid integer')
        if type(item['max_bytes']) is not int or item['max_bytes'] < 1: raise CatalogError('artifact max_bytes: invalid integer')
        if item['sha256'] is not None and (not isinstance(item['sha256'],str) or not _SHA.fullmatch(item['sha256'])): raise CatalogError('artifact sha256: invalid digest')
        if item['integrity_basis'] not in ('publisher_sha256','reviewed_manifest_sha256','none'): raise CatalogError('artifact integrity_basis: invalid value')
        if item['installer_profile'] is not None: _identifier(item['installer_profile'],'installer profile')
        if 'archive_member' in item:
            text(item['archive_member'],'archive_member',1,256)
            if item['archive_member'].startswith('/') or '..' in item['archive_member'].split('/'):
                raise CatalogError('artifact archive_member: unsafe path')
        if 'renderer_profile' in item and item['renderer_profile'] not in ('protomaps','shortbread'):
            raise CatalogError('artifact renderer_profile: invalid value')
        if 'inner_bytes' in item and (type(item['inner_bytes']) is not int or not 1 <= item['inner_bytes'] <= 16 * 1024 * 1024):
            raise CatalogError('artifact inner_bytes: invalid size')
        if 'inner_sha256' in item and (not isinstance(item['inner_sha256'],str) or not _SHA.fullmatch(item['inner_sha256'])):
            raise CatalogError('artifact inner_sha256: invalid digest')
        if 'inner_md5' in item and (not isinstance(item['inner_md5'],str) or not re.fullmatch(r'[a-f0-9]{32}',item['inner_md5'])):
            raise CatalogError('artifact inner_md5: invalid digest')
        sequence(item['capabilities'],'artifact capabilities',32)
        if any(c not in ('streets','landcover','named_places','addresses','poi','routing','terrain') for c in item['capabilities']): raise CatalogError('artifact capabilities: invalid value')
        obj(item['verification'],('status','evidence','verified_at'),('status','evidence','verified_at'),'verification')
        if item['verification']['status'] not in ('unreviewed','verified','rejected'): raise CatalogError('verification: invalid status')
        if item['verification']['evidence'] is not None: text(item['verification']['evidence'],'verification evidence')
        if item['verification']['verified_at'] is not None: _datetime(item['verification']['verified_at'],'verification verified_at')
        if type(item['enabled']) is not bool: raise CatalogError('artifact enabled: invalid boolean')
        coverage(item['coverage'],'artifact coverage')


def _identifier(value,label):
    if not isinstance(value,str) or not _ID.fullmatch(value): raise CatalogError(f'{label}: invalid identifier')


def _datetime(value,label):
    if not isinstance(value,str): raise CatalogError(f'{label}: invalid date-time')
    try: dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError as exc: raise CatalogError(f'{label}: invalid date-time') from exc


def _date(value,label):
    if not isinstance(value,str): raise CatalogError(f'{label}: invalid date')
    try: dt.date.fromisoformat(value)
    except ValueError as exc: raise CatalogError(f'{label}: invalid date') from exc


def validate_catalog(data):
    """Return independent validated metadata; never follows catalog paths or fetches URLs."""
    if not isinstance(data, dict):
        raise CatalogError('catalog must be an object')
    _validate_shape(data)
    if sum(len(data[k]) for k in ('locations', 'providers', 'artifacts')) > MAX_RECORDS:
        raise CatalogError('catalog exceeds record limit')
    locations = _records(data['locations'], 'locations')
    providers = _records(data['providers'], 'providers')
    artifacts = _records(data['artifacts'], 'artifacts')
    for location in locations.values():
        if location.get('parent_id') and location['parent_id'] not in locations:
            raise CatalogError(f"{location['id']}: unknown parent location")
    checked = set()
    for key in locations:
        chain = set()
        while key and key not in checked:
            if key in chain:
                raise CatalogError('location parent cycle')
            chain.add(key)
            key = locations[key].get('parent_id')
        checked.update(chain)
    for artifact in artifacts.values():
        if any(key not in locations for key in artifact.get('overlap_ids', ())):
            raise CatalogError('unknown overlap location')
        if artifact['location_id'] not in locations:
            raise CatalogError(f"{artifact['id']}: unknown location")
        if artifact['provider_id'] not in providers:
            raise CatalogError(f"{artifact['id']}: unknown provider")
        _https(artifact['source_url'], f"{artifact['id']}.source_url")
        _https(artifact['source_page'], f"{artifact['id']}.source_page")
        for field, value in [('source_snapshot_date', artifact['source_snapshot_date']), ('verified_at', artifact['verification']['verified_at'])]:
            if value is not None:
                try:
                    dt.date.fromisoformat(value) if field.endswith('date') else dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
                except ValueError as exc:
                    raise CatalogError(f"{artifact['id']}: invalid {field}") from exc
        if artifact['bytes'] is not None and artifact['bytes'] > artifact['max_bytes']:
            raise CatalogError(f"{artifact['id']}: exact bytes exceed transfer cap")
        if artifact['verification']['status'] == 'verified':
            if not artifact['verification']['evidence'] or not artifact['verification']['verified_at']:
                raise CatalogError(f"{artifact['id']}: verified artifact requires dated evidence")
        if artifact['enabled'] and not is_downloadable(artifact, providers[artifact['provider_id']]):
            raise CatalogError(f"{artifact['id']}: enabled artifact is not verified and installable")
        if artifact['installer_profile'] == 'pmtiles-v3-shortbread-zip' and (
            artifact['format'] != 'pmtiles-shortbread-zip' or not artifact.get('archive_member') or
            artifact.get('renderer_profile') != 'shortbread' or not artifact.get('inner_sha256') or
            not artifact.get('inner_md5') or not artifact.get('inner_bytes')
        ):
            raise CatalogError(f"{artifact['id']}: Shortbread ZIP profile metadata is incomplete")
    return copy.deepcopy(data)


def is_downloadable(artifact, provider=None):
    """Fail closed unless exact artifact identity, review, and installer are pinned."""
    verification = artifact.get('verification') or {}
    try:
        source_snapshot_date = dt.date.fromisoformat(artifact.get('source_snapshot_date'))
    except (TypeError, ValueError):
        source_snapshot_date = None
    return bool(
        artifact.get('enabled') is True
        and verification.get('status') == 'verified'
        and verification.get('evidence')
        and verification.get('verified_at')
        and source_snapshot_date is not None
        and provider is not None and provider.get('status') == 'reviewed'
        and artifact.get('installer_profile')
        and artifact.get('bytes') is not None
        and artifact.get('sha256') and _SHA.fullmatch(artifact['sha256'])
        and artifact.get('integrity_basis') in ('publisher_sha256', 'reviewed_manifest_sha256')
    )


def load_catalog(path=None):
    path = Path(path or DEFAULT_CATALOG)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_CATALOG_BYTES:
        raise CatalogError('catalog path must be a regular bounded file')
    try:
        return validate_catalog(json.loads(path.read_text(encoding='utf-8')))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f'cannot read catalog: {exc}') from exc


def search_locations(query, limit=20, *, catalog=None):
    """Case-insensitive local name/alias lookup; never geocodes or sends a query."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError('limit must be between 1 and 100')
    value = validate_catalog(catalog) if catalog is not None else load_catalog()
    needle = ' '.join(str(query).casefold().split())
    if not needle:
        return []
    results = []
    for location in value['locations']:
        names = [location['name'], *location['aliases']]
        if any(needle in name.casefold() for name in names):
            results.append(copy.deepcopy(location))
            if len(results) == limit:
                break
    return results


def artifacts_for_location(location_id, *, downloadable_only=False, catalog=None):
    value = validate_catalog(catalog) if catalog is not None else load_catalog()
    providers = {p['id']: p for p in value['providers']}
    locations = {row['id']: row for row in value['locations']}
    ancestors = set()
    key = location_id
    while key in locations:
        ancestors.add(key)
        key = locations[key].get('parent_id')
    result = []
    for artifact in value['artifacts']:
        origin = artifact['location_id']
        if origin not in ancestors and location_id not in artifact.get('overlap_ids', ()):
            continue
        # Parentage alone does not prove that an extract covers the child.
        if origin != location_id and location_id not in artifact.get('overlap_ids', ()) and (
            artifact['coverage'] != locations[origin]['coverage']
        ):
            continue
        if downloadable_only and not is_downloadable(artifact, providers[artifact['provider_id']]):
            continue
        relation = ('direct' if origin == location_id else
                    'overlap' if location_id in artifact.get('overlap_ids', ()) else 'parent')
        result.append(dict(artifact, coverage_match=relation, area_name=locations[origin]['name'],
                           provider_name=providers[artifact['provider_id']]['name']))
    return result

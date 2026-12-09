"""Offline v3 catalog validation and pure v1/v2 migration.

No URLs are fetched. The bundled schema is the only schema accepted by the
validator. Existing runtime consumers keep using the legacy v2 loader until
installation receipts and edition-aware indexing are implemented.
"""
import copy
import datetime as dt
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urlsplit

from .content_manifest_legacy import ManifestError, normalize as normalize_legacy

SCHEMA_VERSION = 3
READER_VERSION = 1
MAX_BYTES = 8 * 1024 * 1024
SCHEMA_PATH = Path(__file__).resolve().parents[2] / 'schemas/content/catalog-v3.schema.json'


class CatalogError(ManifestError):
    """Invalid, unsafe, or incompatible content catalog."""


def _fail(path, message):
    raise CatalogError(f'{path}: {message}')


def _json_tree(value, depth=0):
    if depth > 24:
        _fail('$', 'JSON nesting exceeds 24 levels')
    if value is None or type(value) in (bool, int):
        return
    if isinstance(value, str):
        if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
            _fail('$', 'invalid Unicode')
        return
    if isinstance(value, (dict, list)):
        for key, item in (value.items() if isinstance(value, dict) else enumerate(value)):
            if isinstance(value, dict):
                if not isinstance(key, str):
                    _fail('$', 'JSON object keys must be strings')
                _json_tree(key, depth + 1)
            _json_tree(item, depth + 1)
        return
    _fail('$', 'only JSON integers, strings, booleans, null, arrays and objects are supported')


def _bounded(value):
    _json_tree(value)
    if len(json.dumps(value, ensure_ascii=False).encode('utf-8')) > MAX_BYTES:
        _fail('$', 'catalog exceeds 8 MiB')


def _https(value):
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == 'https' and bool(parsed.hostname) and
                not parsed.username and not parsed.password and not parsed.fragment and
                (parsed.port is None or 0 < parsed.port <= 65535) and
                not re.search(r'[\s\\\x00-\x1f\x7f]|%(?![0-9A-Fa-f]{2})', value))
    except ValueError:
        return False


def _date(value):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})', value):
        return False
    try:
        if value[-1] != 'Z' and (int(value[-5:-3]) > 23 or int(value[-2:]) > 59):
            return False
        dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        return True
    except ValueError:
        return False


def _validate(value, schema, root, path='$'):
    """Validate the small JSON Schema vocabulary used by our bundled schema."""
    if '$ref' in schema:
        return _validate(value, root['$defs'][schema['$ref'].removeprefix('#/$defs/')], root, path)
    if 'anyOf' in schema:
        for alternative in schema['anyOf']:
            try:
                _validate(value, alternative, root, path)
                return
            except CatalogError:
                pass
        _fail(path, 'does not match any allowed shape')
    types = {'object': dict, 'array': list, 'string': str, 'integer': int,
             'boolean': bool, 'null': type(None)}
    if 'type' in schema and type(value) is not types[schema['type']]:
        _fail(path, f"expected {schema['type']}")
    if 'const' in schema and value != schema['const']:
        _fail(path, 'unsupported constant/version')
    if 'enum' in schema and not any(type(value) is type(v) and value == v for v in schema['enum']):
        _fail(path, 'unsupported value')
    if isinstance(value, dict):
        missing = set(schema.get('required', [])) - value.keys()
        if missing:
            _fail(path, 'missing fields: ' + ', '.join(sorted(missing)))
        properties = schema.get('properties', {})
        if schema.get('additionalProperties') is False and value.keys() - properties.keys():
            _fail(path, 'unknown fields: ' + ', '.join(sorted(value.keys() - properties.keys())))
        for key, item in value.items():
            if key in properties:
                _validate(item, properties[key], root, f'{path}.{key}')
    if isinstance(value, list):
        if not schema.get('minItems', 0) <= len(value) <= schema.get('maxItems', 10000):
            _fail(path, 'array length outside bounds')
        if schema.get('uniqueItems') and len({json.dumps(v, sort_keys=True) for v in value}) != len(value):
            _fail(path, 'duplicate array entries')
        for number, item in enumerate(value):
            _validate(item, schema['items'], root, f'{path}[{number}]')
    if isinstance(value, str):
        if not schema.get('minLength', 0) <= len(value) <= schema.get('maxLength', MAX_BYTES):
            _fail(path, 'string length outside bounds')
        if 'pattern' in schema and not re.search(schema['pattern'], value):
            _fail(path, 'invalid string pattern')
        if schema.get('format') == 'uri' and not _https(value):
            _fail(path, 'expected credential-free HTTPS URL without fragment')
        if schema.get('format') == 'date-time' and not _date(value):
            _fail(path, 'expected timestamp with timezone')
    if type(value) is int and not schema.get('minimum', -2**53) <= value <= schema.get('maximum', 2**53 - 1):
        _fail(path, 'integer outside bounds')


def _safe_path(value, roots=None):
    if (any(ord(c) < 32 or ord(c) == 127 for c in value) or
            any(c in value for c in ('\\', ':', '%')) or
            any(part in ('', '.', '..') for part in value.split('/')) or
            PurePosixPath(value).is_absolute()):
        _fail(value, 'unsafe relative path')
    if roots and value.split('/')[0] not in roots:
        _fail(value, 'unsupported destination root')


def _records(records, version_field, label):
    result = {}
    for record in records:
        key = (record['id'], record[version_field])
        if key in result:
            _fail(label, f'duplicate identity {key}')
        result[key] = record
    return result


def validate_catalog(data):
    """Return an independent validated v3 value; never mutate caller data."""
    _bounded(data)
    schema = json.loads(SCHEMA_PATH.read_text(encoding='utf-8'))
    _validate(data, schema, schema)
    release = data['release']
    if release['min_reader_version'] > READER_VERSION:
        _fail('release', 'requires a newer catalog reader')
    published = release['status'] == 'published'
    if published and release['published_at'] is None:
        _fail('release', 'published catalog requires publication time')
    if 'migration_from' in release and release['status'] != 'local_legacy':
        _fail('release', 'migration marker is only valid for local legacy catalogs')
    packs = _records(data['packs'], 'edition', 'packs')
    docs = _records(data['documents'], 'edition', 'documents')
    assets = _records(data['assets'], 'version', 'assets')
    destinations = set()
    referenced_assets = set()
    for asset in assets.values():
        if asset['bytes'] is not None and asset['bytes'] > asset['max_bytes']:
            _fail(asset['id'], 'exact size exceeds transfer cap')
        if asset.get('estimated_bytes', 0) > asset['max_bytes']:
            _fail(asset['id'], 'estimate exceeds transfer cap')
        if published and (asset['bytes'] is None or asset['sha256'] is None):
            _fail(asset['id'], 'published assets require exact bytes and SHA-256')
        checksum = asset['publisher_checksum']
        if checksum and asset['sha256'] and checksum['sha256'] != asset['sha256']:
            _fail(asset['id'], 'publisher checksum conflicts with pinned bytes')
        if published and checksum and checksum['evidence'] is None:
            _fail(asset['id'], 'publisher checksum requires evidence before publication')
        if asset['connector'] == 'kiwix_zim' and (asset.get('index_policy') != 'kiwix_native' or asset['format'] != 'zim'):
            _fail(asset['id'], 'Kiwix requires zim format and native index policy')
        if asset['connector'] == 'bundled':
            if (not re.fullmatch(r'bundled://offline-kit-samples/[a-z0-9._-]+/[a-z0-9._-]+', asset['source_url']) or
                    asset['download_url'] != asset['source_url'] or asset['mirrors'] or
                    asset['publisher_checksum'] is not None or asset['bytes'] is None or asset['sha256'] is None):
                _fail(asset['id'], 'bundled assets require exact local provenance and pinned bytes')
            destination = asset.get('bundled_destination', '')
            _safe_path(destination, {'knowledge'})
            if not destination.startswith('knowledge/docs/offline-kit-sample/'):
                _fail(asset['id'], 'bundled destination must stay in the sample folder')
        elif ('bundled_destination' in asset or not _https(asset['source_url']) or not _https(asset['download_url'])):
            _fail(asset['id'], 'network assets require HTTPS sources')
        legacy = asset.get('legacy')
        if legacy:
            if release['status'] != 'local_legacy':
                _fail(asset['id'], 'local destination aliases cannot be published')
            _safe_path(legacy['destination'], {'knowledge', 'maps', 'datasets', 'installers'})
            if legacy['destination'] in destinations:
                _fail(asset['id'], 'duplicate legacy destination')
            destinations.add(legacy['destination'])
            if legacy['source_id'] != asset['id'] or not any(p['id'] == legacy['pack_id'] for p in packs.values()):
                _fail(asset['id'], 'invalid legacy alias')
    for doc in docs.values():
        rights = doc['rights']
        if rights['review_status'] == 'reviewed' and rights['review_evidence'] is None:
            _fail(doc['id'], 'reviewed rights require evidence')
        if rights['redistribution'] == 'permitted' and rights['review_status'] != 'reviewed':
            _fail(doc['id'], 'redistribution requires reviewed rights')
        if published and (rights['license'] is None or rights['attribution'] is None or rights['review_status'] != 'reviewed'):
            _fail(doc['id'], 'published documents require reviewed license and attribution')
        if doc['summary'] is not None and doc['summary_origin'] == 'unknown':
            _fail(doc['id'], 'summary requires an origin')
        if doc['published_at'] and doc['verified_at'] and dt.datetime.fromisoformat(doc['published_at'].replace('Z', '+00:00')) > dt.datetime.fromisoformat(doc['verified_at'].replace('Z', '+00:00')):
            _fail(doc['id'], 'publication date is after verification date')
        locators = set()
        for representation in doc['representations']:
            key = (representation['asset_id'], representation['version'])
            if key not in assets:
                _fail(doc['id'], 'dangling asset reference')
            asset = assets[key]
            referenced_assets.add(key)
            member = representation.get('member')
            if member:
                _safe_path(member)
                if asset['format'] != 'zip':
                    _fail(doc['id'], 'member locators currently require ZIP assets')
            elif representation['format'] != asset['format']:
                _fail(doc['id'], 'representation format differs from asset')
            locator = (*key, member)
            if locator in locators:
                _fail(doc['id'], 'duplicate representation locator')
            locators.add(locator)
            if (asset['mirrors'] or asset['download_url'] != asset['source_url']) and rights['redistribution'] != 'permitted':
                _fail(doc['id'], 'mirrors require redistribution permission for every document')
    if assets.keys() - referenced_assets:
        _fail('assets', 'assets must be attributed through a document or collection')
    for pack in packs.values():
        seen = set()
        for member in pack['documents']:
            key = (member['document_id'], member['edition'])
            if key not in docs:
                _fail(pack['id'], 'dangling document reference')
            if key[0] in seen:
                _fail(pack['id'], 'duplicate document or conflicting editions in one pack')
            seen.add(key[0])
        for folder in pack.get('hide_when_content_at', []):
            _safe_path(folder, {'knowledge', 'maps', 'datasets', 'models'})
    return copy.deepcopy(data)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def migrate_catalog(data):
    """Deterministic v1/v2 -> v3 local legacy catalog; no inferred verification."""
    if not isinstance(data, dict) or type(data.get('schema_version')) is not int:
        _fail('$', 'schema_version must be an integer')
    if data['schema_version'] == 3:
        return validate_catalog(data)
    try:
        old = normalize_legacy(data)
    except (ManifestError, TypeError, ValueError, OverflowError) as exc:
        raise CatalogError(f'Invalid legacy manifest: {exc}') from exc
    edition = 'legacy-' + _digest(old)[:24]
    result = {'schema_version': 3, 'release': {'id': edition, 'status': 'local_legacy',
              'published_at': None, 'min_reader_version': 1, 'migration_from': data['schema_version']},
              'packs': [], 'documents': [], 'assets': []}
    for pack in old['packs']:
        result['packs'].append({'id': pack['id'], 'edition': edition,
            'title': pack['id'], 'description': pack['description'], 'language': None,
            'topics': [], 'audience': None, 'documents': [], 'legacy_pack_id': pack['id'],
            **{k: copy.deepcopy(pack[k]) for k in ('manual_url', 'hide_when_content_at') if k in pack}})
    packs = {p['id']: p for p in result['packs']}
    for source in old['sources']:
        version = 'legacy-' + _digest(source)[:24]
        doc = {'id': source['id'], 'edition': version,
            'kind': 'collection' if source['format'] in ('zip', 'zim') else 'document',
            'title': source['id'], 'title_origin': 'legacy_identifier', 'credits': [],
            'language': None, 'source_page': source.get('source_page'),
            'published_at': source.get('published_at'), 'verified_at': source.get('verified_at'),
            'summary': None, 'summary_origin': 'unknown', 'topics': [],
            'rights': {'license': source['license'], 'license_url': None, 'attribution': None,
                'copyright': None, 'modifications': None, 'review_status': 'unreviewed',
                'review_evidence': None, 'redistribution': 'unknown'},
            'notice': source.get('notice'), 'legacy_source_id': source['id'],
            'representations': [{'asset_id': source['id'], 'version': version,
                                 'format': source['format'], 'role': 'primary'}]}
        asset = {'id': source['id'], 'version': version, 'source_url': source['source_url'],
            'download_url': source['source_url'], 'format': source['format'],
            'connector': source['connector'], 'bytes': None, 'max_bytes': source['max_bytes'],
            'sha256': source['reviewed_sha256'].lower() if 'reviewed_sha256' in source else None,
            'publisher_checksum': {'sha256': source['publisher_sha256'].lower(),
                'evidence': None} if 'publisher_sha256' in source else None,
            'refresh_days': source['refresh_days'], 'mirrors': [],
            'legacy': {'source_id': source['id'], 'pack_id': source['pack'],
                       'destination': source['destination'],
                       **{k: source[k] for k in ('version', 'edition') if k in source}},
            **{k: source[k] for k in ('index_policy', 'enabled_by_default', 'estimated_bytes') if k in source}}
        result['documents'].append(doc)
        result['assets'].append(asset)
        packs[source['pack']]['documents'].append({'document_id': source['id'], 'edition': version, 'required': True})
    return validate_catalog(result)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail('$', 'duplicate JSON object key')
        result[key] = value
    return result


def read_catalog_json(path):
    """Bound file reads before parsing; reject duplicate keys and invalid JSON."""
    try:
        with Path(path).open('rb') as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            _fail('$', 'catalog exceeds 8 MiB')
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs)
        # Legacy v1 may use floating point MB; normalization converts to bytes.
        return value
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise CatalogError('Malformed catalog JSON') from exc


def load_catalog(path):
    """Read v1/v2/v3 as v3 without network access or filesystem writes."""
    return migrate_catalog(read_catalog_json(path))

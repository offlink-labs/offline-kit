"""Bounded validators for the repository-owned JSON Schema subset.

This is not a general JSON Schema engine. Only trusted bundled schemas are used;
untrusted input cannot supply schemas or external references.
"""
import datetime as dt
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
MAX_BYTES = 8 * 1024 * 1024
SAFE_INTEGER = 9007199254740991
SCHEMAS = {name: json.loads((ROOT / f'schemas/product/{name}-v1.schema.json').read_text())
           for name in ('catalog', 'search', 'capability', 'operation', 'identity')}


class ContractError(ValueError):
    def __init__(self, code='invalid_contract'):
        self.code = code
        super().__init__(code)


def fail(code='invalid_contract'):
    raise ContractError(code)


def check_json(value, depth=0):
    if depth > 24:
        fail()
    if value is None or type(value) is bool:
        return
    if type(value) in (int, float):
        if abs(value) > SAFE_INTEGER or not math.isfinite(value):
            fail()
    elif isinstance(value, str):
        if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
            fail()
    elif isinstance(value, list):
        for item in value:
            check_json(item, depth + 1)
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                fail()
            check_json(key, depth + 1)
            check_json(item, depth + 1)
    else:
        fail()


def bounded(value):
    check_json(value)
    if len(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()) > MAX_BYTES:
        fail()


def parse(text):
    if not isinstance(text, str) or len(text.encode('utf-8', errors='surrogatepass')) > MAX_BYTES:
        fail()
    try:
        value = json.loads(text)
        bounded(value)
        return value
    except (ValueError, RecursionError, UnicodeError):
        fail()


def valid_date(value):
    # Common strict RFC3339 profile: years 0001–9999, no leap seconds.
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})', value):
        return False
    try:
        if value[-1] != 'Z' and (int(value[-5:-3]) > 23 or int(value[-2:]) > 59):
            return False
        dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        return True
    except ValueError:
        return False


def valid_uri(value):
    # Export source URI profile: absolute ASCII URI, valid escapes; HTTPS sources
    # must have an authority and may not embed credentials. No URL is fetched.
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9+.-]*:[A-Za-z0-9._~:/?#\[\]@!$&\x27()*+,;=%-]+', value):
        return False
    if re.search(r'%(?![0-9A-Fa-f]{2})', value):
        return False
    if value.lower().startswith(('https:', 'http:')):
        match = re.match(r'https?://([^/?#]+)', value, re.I)
        if not match:
            return False
        authority = re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::([0-9]{1,5}))?', match[1])
        return bool(authority and (authority[1] is None or int(authority[1]) <= 65535))
    return True


def _validate(value, schema, root):
    if '$ref' in schema:
        parts = schema['$ref'].split('/')
        if parts[:2] != ['#', '$defs'] or len(parts) != 3:
            fail()
        return _validate(value, root['$defs'][parts[2]], root)
    kind = schema.get('type')
    valid_type = {'object': isinstance(value, dict), 'array': isinstance(value, list),
                  'string': isinstance(value, str), 'boolean': type(value) is bool,
                  'integer': type(value) in (int, float) and math.isfinite(value) and value == int(value)}
    if kind and not valid_type.get(kind, False):
        fail()
    if 'const' in schema and (value != schema['const'] or type(value) is bool and type(schema['const']) is not bool):
        fail()
    if 'enum' in schema and value not in schema['enum']:
        fail()
    if isinstance(value, dict):
        if any(key not in value for key in schema.get('required', [])):
            fail()
        props = schema.get('properties', {})
        for key, item in value.items():
            if key in props:
                _validate(item, props[key], root)
            elif schema.get('additionalProperties') is False:
                fail()
    if isinstance(value, list):
        if len(value) > schema.get('maxItems', SAFE_INTEGER):
            fail()
        if schema.get('uniqueItems') and len({json.dumps(v, sort_keys=True) for v in value}) != len(value):
            fail()
        for item in value:
            _validate(item, schema.get('items', {}), root)
    if isinstance(value, str):
        if not schema.get('minLength', 0) <= len(value) <= schema.get('maxLength', SAFE_INTEGER):
            fail()
        if 'pattern' in schema and not re.search(schema['pattern'], value):
            fail()
        if schema.get('format') == 'date-time' and not valid_date(value):
            fail()
        if schema.get('format') == 'uri' and not valid_uri(value):
            fail()
    if type(value) in (int, float) and not schema.get('minimum', -SAFE_INTEGER) <= value <= schema.get('maximum', SAFE_INTEGER):
        fail()
    for clause in schema.get('allOf', []):
        try:
            _validate(value, clause['if'], root)
        except ContractError:
            continue
        _validate(value, clause['then'], root)


def safe_path(value):
    if (not isinstance(value, str) or not value or '\\' in value or ':' in value or
            '%' in value or any(ord(c) < 32 or ord(c) == 127 for c in value) or
            any(part in ('', '.', '..') for part in value.split('/'))):
        fail()
    return value


def validate(name, value):
    bounded(value)
    if name not in SCHEMAS:
        fail()
    version_key = 'schema_version' if name in ('catalog', 'identity') else 'contract_version'
    if isinstance(value, dict) and version_key in value and type(value[version_key]) not in (int, float):
        fail()
    if isinstance(value, dict) and version_key in value and value[version_key] != 1:
        fail('incompatible_version')
    schema = SCHEMAS[name]
    _validate(value, schema, schema)
    if name == 'catalog':
        ids, paths, packs = set(), set(), set()
        for item in value['items']:
            path = safe_path(item['path'])
            if item['id'] in ids or path in paths:
                fail()
            ids.add(item['id']); paths.add(path)
            if item['publisher_sha256_verified'] and item.get('publisher_sha256') != item['sha256']:
                fail('integrity_failed')
        for pack in value['packs']:
            if pack['id'] in packs or any(i not in ids for i in pack['item_ids']):
                fail()
            packs.add(pack['id'])
    if name == 'operation':
        if value['state'] in ('cancelled', 'failed') and 'error' not in value:
            fail()
        if value['state'] == 'deleting' and value['kind'] != 'remove':
            fail()
        if 'temporary' in value:
            if value['temporary']['owner_operation_id'] != value['id']:
                fail()
            for path in value['temporary']['paths']:
                safe_path(path)
        if value.get('done_bytes', 0) > value.get('total_bytes', SAFE_INTEGER):
            fail()
        if value['state'] == 'completed' and value['kind'] in ('copy', 'download') and value.get('verified') is not True:
            fail('integrity_failed')
        if value['state'] in ('completed', 'cancelled', 'failed') and value['can_cancel']:
            fail()
    if name == 'identity':
        roots, libraries = set(), set()
        for library in value['libraries']:
            safe_path(library['root'])
            if library['root'] in roots or library['library_id'] in libraries:
                fail()
            roots.add(library['root']); libraries.add(library['library_id'])
            keys, ids, paths = set(), set(), set()
            for item in library['items']:
                safe_path(item['path'])
                if item['key'] in keys or item['id'] in ids or item['path'] in paths:
                    fail()
                keys.add(item['key']); ids.add(item['id']); paths.add(item['path'])
    return value

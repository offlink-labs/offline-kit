"""Version 1 package file inventory; integrity metadata, not publisher trust.

The schema has exactly schema_version, package_id, package_version,
source_commit, archive {name, bytes, sha256}, and files [{path, bytes, sha256}].
Legacy release reports remain separate. This module never installs a package.
"""
import json
import re
import unicodedata

SCHEMA_VERSION = 1
MAX_FILES = 20000
SHA256 = re.compile(r'[0-9a-f]{64}')
REVISION = re.compile(r'[0-9a-f]{40}')
IDENTIFIER = re.compile(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,127}')


def canonical_path(value):
    if (not isinstance(value, str) or not value or len(value.encode('utf-8')) > 4096
            or unicodedata.normalize('NFC', value) != value
            or any(ord(char) < 32 or ord(char) == 127 for char in value)
            or '\\' in value or ':' in value):
        raise ValueError('Invalid package path')
    parts = value.split('/')
    if any(not part or part in ('.', '..') or part.endswith((' ', '.'))
           or len(part.encode('utf-8')) > 255 for part in parts):
        raise ValueError('Noncanonical package path')
    return value


class InventoryPaths:
    """Reject aliases before callers write any archive member to disk."""
    def __init__(self):
        self.paths = set()
        self.directories = set()
        self.spellings = {}

    def add(self, name):
        name = canonical_path(name)
        parts = name.split('/')
        prefixes = ['/'.join(parts[:end]) for end in range(1, len(parts) + 1)]
        for prefix in prefixes:
            prior = self.spellings.get(prefix.casefold())
            if prior is not None and prior != prefix:
                raise ValueError('Case-colliding package path')
        if name in self.paths or name in self.directories or any(p in self.paths for p in prefixes[:-1]):
            raise ValueError('Duplicate or conflicting package path')
        self.paths.add(name)
        self.directories.update(prefixes[:-1])
        self.spellings.update((p.casefold(), p) for p in prefixes)
        return name


def _fields(value, names):
    if not isinstance(value, dict) or set(value) != set(names):
        raise ValueError('Unexpected package inventory fields')


def _content(value):
    if type(value['bytes']) is not int or not 0 <= value['bytes'] <= 2**63 - 1:
        raise ValueError('Invalid package byte count')
    if not isinstance(value['sha256'], str) or not SHA256.fullmatch(value['sha256']):
        raise ValueError('Invalid package SHA-256')


def validate(value):
    _fields(value, ('schema_version', 'package_id', 'package_version', 'source_commit', 'archive', 'files'))
    if type(value['schema_version']) is not int or value['schema_version'] != SCHEMA_VERSION:
        raise ValueError('Unsupported package inventory schema')
    for field in ('package_id', 'package_version'):
        if not isinstance(value[field], str) or not IDENTIFIER.fullmatch(value[field]):
            raise ValueError('Invalid package identity')
    if not isinstance(value['source_commit'], str) or not REVISION.fullmatch(value['source_commit']):
        raise ValueError('Invalid package source revision')
    archive = value['archive']
    _fields(archive, ('name', 'bytes', 'sha256'))
    canonical_path(archive['name'])
    if '/' in archive['name']:
        raise ValueError('Archive name must be a basename')
    _content(archive)
    files = value['files']
    if not isinstance(files, list) or not 0 < len(files) <= MAX_FILES:
        raise ValueError('Invalid package file count')
    paths = InventoryPaths()
    for item in files:
        _fields(item, ('path', 'bytes', 'sha256'))
        paths.add(item['path'])
        _content(item)
    return value


def build(*, files, archive, source_commit, package_version=None, package_id='offline-kit'):
    if not isinstance(files, dict) or not isinstance(source_commit, str):
        raise ValueError('Invalid package inventory inputs')
    for metadata in files.values():
        _fields(metadata, ('bytes', 'sha256'))
    return validate({'schema_version':SCHEMA_VERSION, 'package_id':package_id,
        'package_version':'revision-' + source_commit if package_version is None else package_version,
        'source_commit':source_commit, 'archive':archive,
        'files':[{'path':path, **metadata} for path, metadata in sorted(files.items())]})


def dumps(value):
    return json.dumps(validate(value), indent=2, sort_keys=True, ensure_ascii=False) + '\n'


def loads(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate package inventory field')
            result[key] = value
        return result
    return validate(json.loads(raw, object_pairs_hook=pairs))


def validate_against(value, *, files, archive, source_commit, package_version):
    """Bind supplied metadata to independent verification; grants no publisher trust."""
    supplied = validate(value)
    expected = build(files=files, archive=archive, source_commit=source_commit,
                     package_version=package_version)
    actual = dict(supplied, files=sorted(supplied['files'], key=lambda row: row['path']))
    if actual != expected:
        raise ValueError('Package inventory differs from the independently verified archive or release identity')
    return expected

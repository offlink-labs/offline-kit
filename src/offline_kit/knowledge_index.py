"""Read the Offlink directory offline. Never extract an archive or execute its SQLite."""
import datetime
import fcntl
import hashlib
import io
import json
import os
import re
import secrets
import stat
import zipfile
import zlib
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from scripts.storage import PinnedDirectory, StorageError
from .knowledge_index_seed import CATALOG, SHA256

MAX_UPLOAD = 16 * 1024 * 1024
MAX_JSON = 8 * 1024 * 1024
FOLDER = 'metadata/knowledge-index'
ACTIVE = 'current.json'
FIELDS = set('id name category subject kind access format finding source_url researched_on status provider'.split())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(condition):
    if not condition:
        raise ValueError('Invalid Offlink release')


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs))
    return obj


def decode(raw):
    check(len(raw) <= MAX_JSON)
    data = json.loads(raw.decode(), object_pairs_hook=unique)
    check(isinstance(data, dict))
    return data


def version(value):
    check(isinstance(value, str) and re.fullmatch(r'(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}', value))
    return tuple(map(int, value.split('.')))


def validate(raw):
    data = decode(raw)
    check(set(data) == {'schema_version','version','generated_at','categories','libraries'})
    check(type(data['schema_version']) is int and data['schema_version'] == 1)
    version(data['version'])
    datetime.datetime.strptime(data['generated_at'], '%Y-%m-%dT%H:%M:%SZ')
    subjects = {}
    check(isinstance(data['categories'], list) and 0 < len(data['categories']) <= 100)
    for c in data['categories']:
        check(isinstance(c, dict) and set(c) == {'id','name'} and re.fullmatch('[0-9]{2}', c['id']))
        check(c['id'] not in subjects and isinstance(c['name'], str) and 0 < len(c['name']) <= 256)
        subjects[c['id']] = c['name']
    ids = set()
    check(isinstance(data['libraries'], list) and 0 < len(data['libraries']) <= 10000)
    for row in data['libraries']:
        check(isinstance(row, dict) and set(row) == FIELDS)
        check(all(isinstance(v, str) and v.strip() and len(v) <= 4096 and '\0' not in v for v in row.values()))
        check(row['id'] not in ids and re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*', row['id']) and len(row['id']) <= 90)
        ids.add(row['id'])
        check(subjects.get(row['category']) == row['subject'] and row['status'] in ('discovered','reviewed'))
        check(row['kind'] in ('platform','collection','dataset','directory'))
        check(row['access'] in ('reader','server','download','review','referral'))
        datetime.date.fromisoformat(row['researched_on'])
        value = row['source_url']
        u = urlsplit(value)
        check(value.startswith('https://') and u.hostname and u.username is None and not u.fragment and u.port != 0
              and not re.search(r'[\s\\\x00-\x1f\x7f]', value))
    json.dumps(data, ensure_ascii=False).encode()
    return data


def parse_release(blob):
    check(0 < len(blob) <= MAX_UPLOAD)
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        entries = archive.infolist()
        names = {e.filename for e in entries}
        check(len(entries) == len(names) <= 10008 and sum(e.file_size for e in entries) <= 64 * 1024 * 1024)
        for e in entries:
            p = PurePosixPath(e.filename)
            check(e.filename == e.orig_filename == str(p) and not p.is_absolute() and '..' not in p.parts
                  and not any(s in e.filename for s in ('\\',':')) and not e.is_dir()
                  and not stat.S_ISLNK(e.external_attr >> 16) and not e.flag_bits & 1
                  and e.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
        check({'manifest.json','catalog.json','catalog.sqlite'} <= names)
        check(archive.getinfo('manifest.json').file_size <= MAX_JSON)
        manifest = decode(archive.read('manifest.json'))
        check(type(manifest['schema_version']) is int and manifest['schema_version'] == 1
              and isinstance(manifest['files'], dict) and set(manifest['files']) == names - {'manifest.json'})
        for name, spec in manifest['files'].items():
            check(type(spec['bytes']) is int and spec['bytes'] == archive.getinfo(name).file_size)
            h = hashlib.sha256()
            with archive.open(name) as stream:
                while chunk := stream.read(65536):
                    h.update(chunk)
            check(h.hexdigest() == spec['sha256'])
        check(archive.getinfo('catalog.json').file_size <= MAX_JSON)
        data = validate(archive.read('catalog.json'))
        check(data['version'] == manifest['version'] and data['generated_at'] == manifest['generated_at']
              and len(data['libraries']) == manifest['library_count'])
        return data


def seed():
    raw = CATALOG.encode()
    check(digest(raw) == SHA256)
    return validate(raw)


def current(root, identity):
    try:
        with PinnedDirectory(root, FOLDER, expected_identity=identity) as directory:
            with directory.open(ACTIVE, 'rb') as f:
                blob = f.read(MAX_JSON + 66)
            checksum, _, raw = blob.partition(b'\n')
            check(digest(raw).encode() == checksum)
            data = validate(raw)
            if version(data['version']) >= version(seed()['version']):
                return dict(data, origin='installed')
    except FileNotFoundError:
        pass
    except (ValueError, TypeError, KeyError, RecursionError):
        return dict(seed(), origin='recovery')
    return dict(seed(), origin='bundled')


def install(root, identity, data):
    with PinnedDirectory(root, FOLDER, create=True, expected_identity=identity) as directory:
        fd = directory.fds[-1]
        fcntl.flock(fd, fcntl.LOCK_EX)
        directory.check()
        if version(data['version']) <= version(current(root, identity)['version']):
            raise HTTPException(409, 'Only a newer catalog can replace this version.')
        raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()
        check(len(raw) <= MAX_JSON)
        temp = secrets.token_hex(16) + '.tmp'
        out = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(out, 'wb') as f:
                f.write(digest(raw).encode() + b'\n' + raw)
                f.flush()
                os.fsync(f.fileno())
            directory.replace(temp, ACTIVE)
        finally:
            directory.unlink(temp)


def register_knowledge_index(app, root, identity, require_write):
    @app.get('/api/knowledge-index')
    def listing():
        try:
            return current(root, identity)
        except (StorageError, OSError):
            raise HTTPException(503, 'Catalog storage unavailable. Check the workspace.') from None

    @app.post('/api/knowledge-index/{action}')
    async def update(action: str, request: Request):
        require_write(request)
        if action not in ('preview','apply'):
            raise HTTPException(404, 'Unknown catalog action.')
        buf = bytearray()
        async for part in request.stream():
            if len(buf) + len(part) > MAX_UPLOAD:
                raise HTTPException(413, 'Choose a Knowledge Index ZIP up to 16 MiB.')
            buf.extend(part)
        checksum = digest(buf)
        if action == 'apply' and checksum != request.headers.get('x-catalog-sha256'):
            raise HTTPException(409, 'The file changed. Preview the ZIP again.')
        try:
            data = await run_in_threadpool(parse_release, buf)
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError, zipfile.BadZipFile,
                RuntimeError, EOFError, zlib.error, OSError):
            raise HTTPException(400, 'Invalid or damaged Knowledge Index ZIP. Check the release and try again.') from None
        require_write(request)
        try:
            if action == 'apply':
                await run_in_threadpool(install, root, identity, data)
                return dict(data, origin='installed')
            live = await run_in_threadpool(current, root, identity)
        except (StorageError, OSError):
            raise HTTPException(503, 'Could not access catalog storage. Check the workspace and free space.') from None
        return dict(version=data['version'], generated_at=data['generated_at'], sha256=checksum,
                    count=len(data['libraries']), newer=version(data['version']) > version(live['version']))

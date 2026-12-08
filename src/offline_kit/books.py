"""Books is a read-only view of the catalog and existing reading memory."""

from contextlib import closing
import json
import os
from pathlib import Path, PurePosixPath
from posixpath import normpath
import sqlite3
from threading import BoundedSemaphore
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree
import zipfile

from fastapi import HTTPException, Query
from fastapi.responses import Response

from .mobi_metadata import mobi_metadata
from .reader import EXTENSIONS, MAX_BOOK_BYTES, book_version


def shelf(con, open_book, progress, query, in_progress, offset, limit):
    has_tags = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='book_tags'").fetchone()
    title_field = 't.title' if has_tags else 'NULL'
    author_field = 't.authors' if has_tags else 'NULL'
    join = ('LEFT JOIN book_tags t ON t.path=f.path AND t.size=f.size AND t.modified_ns=f.modified_ns'
            if has_tags else '')
    rows = con.execute(f'''SELECT f.id,f.path,f.name,f.kind,{title_field},{author_field} FROM files f {join}
        WHERE f.duplicate_of IS NULL AND (lower(f.path) LIKE '%.epub' OR lower(f.path) LIKE '%.mobi')
        ORDER BY coalesce(nullif({title_field},''),f.name) COLLATE NOCASE,f.id''')
    versions = {version: (rank, chapter, fraction) for rank, (version, _, chapter, fraction) in enumerate(progress)}
    saved_paths = {path for _, path, _, _ in progress if path}
    legacy = any(not path for _, path, _, _ in progress)
    terms = query.casefold().split()
    items, resume, resume_rank, matched, more = [], None, len(versions), 0, False
    for book_id, path, name, kind, title, credits in rows:
        title = title or Path(name).stem
        try:
            tags = json.loads(credits) if credits else []
        except (TypeError, ValueError):
            tags = []
        authors = [author for author in tags if isinstance(author, str)] if isinstance(tags, list) else []
        searchable = ' '.join((title, name, *authors)).casefold()
        matches = all(term in searchable for term in terms)
        has_progress = legacy or path in saved_paths
        if not (has_progress or (matches and not in_progress and not more)):
            continue
        record = {'path': path, 'kind': kind}
        try:
            with open_book(record) as (_, _, info):
                saved = versions.get(book_version(record, info)) if has_progress else None
        except HTTPException as exc:
            if exc.status_code == 503:
                raise
            continue
        format_name = Path(path).suffix[1:].upper()
        entry = {'id': book_id, 'title': title, 'authors': authors, 'format': format_name,
                 'chapter': saved[1] if saved else None, 'fraction': saved[2] if saved else None,
                 'cover_available': info.st_size <= MAX_BOOK_BYTES}
        if saved and saved[0] < resume_rank and info.st_size <= MAX_BOOK_BYTES:
            resume, resume_rank = entry, saved[0]
        if matches and (not in_progress or saved):
            if offset <= matched < offset + limit:
                items.append(entry)
            matched += 1
            more = matched > offset + limit
        if more and (resume_rank == 0 or not versions):
            break
    return {'items': items, 'resume': resume, 'next_offset': offset + limit if more else None}


def jpeg_dimensions(data):
    offset = 2
    frames = {0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf}
    while offset + 4 <= len(data) and data[offset] == 0xff:
        marker = data[offset + 1]
        if marker == 0xff:
            offset += 1
            continue
        segment = int.from_bytes(data[offset+2:offset+4], 'big')
        if marker in {0xda, 0xd9} or segment < 2 or offset + 2 + segment > len(data):
            break
        if marker in frames and segment >= 8:
            return tuple(int.from_bytes(data[start:start+2], 'big') for start in (offset + 7, offset + 5))
        offset += 2 + segment
    return 0, 0


def raster_cover(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n') and data[12:16] == b'IHDR':
        width, height = (int.from_bytes(data[start:start+4], 'big') for start in (16, 20))
        media = 'image/png'
    elif data.startswith(b'\xff\xd8'):
        width, height = jpeg_dimensions(data)
        media = 'image/jpeg'
    else:
        raise ValueError('Unsupported cover format')
    if not (0 < width <= 2000 and 0 < height <= 2000):
        raise ValueError('Cover dimensions exceed the reader budget')
    return data, media


def epub_cover(source):
    """Return one bounded raster cover from the EPUB's OPF metadata."""
    with zipfile.ZipFile(source) as archive:
        entries = archive.infolist()
        if len(entries) > 5000 or sum(entry.file_size for entry in entries) > 128 * 1024**2:
            raise ValueError('EPUB exceeds archive limits')

        def read(path, cap):
            entry = archive.getinfo(path)
            if entry.file_size > cap or entry.flag_bits & 1:
                raise ValueError('EPUB member unavailable or too large')
            with archive.open(entry) as stream:
                data = stream.read(cap + 1)
            if len(data) > cap:
                raise ValueError('EPUB member exceeds its limit')
            return data

        def xml(path):
            data = read(path, 512_000)
            if b'<!DOCTYPE' in data.upper() or b'\0' in data:
                raise ValueError('Unsupported EPUB metadata')
            return ElementTree.fromstring(data)

        descriptor = xml('META-INF/container.xml').find('.//{*}rootfile')
        if descriptor is None:
            raise ValueError('Missing EPUB package')
        package_path = descriptor.attrib['full-path']
        package = xml(package_path)
        legacy = package.find("{*}metadata/{*}meta[@name='cover']")
        legacy_id = legacy.get('content') if legacy is not None else None
        for item in package.findall('{*}manifest/{*}item'):
            if ('cover-image' not in item.get('properties', '').split()
                    and (legacy_id is None or item.get('id') != legacy_id)):
                continue
            address = urlsplit(item.attrib['href'])
            relative = PurePosixPath(unquote(address.path))
            path = PurePosixPath(normpath(str(PurePosixPath(package_path).parent / relative)))
            if (address.scheme or address.netloc or address.query or address.fragment or relative.is_absolute()
                    or not relative.parts or not path.parts or path.is_absolute() or path.parts[0] == '..'):
                break
            return raster_cover(read(str(path), 1024 * 1024))
    raise ValueError('No supported cover')


def register_books(app, connect, lookup, open_book, progress):
    cover_slots = BoundedSemaphore(4)
    @app.get('/api/books')
    def books(q: str = Query('', max_length=200), in_progress: bool = False,
              offset: int = Query(0, ge=0, le=1_000_000), limit: int = Query(24, ge=1, le=48)):
        saved = progress()
        with closing(connect()) as con:
            try:
                return shelf(con, open_book, saved, q, in_progress, offset, limit)
            except (sqlite3.Error, ValueError) as exc:
                raise HTTPException(503, 'Books catalog unavailable. Refresh the index and retry.') from exc

    @app.get('/api/items/{item_id}/book-cover')
    def cover(item_id: int):
        record = lookup(item_id)
        suffix = Path(record['path']).suffix.lower()
        if suffix in EXTENSIONS:
            with open_book(record) as (fd, _, before):
                if before.st_size <= MAX_BOOK_BYTES:
                    try:
                        with cover_slots, os.fdopen(os.dup(fd), 'rb') as source:
                            if suffix == '.epub':
                                data, media = epub_cover(source)
                            else:
                                _, _, image = mobi_metadata(source, cover=True)
                                data, media = raster_cover(image or b'')
                        if book_version(record, os.fstat(fd)) == book_version(record, before):
                            return Response(data, media_type=media, headers={
                                'Content-Security-Policy': "default-src 'none'; sandbox"})
                    except (KeyError, ValueError, OSError, ElementTree.ParseError, zipfile.BadZipFile,
                            NotImplementedError, RuntimeError):
                        pass
        raise HTTPException(404, 'Book cover unavailable')

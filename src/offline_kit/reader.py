"""Bounded, authenticated ebook delivery. Sources are never rewritten."""
import hashlib
import io
import os
from pathlib import Path
import zipfile
from typing import Literal
from fastapi import HTTPException, Request
from fastapi.responses import Response, FileResponse
from pydantic import BaseModel, Field

MAX_BOOK_BYTES = 32 * 1024 * 1024
EXTENSIONS = {'.epub', '.mobi'}

class ReaderPreferences(BaseModel):
    theme: Literal['light', 'sepia', 'dark'] = 'light'
    flow: Literal['paginated', 'scrolled'] = 'paginated'
    fontSize: int = Field(default=20, ge=14, le=32)
    lineHeight: float = Field(default=1.6, ge=1.2, le=2.2)
    width: int = Field(default=720, ge=440, le=960)

class Bookmark(BaseModel):
    location: str = Field(max_length=4096, min_length=1)
    label: str = Field(max_length=300)

class ReadingState(BaseModel):
    version: str = Field(pattern=r'^[a-f0-9]{64}$')
    location: str = Field(default='', max_length=4096)
    bookmarks: list[Bookmark] = Field(default_factory=list, max_length=100)
    preferences: ReaderPreferences = Field(default_factory=ReaderPreferences)

def book_version(record, st):
    value = f"{record['path']}:{st.st_dev}:{st.st_ino}:{st.st_size}:{st.st_mtime_ns}"
    return hashlib.sha256(value.encode()).hexdigest()

def validate_book(data, suffix):
    if suffix == '.epub':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                if (len(entries) > 5000 or sum(entry.file_size for entry in entries) > 128*1024*1024
                        or any(entry.file_size > 16*1024*1024 or entry.flag_bits & 1 for entry in entries)):
                    raise HTTPException(413, 'Book exceeds the embedded reader limits. Try Calibre.')
                if 'META-INF/container.xml' not in archive.namelist():
                    raise ValueError('Missing EPUB container')
        except (zipfile.BadZipFile, ValueError):
            raise HTTPException(415, 'This EPUB is damaged or unsupported. Try Calibre.') from None
    elif len(data) < 86 or data[60:68] != b'BOOKMOBI':
        raise HTTPException(415, 'This MOBI is damaged or unsupported. Try Calibre.')
    else:
        first_record = int.from_bytes(data[78:82], 'big')
        if first_record + 16 > len(data):
            raise HTTPException(415, 'This MOBI is damaged or unsupported. Try Calibre.')
        if int.from_bytes(data[first_record+12:first_record+14], 'big'):
            raise HTTPException(415, 'Protected MOBI books cannot be opened in the embedded reader.')

def register_reader(app, root, identity, item_file, lookup, require_write, memory_call, memory, static_dir):
    def checked(record):
        if Path(record['path']).suffix.lower() not in EXTENSIONS:
            raise HTTPException(415, 'Embedded reading supports EPUB and MOBI only')
        return item_file(root, identity, record['path'], record['kind'])

    @app.get('/reader')
    def reader_shell(request: Request):
        page = static_dir / 'reader.html'
        if not page.is_file():
            raise HTTPException(503, 'Reader bundle is missing. Rebuild the UI.')
        return FileResponse(page, headers={'Content-Security-Policy': f"frame-ancestors http://localhost:{request.url.port or 80} http://127.0.0.1:{request.url.port or 80}; sandbox allow-scripts allow-same-origin", 'Referrer-Policy':'no-referrer'})

    @app.get('/api/items/{item_id}/book')
    def book(item_id: int, version: str):
        record = lookup(item_id)
        with checked(record) as (fd, _, st):
            if version != book_version(record, st):
                raise HTTPException(409, 'This book changed. Close and reopen it.')
            if st.st_size > MAX_BOOK_BYTES:
                raise HTTPException(413, 'Book exceeds the 32 MB embedded reader limit. Try Calibre.')
            chunks, size = [], 0
            while chunk := os.read(fd, min(1024*1024, MAX_BOOK_BYTES + 1 - size)):
                chunks.append(chunk); size += len(chunk)
                if size > MAX_BOOK_BYTES:
                    raise HTTPException(413, 'Book is too large. Try Calibre.')
            if book_version(record, os.fstat(fd)) != version:
                raise HTTPException(409, 'This book changed. Close and reopen it.')
        data = b''.join(chunks)
        validate_book(data, Path(record['path']).suffix.lower())
        return Response(data, media_type='application/octet-stream', headers={'Content-Disposition':'attachment', 'Content-Security-Policy':"default-src 'none'; sandbox"})

    @app.get('/api/items/{item_id}/reading-state')
    def state(item_id: int):
        record = lookup(item_id)
        with checked(record) as (_, _, st):
            version = book_version(record, st)
        saved = memory_call(memory.reading_state, version)
        return {'version':version, 'location':'', 'bookmarks':[], 'preferences':ReaderPreferences().model_dump(), **(saved or {})}

    @app.put('/api/items/{item_id}/reading-state')
    def save_state(item_id: int, state: ReadingState, request: Request):
        require_write(request)
        record = lookup(item_id)
        with checked(record) as (_, _, st):
            if state.version != book_version(record, st):
                raise HTTPException(409, 'This book changed. Close and reopen it.')
        memory_call(memory.save_reading_state, state.version, state.model_dump())
        return {'status':'saved'}

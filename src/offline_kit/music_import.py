"""Atomic, descriptor-relative upload of a user-selected library file."""
import errno
from hashlib import sha256
import os
from pathlib import Path
import secrets
from urllib.parse import unquote

from fastapi import HTTPException
from scripts.storage import PinnedDirectory, StorageError


def music_subfolder(header):
    if not header:
        return ''
    try:
        value = unquote(header, errors='strict')
    except UnicodeError as exc:
        raise HTTPException(400, 'Invalid music folder name') from exc
    parts = value.split('/')
    if len(value) > 1024 or len(parts) > 16 or any(
        not part or part.startswith('.') or '\\' in part or
        any(ord(c) < 32 for c in part) or len(part.encode()) > 240 for part in parts
    ):
        raise HTTPException(400, 'Choose a folder inside the Music library')
    return '/' + '/'.join(parts)


async def copy_upload(root, identity, folder, filename, request, expected, max_bytes):
    temp = '.' + secrets.token_hex(16) + '.upload.part'
    total = 0
    digest = sha256()
    try:
        with PinnedDirectory(root, folder, create=True, expected_identity=identity) as directory:
            parent = directory.fds[-1]
            if directory.exists(filename):
                raise HTTPException(409, 'A file with that name already exists; rename the selected file and retry')
            space = os.fstatvfs(parent)
            if expected is not None and expected + 64 * 1024**2 > space.f_bavail * space.f_frsize:
                raise HTTPException(507, 'Not enough free SSD space for this file')
            fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
            try:
                with os.fdopen(fd, 'wb') as output:
                    async for chunk in request.stream():
                        total += len(chunk)
                        if total > max_bytes:
                            raise HTTPException(413, 'Uploaded file exceeds the size limit')
                        if expected is not None and total > expected:
                            raise HTTPException(413, 'Uploaded file exceeds its declared size')
                        directory.check()
                        space = os.fstatvfs(parent)
                        if space.f_bavail * space.f_frsize < len(chunk) + 16 * 1024**2:
                            raise HTTPException(507, 'Not enough free SSD space')
                        output.write(chunk)
                        digest.update(chunk)
                    if not total or (expected is not None and total != expected):
                        raise HTTPException(400, 'Upload was empty or incomplete')
                    output.flush()
                    os.fsync(output.fileno())
                directory.check()
                os.link(temp, filename, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
            finally:
                os.unlink(temp, dir_fd=parent)
    except FileExistsError as exc:
        raise HTTPException(409, 'A file with that name already exists; rename the selected file and retry') from exc
    except (StorageError, OSError) as exc:
        if getattr(exc, 'errno', None) == errno.ENOSPC:
            raise HTTPException(507, 'Not enough free SSD space') from exc
        raise HTTPException(503, 'Could not safely copy the file to the SSD') from exc
    return {'status': 'copied', 'path': str(Path(folder) / filename), 'bytes': total, 'sha256': digest.hexdigest()}

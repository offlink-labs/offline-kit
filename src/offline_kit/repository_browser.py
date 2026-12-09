"""Explicit local repository discovery and bounded, no-execution SSD copies."""
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import shutil
import stat
import subprocess
import threading
import time

from fastapi import HTTPException, Request
from file_types import TEXT_EXTENSIONS, TEXT_NAMES, private_file, private_directory
from pydantic import BaseModel, Field
from typing import Literal

SKIP = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', 'Library',
        '.Trash', '.cache', '.ssh', '.aws', '.gnupg', 'credentials', 'secrets',
        'dist', 'build', '.next'}
ROOTS = ('knowledge/repos', 'repositories', 'projects')
MAX_BYTES = 2_000_000_000
MAX_FILES = 100_000
ROOT = Path(__file__).resolve().parents[2]


def choose_local_folder():
    """Open a native folder chooser without scanning or importing its selection."""
    try:
        result = subprocess.run(
            ['/usr/bin/osascript', str(ROOT / 'scripts/mac_choose_folder.applescript')],
            check=True, capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise HTTPException(503, 'The macOS folder browser is unavailable') from None
    return result.stdout.rstrip('\n')


@contextmanager
def directory(path):
    """Walk every ancestor without following symlinks, including on the host."""
    path = Path(os.path.abspath(path))
    fd = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        yield fd
    finally:
        os.close(fd)


def _exists(fd, name):
    try:
        os.stat(name, dir_fd=fd, follow_symlinks=False)
        return True
    except FileNotFoundError:
        return False


def marker(fd):
    try:
        mode = os.stat('.git', dir_fd=fd, follow_symlinks=False).st_mode
        return 'repository' if stat.S_ISDIR(mode) else 'worktree' if stat.S_ISREG(mode) else None
    except OSError:
        return None


def discover(base, excluded=(), limit=20_000):
    results, warnings = [], set()
    deadline = time.monotonic() + 5
    pending = [(Path(base), 0)]
    visited = 0
    while pending:
        if visited >= limit or time.monotonic() >= deadline or len(results) >= 500:
            warnings.add('Scan limit reached. Choose a smaller folder to find more repositories.')
            break
        path, depth = pending.pop()
        if any(path == other or other in path.parents for other in excluded):
            continue
        visited += 1
        try:
            with directory(path) as fd:
                if _exists(fd, '.copy-in-progress') or _exists(fd, '.clone-in-progress'):
                    continue
                kind = marker(fd)
                if kind:
                    st = os.fstat(fd)
                    results.append({'name': path.name, 'path': str(path), 'kind': kind,
                                    'identity': (st.st_dev, st.st_ino)})
                    continue
                if depth >= 8:
                    warnings.add('Depth limit reached. Choose a deeper folder to continue.')
                    continue
                with os.scandir(fd) as entries:
                    for index, entry in enumerate(entries):
                        if index >= limit or len(pending) >= limit or time.monotonic() >= deadline:
                            warnings.add('Scan limit reached. Choose a smaller folder to find more repositories.')
                            break
                        if entry.name not in SKIP and not entry.name.startswith('.') and entry.is_dir(follow_symlinks=False):
                            pending.append((path / entry.name, depth + 1))
        except OSError:
            warnings.add('Some folders could not be read or were symbolic links.')
    return sorted(results, key=lambda item: item['path'].casefold()), sorted(warnings)


class ScanRequest(BaseModel):
    path: str = Field(default='~', max_length=4096)


class CopyRequest(BaseModel):
    token: str = Field(max_length=100)
    name: str = Field(min_length=1, max_length=120)


def copy_tree(source_fd, target_fd, budget, guard, depth=0):
    if depth > 100:
        raise HTTPException(400, 'Repository nesting is too deep to copy.')
    with os.scandir(source_fd) as entries:
        for entry in entries:
            guard()
            budget[1] += 1
            if budget[1] > MAX_FILES:
                raise HTTPException(413, 'Repository exceeds the 100,000-entry copy limit.')
            info = entry.stat(follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                os.mkdir(entry.name, mode=0o700, dir_fd=target_fd)
                child_source = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=source_fd)
                child_target = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=target_fd)
                try:
                    copy_tree(child_source, child_target, budget, guard, depth + 1)
                finally:
                    os.close(child_source)
                    os.close(child_target)
            elif stat.S_ISREG(info.st_mode):
                source = os.open(entry.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=source_fd)
                try:
                    before = os.fstat(source)
                    if not stat.S_ISREG(before.st_mode):
                        raise HTTPException(400, 'Source changed during copy. Retry when it is idle.')
                    target = os.open(entry.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                     0o700 if before.st_mode & 0o111 else 0o600, dir_fd=target_fd)
                    try:
                        while chunk := os.read(source, 1024 * 1024):
                            budget[0] += len(chunk)
                            if budget[0] > MAX_BYTES:
                                raise HTTPException(413, 'Repository exceeds the 2 GB copy limit.')
                            if os.fstatvfs(target_fd).f_bavail * os.fstatvfs(target_fd).f_frsize < len(chunk) + 64 * 1024 * 1024:
                                raise HTTPException(507, 'Not enough free SSD space.')
                            guard()
                            view = memoryview(chunk)
                            while view:
                                view = view[os.write(target, view):]
                        os.fsync(target)
                    finally:
                        os.close(target)
                    after = os.fstat(source)
                    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                        raise HTTPException(409, 'Source changed during copy. Retry when it is idle.')
                finally:
                    os.close(source)
            else:
                raise HTTPException(400, 'This repository contains symbolic links or special files. Copy a self-contained repository without links.')


def register_repositories(app, root, guard, require_write):
    tokens = {}
    lock = threading.Lock()

    @app.get('/api/repositories')
    def repositories(scope: Literal["folder", "all"] = "folder"):
        guard()
        from .repository_library import CloneFailure, records as repository_records
        try:
            managed = {record['path']: record for record in repository_records(root).values()}
        except CloneFailure as exc:
            raise HTTPException(503, str(exc)) from None
        items, warnings = [], []
        for relative in (ROOTS if scope == "all" else ROOTS[:1]):
            base = root / relative
            if not base.exists():
                continue
            found, notices = discover(base)
            warnings.extend(notices)
            for item in found:
                item.pop('identity')
                item['path'] = str(Path(item['path']).relative_to(root))
                item.update({key: value for key, value in managed.get(item['path'], {}).items()
                             if key != 'path'})
                items.append(item)
        return {'items': items, 'warnings': sorted(set(warnings))}

    @app.get('/api/repositories/files')
    def files(repo: str, path: str = ''):
        guard()
        repo_parts = Path(repo).parts
        parts = Path(path).parts
        if (not any(repo.startswith(base + '/') for base in ROOTS) or
                Path(repo).is_absolute() or '..' in repo_parts or '.git' in repo_parts or
                Path(path).is_absolute() or '..' in parts or
                any(part == '.git' or private_file(part) or private_directory(part) for part in parts)):
            raise HTTPException(400, 'Choose a file inside an SSD repository.')
        try:
            with directory(root / repo) as repo_fd:
                if (not marker(repo_fd) or _exists(repo_fd, '.copy-in-progress') or
                        _exists(repo_fd, '.clone-in-progress')):
                    raise HTTPException(404, 'Repository is unavailable.')
            target = root / repo / path
            if target.is_dir():
                with directory(target) as fd:
                    entries = []
                    with os.scandir(fd) as listing:
                        for entry in listing:
                            if (entry.name == '.git' or entry.name == '.DS_Store' or private_file(entry.name) or
                                    private_directory(entry.name) or entry.is_symlink()):
                                continue
                            is_dir = entry.is_dir(follow_symlinks=False)
                            if not is_dir and not entry.is_file(follow_symlinks=False):
                                continue
                            if not is_dir and Path(entry.name).suffix.lower() not in TEXT_EXTENSIONS and entry.name.lower() not in TEXT_NAMES:
                                continue
                            entries.append({'name': entry.name, 'directory': is_dir,
                                'preview': not is_dir and (Path(entry.name).suffix.lower() in TEXT_EXTENSIONS or entry.name.lower() in TEXT_NAMES)})
                            if len(entries) >= 2000:
                                break
                    return {'entries': sorted(entries, key=lambda item: (not item['directory'], item['name'].casefold())),
                            'limited': len(entries) >= 2000}
            if target.suffix.lower() not in TEXT_EXTENSIONS and target.name.lower() not in TEXT_NAMES:
                raise HTTPException(400, 'Preview is not supported for this file type.')
            with directory(target.parent) as fd:
                source = os.open(target.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                try:
                    info = os.fstat(source)
                    if not stat.S_ISREG(info.st_mode):
                        raise HTTPException(400, 'Not a regular file.')
                    content = os.read(source, 64_001)
                finally:
                    os.close(source)
            if b'\0' in content:
                raise HTTPException(400, 'Binary files cannot be previewed as text.')
            return {'text': content[:64_000].decode('utf-8', errors='replace'), 'truncated': len(content) > 64_000}
        except OSError:
            raise HTTPException(404, 'File or repository is unavailable or unsafe.') from None

    @app.post('/api/repositories/discover')
    def scan(data: ScanRequest, request: Request):
        require_write(request)
        base = Path(os.path.abspath(os.path.expanduser(data.path.strip())))
        try:
            with directory(base):
                pass
        except OSError:
            raise HTTPException(400, 'Choose an accessible folder on this computer (not a symbolic link).') from None
        found, warnings = discover(base, excluded=[root / part for part in ROOTS])
        with lock:
            tokens.clear()
            for item in found:
                token = secrets.token_urlsafe(24)
                tokens[token] = (Path(item['path']), item.pop('identity'), time.monotonic())
                item['token'] = token
        return {'items': found, 'warnings': warnings}

    @app.post('/api/repositories/browse')
    def browse(request: Request):
        require_write(request)
        selected = choose_local_folder()
        if not selected:
            return {'cancelled': True}
        base = Path(os.path.abspath(selected))
        try:
            with directory(base):
                pass
        except OSError:
            raise HTTPException(400, 'Choose an accessible folder on this computer (not a symbolic link).') from None
        return {'cancelled': False, 'path': str(base)}

    @app.post('/api/repositories/copy', status_code=201)
    def copy(data: CopyRequest, request: Request):
        require_write(request)
        name = data.name.strip()
        if (not name or name in {'.', '..'} or name.startswith('.') or '/' in name or '\\' in name or
                any(ord(char) < 32 for char in name)):
            raise HTTPException(400, 'Choose a folder name without slashes or leading dots.')
        with lock:
            record = tokens.get(data.token)
        if record is None or time.monotonic() - record[2] > 1800:
            raise HTTPException(409, 'Scan again before copying this repository.')
        source_path, identity, _ = record
        try:
            with directory(source_path) as source_fd, directory(root) as root_fd:
                st = os.fstat(source_fd)
                if (st.st_dev, st.st_ino) != identity:
                    raise HTTPException(409, 'Source changed. Scan again.')
                if marker(source_fd) != 'repository':
                    raise HTTPException(400, 'Linked worktrees must be made into a standalone repository before copying.')
                # Alternates and common directories leave a copy dependent on the host.
                for relative in ('.git/objects/info/alternates', '.git/commondir'):
                    if (source_path / relative).exists():
                        raise HTTPException(400, 'This repository depends on external Git storage. Make a standalone copy first.')
                parent = root_fd
                opened = []
                try:
                    for part in ('knowledge', 'repos'):
                        try:
                            os.mkdir(part, mode=0o700, dir_fd=parent)
                        except FileExistsError:
                            pass
                        parent = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                        opened.append(parent)
                        if os.fstat(parent).st_dev != os.fstat(root_fd).st_dev:
                            raise HTTPException(400, 'Repository destination must remain on the SSD.')
                    destination = root / 'knowledge/repos' / name
                    if destination == source_path or source_path in destination.parents:
                        raise HTTPException(400, 'Choose a source outside the destination folder.')
                    # Reserve the final name without replacing anything; hide incomplete contents.
                    try:
                        os.mkdir(name, mode=0o700, dir_fd=parent)
                    except FileExistsError:
                        raise HTTPException(409, 'That folder already exists on the SSD. Choose another name.') from None
                    target_fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                    try:
                        os.mkdir('.copy-in-progress', dir_fd=target_fd)
                        budget = [0, 0]
                        parent_identity = os.fstat(parent)
                        def copy_guard():
                            guard()
                            with directory(root / 'knowledge/repos') as current:
                                current_info = os.fstat(current)
                                if (current_info.st_dev, current_info.st_ino) != (parent_identity.st_dev, parent_identity.st_ino):
                                    raise HTTPException(409, 'Destination changed during copy. Reconnect the SSD and retry.')
                        copy_tree(source_fd, target_fd, budget, copy_guard)
                        copy_guard()
                        os.rmdir('.copy-in-progress', dir_fd=target_fd)
                    except BaseException:
                        # Delete only the newly reserved copy through its pinned parent.
                        shutil.rmtree(name, dir_fd=parent)
                        raise
                    finally:
                        os.close(target_fd)
                finally:
                    for fd in reversed(opened):
                        os.close(fd)
        except OSError:
            raise HTTPException(400, 'Copy could not finish. Check folder permissions, links, and SSD availability.') from None
        return {'path': f'knowledge/repos/{name}', 'bytes': budget[0], 'files': budget[1]}

    return repositories

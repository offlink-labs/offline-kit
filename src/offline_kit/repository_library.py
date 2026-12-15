"""Managed remote repository clones and their local catalog state."""
from __future__ import annotations

import os
from pathlib import Path
import re
import secrets
import selectors
import signal
import shutil
import socket
import sqlite3
import stat
import subprocess
import time
from urllib.parse import urlsplit
from contextlib import closing

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, Field

from .repository_browser import ROOTS, directory, marker
from .catalog_writer import open_catalog
from .paths import PathError, checkout_guard, writer_paths
from scripts.storage import StorageError

MAX_BYTES = 2_000_000_000
MAX_FILES = 100_000
MAX_CLONE_SECONDS = 180
NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$')
ALLOWED_HOSTS = {'github.com', 'gitlab.com', 'codeberg.org', 'bitbucket.org'}
REPOSITORY_SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'


class CloneRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)
    name: str | None = Field(default=None, max_length=80)
    commit: str | None = Field(default=None, max_length=64)
    confirm: bool = False


class OpenRepositoryRequest(BaseModel):
    path: str = Field(min_length=1, max_length=4096)
    application: str = Field(min_length=1, max_length=80)


class CloneFailure(RuntimeError):
    """An actionable message safe to return to the local UI."""


def register_repository_open_route(app, root: Path, guard, require_write, file_reference,
                                   configured_apps, app_available, app_metadata):
    def repository_apps():
        items = []
        for key, path in configured_apps().items():
            metadata = app_metadata.get('apps', {}).get(key, {})
            if metadata.get('repository_open') is True:
                items.append({'id': key, 'name': metadata.get('name', key),
                              'available': bool(app_available(path))})
        return items

    @app.get('/api/repositories/open/apps')
    def get_repository_apps(request: Request):
        guard()
        return {'items': repository_apps()}

    @app.post('/api/repositories/open')
    def open_repository(data: OpenRepositoryRequest, request: Request):
        require_write(request)
        guard()
        value = data.path
        parts = value.split('/')
        if (value.startswith('/') or '\\' in value or any(part in {'', '.', '..'} for part in parts) or
                not any(value.startswith(base + '/') for base in ROOTS)):
            raise HTTPException(400, 'Choose a repository listed on the SSD.')
        try:
            with directory(root / value) as repo_fd:
                if marker(repo_fd) not in {'repository', 'worktree'}:
                    raise HTTPException(404, 'Repository is unavailable.')
                for marker_name in ('.copy-in-progress', '.clone-in-progress'):
                    try:
                        os.stat(marker_name, dir_fd=repo_fd, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    raise HTTPException(404, 'Repository is unavailable.')
                repo_reference = file_reference(repo_fd)
        except OSError:
            raise HTTPException(404, 'Repository is unavailable or unsafe.') from None

        selected = next((entry for entry in repository_apps() if entry['id'] == data.application), None)
        if selected is None:
            raise HTTPException(400, 'Choose a registered IDE or coding app.')
        if not selected['available']:
            raise HTTPException(409, 'This app is not installed or configured. Set it up in Library → Apps.')
        app_path = Path(configured_apps()[data.application])
        try:
            with directory(app_path) as app_fd:
                app_reference = file_reference(app_fd)
        except OSError:
            raise HTTPException(400, 'The selected application is unavailable or unsafe.') from None
        try:
            subprocess.run(
                ['/usr/bin/osascript', '-l', 'JavaScript',
                 str(REPOSITORY_SCRIPTS / 'mac_open_folder_in_app.js'),
                 str(app_reference), str(repo_reference)],
                check=True, timeout=90, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise HTTPException(503, 'The selected application could not open this repository.') from None
        return {'cancelled': False, 'application': selected['name']}


def normalize_remote(value: str) -> str:
    value = value.strip()
    try:
        parsed = urlsplit(value)
        host = parsed.hostname.lower() if parsed.hostname else ''
        port = parsed.port
    except ValueError:
        raise ValueError('Enter a valid HTTPS repository URL.') from None
    if (parsed.scheme != 'https' or host not in ALLOWED_HOSTS or port is not None or
            parsed.username or parsed.password or parsed.query or parsed.fragment or
            not parsed.path.startswith('/') or '%' in parsed.path or '\\' in parsed.path or
            any(ord(char) < 32 for char in value)):
        raise ValueError('Use a public HTTPS repository URL from GitHub, GitLab, Codeberg, or Bitbucket.')
    parts = parsed.path.strip('/').split('/')
    if len(parts) < 2 or any(part in {'', '.', '..', '-'} for part in parts):
        raise ValueError('Enter a repository URL, not an issue, file, or profile URL.')
    if host != 'gitlab.com' and len(parts) != 2:
        raise ValueError('Enter a repository URL, not an issue, file, or profile URL.')
    if host == 'gitlab.com' and parts[-1].lower() in {'issues', 'merge_requests', 'tree', 'blob', 'commit', 'commits'}:
        raise ValueError('Enter a repository URL, not an issue, file, or profile URL.')
    if parts[-1].endswith('.git'):
        parts[-1] = parts[-1][:-4]
    if any(not re.fullmatch(r'[A-Za-z0-9_.-]+', part) for part in parts):
        raise ValueError('Repository URL contains an unsupported path.')
    return f'https://{host}/' + '/'.join(parts) + '.git'


def repository_name(url: str, requested: str | None) -> str:
    name = (requested or url.rstrip('/').rsplit('/', 1)[-1].removesuffix('.git')).strip()
    if not NAME_RE.fullmatch(name) or name in {'.', '..'} or name.startswith('.'):
        raise ValueError('Choose a folder name using letters, numbers, dots, underscores, or hyphens.')
    return name


def validate_commit(value: str | None) -> str | None:
    if value is None:
        return None
    commit = value.strip().lower()
    if not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', commit):
        raise ValueError('A pinned commit must be a full 40- or 64-character hexadecimal ID.')
    return commit


def _catalog(root: Path, *, paths=None):
    try:
        if paths is None:
            paths = writer_paths(root, checkout_guard(root))
        if not root.samefile(paths.resolve('workspace')):
            raise PathError('conflicting_roots')
        con = open_catalog(paths)
    except (PathError, StorageError, OSError) as exc:
        raise CloneFailure('The SSD catalog location is unsafe.') from exc
    try:
        con.execute('''CREATE TABLE IF NOT EXISTS repo_library (
        repository_id TEXT PRIMARY KEY, path TEXT NOT NULL UNIQUE,
        source_kind TEXT NOT NULL, source_url TEXT, commit_hash TEXT,
        shallow INTEGER NOT NULL DEFAULT 0, bytes INTEGER NOT NULL DEFAULT 0,
        acquisition_status TEXT NOT NULL, indexing_status TEXT NOT NULL DEFAULT 'not_indexed',
        acquired_at REAL NOT NULL, error TEXT)''')
    except BaseException:
        con.close()
        raise
    return con


def records(root: Path) -> dict[str, dict]:
    if not (root / 'index' / 'catalog.sqlite').exists():
        return {}
    try:
        with closing(_catalog(root)) as con:
            return {row[0]: {'repository_id': row[0], 'path': row[1], 'source_kind': row[2],
                'source_url': row[3], 'commit': row[4], 'shallow': bool(row[5]), 'bytes': row[6],
                'acquisition_status': row[7], 'indexing_status': row[8], 'acquired_at': row[9], 'error': row[10]}
                for row in con.execute('SELECT repository_id,path,source_kind,source_url,commit_hash,shallow,bytes,'
                    'acquisition_status,indexing_status,acquired_at,error FROM repo_library')}
    except sqlite3.Error as exc:
        raise CloneFailure('The local repository catalog is unavailable. Retry after checking the SSD.') from exc


def by_id(root: Path, repository_id: str) -> dict | None:
    return next((item for item in records(root).values() if item['repository_id'] == repository_id), None)


def set_index_status(root: Path, repository_id: str | None, status: str, error: str | None = None, *, paths=None):
    try:
        with closing(_catalog(root, paths=paths)) as con, con:
            if repository_id:
                con.execute('UPDATE repo_library SET indexing_status=?, error=? WHERE repository_id=?',
                            (status, error, repository_id))
            else:
                con.execute('UPDATE repo_library SET indexing_status=?, error=? WHERE acquisition_status="ready"',
                            (status, error))
            if paths:
                paths.check()
    except sqlite3.Error:
        pass


def _safe_dirs(root: Path):
    root_info = os.lstat(root)
    if not stat.S_ISDIR(root_info.st_mode):
        raise CloneFailure('The SSD repository root is unavailable.')
    current = root
    for name in ('knowledge', 'repos'):
        current = current / name
        try:
            os.mkdir(current, 0o700)
        except FileExistsError:
            pass
        info = os.lstat(current)
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_dev != root_info.st_dev:
            raise CloneFailure('Repository storage must stay inside the mounted SSD.')
    return current


def _git_env():
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    env.update({'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
                'GIT_TERMINAL_PROMPT': '0', 'GIT_ASKPASS': '/usr/bin/false',
                'GIT_ALLOW_PROTOCOL': 'https', 'GIT_LFS_SKIP_SMUDGE': '1'})
    return env


def _require_public_addresses(url: str):
    host = urlsplit(url).hostname
    try:
        answers = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        addresses = {answer[4][0] for answer in answers}
        if not addresses or any(not __import__('ipaddress').ip_address(value).is_global for value in addresses):
            raise CloneFailure('Repository host did not resolve to a public address.')
    except (OSError, ValueError):
        raise CloneFailure('Repository host could not be resolved. Check the network and retry.') from None


def _git(*args, cwd=None, timeout=15):
    executable = shutil.which('git')
    if not executable:
        raise CloneFailure('Git is not installed. Install Git, then retry.')
    try:
        result = subprocess.run([executable, '-c', 'protocol.allow=never', '-c', 'protocol.https.allow=always',
                                 '-c', 'http.followRedirects=false', '-c', 'credential.helper=',
                                 '-c', 'core.hooksPath=/dev/null', *map(str, args)],
            cwd=cwd, env=_git_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise CloneFailure('Git verification timed out. Check the SSD and retry.') from None
    except OSError:
        raise CloneFailure('Git could not run. Check the local installation and retry.') from None
    if result.returncode:
        raise CloneFailure('Git could not verify the cloned repository. Retry the acquisition.')
    return result.stdout.strip()


def _stop_clone_process(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()


def _tree_size(path: Path):
    size = files = 0
    for base, dirs, names in os.walk(path, followlinks=False):
        dirs[:] = [name for name in dirs if not (Path(base) / name).is_symlink()]
        for name in names:
            child = Path(base) / name
            info = os.lstat(child)
            files += 1
            if files > MAX_FILES:
                raise CloneFailure('Repository exceeds the 100,000-file alpha limit.')
            if stat.S_ISREG(info.st_mode):
                size += info.st_size
                if size > MAX_BYTES:
                    raise CloneFailure('Repository exceeds the 2 GB alpha storage limit.')
    return size, files


def _run_clone(url: str, stage: Path, cancel, progress, guard):
    executable = shutil.which('git')
    if not executable:
        raise CloneFailure('Git is not installed. Install Git, then retry.')
    command = [executable, '-c', 'protocol.allow=never', '-c', 'protocol.https.allow=always',
        '-c', 'http.followRedirects=false',
        '-c', 'credential.helper=', '-c', 'core.hooksPath=/dev/null', 'clone', '--depth=1',
        '--no-tags', '--no-recurse-submodules', '--progress', '--', url, str(stage)]
    try:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE, env=_git_env(), bufsize=0, start_new_session=True)
    except OSError:
        raise CloneFailure('Git could not start. Check the local installation and retry.') from None
    selector = selectors.DefaultSelector()
    selector.register(process.stderr, selectors.EVENT_READ)
    deadline = time.monotonic() + MAX_CLONE_SECONDS
    last_measure = 0.0
    percentage = 0
    try:
        while process.poll() is None:
            guard()
            if cancel.is_set():
                _stop_clone_process(process)
                raise CloneFailure('Clone cancelled.')
            if time.monotonic() > deadline:
                _stop_clone_process(process)
                raise CloneFailure('Clone timed out. Check the network and retry.')
            for key, _ in selector.select(timeout=.15):
                chunk = os.read(key.fd, 4096)
                if chunk:
                    matches = re.findall(rb'([0-9]{1,3})%', chunk)
                    if matches:
                        percentage = max(percentage, min(90, int(matches[-1]) * 9 // 10))
                        progress(percentage)
            if time.monotonic() - last_measure >= 1 and stage.exists():
                size, _ = _tree_size(stage)
                if size > MAX_BYTES:
                    _stop_clone_process(process)
                    raise CloneFailure('Repository exceeds the 2 GB alpha storage limit.')
                last_measure = time.monotonic()
        for key, _ in selector.select(timeout=0):
            os.read(key.fd, 4096)
        if process.returncode:
            raise CloneFailure('Clone failed. Check the repository URL and network, then retry.')
        progress(90)
    finally:
        selector.close()
        if process.poll() is None:
            _stop_clone_process(process)
        if process.stderr:
            process.stderr.close()


def clone_remote(root: Path, url: str, name: str, job_id: str, cancel, progress, guard, commit_pin=None, *, paths=None):
    """Clone to same-volume staging, validate, then publish behind a completion marker."""
    guard()
    base = _safe_dirs(root)
    stage = base / f'.repo-stage-{job_id}'
    final = base / name
    if final.exists() or final.is_symlink() or stage.exists() or stage.is_symlink():
        raise CloneFailure('That repository folder already exists. Choose another name.')
    reserved = False
    staged = published = None
    parent = base.lstat()

    def check_clone():
        guard()
        if (not os.path.samestat(base.lstat(), parent)
                or (staged is not None and not os.path.samestat(stage.lstat(), staged))
                or (reserved and not os.path.samestat(final.lstat(), published))):
            raise CloneFailure('Repository destination changed. Restart the job.')

    try:
        os.mkdir(stage, 0o700)
        staged = stage.lstat()
        check_clone()
        _require_public_addresses(url)
        if shutil.disk_usage(base).free < 64 * 1024 * 1024:
            raise CloneFailure('At least 64 MB of free SSD space is required to start a clone.')
        _run_clone(url, stage, cancel, progress, check_clone)
        check_clone()
        if cancel.is_set():
            raise CloneFailure('Clone cancelled.')
        top = Path(_git('-C', stage, 'rev-parse', '--show-toplevel'))
        if top.resolve() != stage.resolve():
            raise CloneFailure('Git returned an unexpected repository location.')
        origin = normalize_remote(_git('-C', stage, 'remote', 'get-url', 'origin'))
        if origin != url:
            raise CloneFailure('The clone origin did not match the requested URL.')
        if commit_pin:
            check_clone()
            _git('-C', stage, 'fetch', '--depth=1', '--no-tags', 'origin', commit_pin)
            check_clone()
            _git('-C', stage, 'checkout', '--detach', commit_pin)
        commit = _git('-C', stage, 'rev-parse', 'HEAD')
        if commit_pin and commit.lower() != commit_pin:
            raise CloneFailure('The fetched commit did not match the requested pin.')
        size, _ = _tree_size(stage)
        check_clone()
        if cancel.is_set():
            raise CloneFailure('Clone cancelled.')
        try:
            os.mkdir(final, 0o700)
            published = final.lstat()
            reserved = True
        except FileExistsError:
            raise CloneFailure('That repository folder appeared during cloning. Choose another name.') from None
        marker = final / '.clone-in-progress'
        marker.mkdir(mode=0o700)
        try:
            for child in stage.iterdir():
                check_clone()
                os.rename(child, final / child.name)
            check_clone()
            repository_id = secrets.token_urlsafe(18)
            with closing(_catalog(root, paths=paths)) as con, con:
                con.execute('''INSERT INTO repo_library(repository_id,path,source_kind,source_url,commit_hash,
                    shallow,bytes,acquisition_status,indexing_status,acquired_at,error)
                    VALUES(?,?,?,?,?,1,?,'ready','not_indexed',?,NULL)''',
                    (repository_id, f'knowledge/repos/{name}', 'remote', url, commit, size, time.time()))
                check_clone()
            check_clone()
            marker.rmdir()
            stage.rmdir()
            staged = None
            progress(100)
        except BaseException:
            check_clone()
            # Preserve any unexpected user-created data in the reserved folder.
            if marker.exists() and all(child == marker for child in final.iterdir()):
                marker.rmdir(); final.rmdir(); reserved = False
            raise
        return {'repository_id': repository_id, 'path': f'knowledge/repos/{name}', 'commit': commit,
                'bytes': size, 'shallow': True}
    except CloneFailure:
        raise
    except (OSError, sqlite3.Error):
        raise CloneFailure('Repository could not be published safely. Check the SSD and retry.') from None
    finally:
        guard()
        if (staged is not None and stage.exists() and os.path.samestat(stage.lstat(), staged)
                and os.path.samestat(base.lstat(), parent)):
            shutil.rmtree(stage, ignore_errors=True)
        if (reserved and final.exists() and os.path.samestat(final.lstat(), published)
                and os.path.samestat(base.lstat(), parent)):
            try:
                marker = final / '.clone-in-progress'
                if marker.is_dir() and all(child == marker for child in final.iterdir()):
                    marker.rmdir(); final.rmdir()
            except OSError:
                pass


def register_clone_routes(app, root: Path, guard, require_write, start_job):
    @app.post('/api/repositories/clone', status_code=202)
    def clone(data: CloneRequest, request: Request):
        require_write(request)
        if not data.confirm:
            raise HTTPException(400, 'Confirm the public HTTPS clone and SSD storage.')
        try:
            url = normalize_remote(data.url)
            name = repository_name(url, data.name)
            commit = validate_commit(data.commit)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        guard()
        try:
            known_repositories = records(root)
        except CloneFailure as exc:
            raise HTTPException(503, str(exc)) from None
        for record in known_repositories.values():
            if record['source_url'] == url and record['acquisition_status'] == 'ready':
                raise HTTPException(409, 'This source is already on the SSD. Open its existing repository.')
        if (root / 'knowledge/repos' / name).exists():
            raise HTTPException(409, 'That repository folder already exists. Choose another name.')
        return start_job('repository_clone', {'url': url, 'name': name, 'commit': commit}, 100)


def lookup_repository(root: Path, repository_id: str):
    record = by_id(root, repository_id)
    if not record or record['acquisition_status'] != 'ready':
        raise HTTPException(404, 'Repository is unavailable.')
    path = Path(record['path'])
    if (path.is_absolute() or '..' in path.parts or not any(record['path'].startswith(base + '/') for base in ROOTS)):
        raise HTTPException(404, 'Repository is unavailable.')
    try:
        with directory(root / path) as fd:
            if not marker(fd):
                raise HTTPException(404, 'Repository is unavailable.')
    except OSError:
        raise HTTPException(404, 'Repository is unavailable.') from None
    return record


def search_repository(root: Path, record: dict, query: str, limit: int = 20):
    tokens = list(dict.fromkeys(re.findall(r'[^\W_]+', query, re.UNICODE)[:12]))
    if not tokens:
        return []
    path_scope = record['path'] + '/'
    match = ' OR '.join('"' + token.replace('"', '""') + '"' for token in tokens)
    try:
        with closing(sqlite3.connect(root / 'index' / 'catalog.sqlite', timeout=5)) as con:
            con.execute('PRAGMA busy_timeout=5000')
            rows = con.execute('''SELECT files.path,
                snippet(files_fts,2,'[',']','…',10), files.parse_status
                FROM files_fts JOIN files ON files.id=files_fts.rowid
                WHERE files_fts MATCH ? AND substr(files.path,1,?)=?
                    AND COALESCE(files.duplicate_of,0)=0
                ORDER BY bm25(files_fts,5,2,1) LIMIT ?''',
                (match, len(path_scope), path_scope, limit)).fetchall()
    except sqlite3.Error:
        raise HTTPException(503, 'Repository search index is unavailable. Index this repository and retry.') from None
    return [{'path': row[0], 'snippet': row[1], 'status': row[2]} for row in rows]


def register_search_route(app, root: Path):
    @app.get('/api/repositories/{repository_id}/search')
    def repository_search(repository_id: str, q: str = Query('', max_length=200)):
        record = lookup_repository(root, repository_id)
        if record['indexing_status'] != 'indexed':
            raise HTTPException(409, 'Index this repository before searching it.')
        return {'items': search_repository(root, record, q)}

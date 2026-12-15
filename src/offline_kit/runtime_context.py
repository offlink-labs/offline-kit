"""Explicit packaged-code and removable-workspace ownership boundaries."""
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import threading

from scripts.storage import StorageError, WorkspaceGuard, path_identity, identity_token


class InvalidatableWorkspaceGuard(WorkspaceGuard):
    """Once a running selection is lost, reconnect requires a fresh context."""
    def __init__(self, *args, **kwargs):
        self.invalidated = threading.Event()
        super().__init__(*args, **kwargs)

    def invalidate(self):
        self.invalidated.set()

    def check(self):
        if self.invalidated.is_set():
            raise StorageError('Workspace session ended; select the SSD again')
        try:
            super().check()
        except (OSError, ValueError, StorageError):
            self.invalidate()
            raise


def canonical_directory(value, *, required=True):
    path = Path(os.path.abspath(value))
    for node in (path, *path.parents):
        if node.is_symlink() and str(node) not in ('/tmp', '/var'):
            raise ValueError('Runtime roots must not traverse symlinks')
    path = path.resolve(strict=required)
    if required and not path.is_dir():
        raise ValueError('Runtime root must be a directory')
    return path


@dataclass(frozen=True)
class RuntimeContext:
    resource_root: Path
    workspace_root: Path
    host_state_root: Path
    static_root: Path
    mode: str = 'packaged'
    require_mount: bool = True
    _guard: WorkspaceGuard = field(init=False, repr=False, compare=False)
    _identity: tuple = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        if self.mode != 'packaged':
            raise ValueError('Legacy callers use the existing create_app arguments')
        for name in ('resource_root', 'workspace_root', 'host_state_root', 'static_root'):
            object.__setattr__(self, name, canonical_directory(
                getattr(self, name), required=name != 'host_state_root'))
        # Static assets may be inside the resource tree; mutable roots may not.
        for mutable in (self.workspace_root, self.host_state_root):
            for immutable in (self.resource_root, self.static_root):
                if mutable.is_relative_to(immutable) or immutable.is_relative_to(mutable):
                    raise ValueError('Application resources and mutable roots must be disjoint')
        if (self.workspace_root.is_relative_to(self.host_state_root) or
                self.host_state_root.is_relative_to(self.workspace_root)):
            raise ValueError('Workspace and host state must be disjoint')
        object.__setattr__(self, '_guard', InvalidatableWorkspaceGuard(self.workspace_root, require_mount=self.require_mount))
        object.__setattr__(self, '_identity', path_identity(self.workspace_root))

    @property
    def capabilities(self):
        return ('library', 'search', 'preview', 'reader', 'index')

    def invalidate(self):
        self._guard.invalidate()

    def check_workspace(self):
        self._guard.check()
        try:
            if path_identity(self.workspace_root) != self._identity:
                raise StorageError('Workspace identity changed; reconnect and restart')
        except (OSError, ValueError, StorageError):
            self.invalidate()
            raise

    @property
    def workspace_identity_token(self):
        return identity_token(self._identity)

    def resource(self, relative):
        parts = Path(relative).parts
        if Path(relative).is_absolute() or not parts or '..' in parts:
            raise ValueError('Invalid application resource path')
        path = self.resource_root
        for part in parts:
            path = path / part
            if path.is_symlink():
                raise ValueError('Application resource must not be a symlink')
        if not path.is_file():
            raise ValueError('Required application resource is missing')
        return path


def packaged_route_allowed(method, path):
    """Fail closed: optional integrations remain unavailable in MAC-01."""
    if method == 'GET' and path in ('/api/discover', '/api/packs'):
        return True
    if method == 'POST' and path in ('/api/discover/refresh', '/api/discover/preview', '/api/jobs/signed-download'):
        return True
    if method == 'GET' and path in ('/api/workspace/status', '/api/workspace/verify'):
        return True
    if method in ('GET', 'HEAD'):
        if path in ('/', '/reader', '/api/health', '/api/session', '/api/capabilities',
                    '/api/home', '/api/settings', '/api/runtime', '/api/categories',
                    '/api/knowledge-index', '/api/catalog', '/api/search', '/api/books', '/api/library/packs', '/api/onboarding'):
            return True
        if path.startswith('/assets/'):
            return True  # StaticFiles retains containment checks.
        return bool(re.fullmatch(r'/api/items/\d+(?:/(?:preview|book|book-cover|reading-state))?', path) or
                    re.fullmatch(r'/api/jobs/[A-Za-z0-9_-]+', path) or
                    re.fullmatch(r'/api/content/receipts/[A-Za-z0-9_-]+', path))
    if method == 'POST' and path == '/api/workspace/size':
        return True
    if method == 'POST':
        return path in ('/api/diagnostics/report', '/api/knowledge-index/preview', '/api/knowledge-index/apply', '/api/jobs/index', '/api/onboarding/install', '/api/onboarding/ask', '/api/onboarding/events') or bool(
            re.fullmatch(r'/api/jobs/[A-Za-z0-9_-]+/cancel', path) or
            re.fullmatch(r'/api/items/\d+/recent', path))
    if method == 'DELETE' and path == '/api/diagnostics':
        return True
    return method == 'PUT' and (path == '/api/books/import' or bool(re.fullmatch(r'/api/items/\d+/reading-state', path)))

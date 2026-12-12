"""Session-bound, non-creating application path selection for the original layout."""
from contextlib import contextmanager
from dataclasses import dataclass, field
import os
from pathlib import Path
import stat
import sys
from threading import Event
from types import MappingProxyType
import unicodedata

from scripts.storage import PinnedDirectory, StorageError, WorkspaceGuard, identity_token, path_identity
from .path_roles import roles
from .runtime_context import RuntimeContext

# Reserved for the future activation protocol. This reader cannot activate a split.
LAYOUT_VERSION = 1
DESCRIPTOR = '.offline-kit-layout.json'
PENDING = '.offline-kit-layout.pending'


class PathError(ValueError):
    """Only the stable code is safe for diagnostics."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _key(text):
    return unicodedata.normalize('NFC', text.casefold())


def _root(value):
    try:
        path = Path(value)
    except TypeError:
        raise PathError('invalid_root') from None
    if not path.is_absolute() or '..' in path.parts or path.anchor != '/' or '\0' in str(path):
        raise PathError('invalid_root')
    for parent in (*reversed(path.parents), path):
        if parent.is_symlink():
            raise PathError('linked_root')
    return path


def _parts(relative):
    if relative is None:
        return ()
    try:
        raw = os.fspath(relative)
    except TypeError:
        raise PathError('invalid_reference') from None
    if not isinstance(raw, str) or '\\' in raw or '\0' in raw:
        raise PathError('invalid_reference')
    parts = raw.split('/')
    if any(p in ('', '.', '..') for p in parts):
        raise PathError('invalid_reference')
    return tuple(parts)


def _entry(fd, name):
    """Reject ambiguous spellings even on case-sensitive development filesystems."""
    key = _key(name)
    matches = [n for n in os.listdir(fd) if _key(n) == key]
    if not matches:
        return None
    if matches != [name]:
        raise PathError('path_alias')
    return os.stat(name, dir_fd=fd, follow_symlinks=False)


class _SessionDirectory(PinnedDirectory):
    """The storage primitives call check before open, replace and unlink."""

    def __init__(self, session, relative, *, create=False):
        self.session = session
        super().__init__(session._roots['workspace'], relative, create=create,
                         expected_identity=session._identities['workspace'])

    def check(self):
        self.session.check()
        super().check()


@dataclass(frozen=True, repr=False, eq=False)
class Paths:
    """Use legacy() or packaged(). Resolved names never confer write permission."""

    mode: str
    _roots: MappingProxyType
    _identities: MappingProxyType
    _guard: WorkspaceGuard
    _context: RuntimeContext | None
    _resource_registry: bool = False
    _invalid: Event = field(default_factory=Event, init=False)

    @classmethod
    def legacy(cls, checkout, *, workspace=None, layout_version=LAYOUT_VERSION):
        checkout = _root(checkout)
        selected = checkout if workspace is None else _root(workspace)
        roots = dict(workspace=selected, resources=checkout, static=checkout / 'frontend/dist')
        return cls._select(roots, None, layout_version)

    @classmethod
    def packaged(cls, context, *, layout_version=LAYOUT_VERSION):
        if not isinstance(context, RuntimeContext) or context.mode != 'packaged':
            raise PathError('invalid_context')
        roots = dict(workspace=context.workspace_root, resources=context.resource_root,
                     static=context.static_root, host=context.host_state_root)
        return cls._select(roots, context, layout_version)

    @classmethod
    def _select(cls, roots, context, version, *, local_reader=False, supplied_guard=None, resource_registry=False):
        # RuntimeContext checks lexical overlap. Also reject case and Unicode
        # variants before they can select the same directory on an APFS volume.
        for name in ('workspace', 'host'):
            if name not in roots:
                continue
            for other, path in roots.items():
                if name == other or (not context and roots['workspace'] == roots['resources']):
                    continue
                left, right = Path(_key(str(roots[name]))), Path(_key(str(path)))
                if left.is_relative_to(right) or right.is_relative_to(left):
                    raise PathError('conflicting_roots')
        if type(version) is not int or version != LAYOUT_VERSION:
            raise PathError('unsupported_layout')
        try:
            if context:
                guard = context._guard
            elif supplied_guard is not None:
                guard = supplied_guard
            elif local_reader:
                guard = WorkspaceGuard(roots['workspace'], require_mount=False)
            else:
                guard = WorkspaceGuard(roots['workspace'])
            ids = {}
            for name, path in roots.items():
                _root(path)
                try:
                    ids[name] = path_identity(path)
                except FileNotFoundError:
                    if name != 'host' and not (name == 'static' and not context):
                        raise
                    ids[name] = None
            if hasattr(guard, 'identity') and ids['workspace'] != guard.identity[1]:
                raise PathError('selection_changed')
            if roots['workspace'] != roots['resources'] and ids['workspace'] == ids['resources']:
                raise PathError('conflicting_roots')
            result = cls('packaged' if context else 'legacy', MappingProxyType(roots),
                         MappingProxyType(ids), guard, context, resource_registry)
            result.check()
            return result
        except (OSError, StorageError) as exc:
            raise PathError('root_unavailable') from exc

    @property
    def workspace_identity(self):
        return self._identities['workspace']

    def _selection(self):
        if self._context:
            self._context.check_workspace()
        else:
            self._guard.check()
        for name, path in self._roots.items():
            _root(path)
            expected = self._identities[name]
            if expected is None:
                if os.path.lexists(path):
                    raise PathError('selection_changed')
            elif path_identity(path) != expected:
                raise PathError('selection_changed')
        with self._pin('.') as directory:
            fd = directory.fds[-1]
            for marker, code in ((PENDING, 'activation_pending'), (DESCRIPTOR, 'unsupported_layout')):
                if _entry(fd, marker) is not None:
                    raise PathError(code)
            directory.check()

    def check(self):
        """Loss of a selection is terminal, even if the same drive returns."""
        if self._invalid.is_set():
            raise PathError('session_ended')
        try:
            self._selection()
        except (StorageError, OSError, PathError) as exc:
            self._invalid.set()
            if self._context:
                self._context.invalidate()
            if isinstance(exc, PathError):
                raise
            raise PathError('selection_changed') from exc
        except RuntimeError:
            # Preserve the caller's domain error while making loss terminal.
            self._invalid.set()
            raise

    def _pin(self, relative):
        return PinnedDirectory(self._roots['workspace'], relative, create=False,
                               expected_identity=self._identities['workspace'])

    def _role(self, role):
        if self._resource_registry and role == 'source_registry':
            return roles('packaged')[role]
        return roles(self.mode).get(role) if isinstance(role, str) else None

    def _lookup(self, role, relative=None):
        spec = self._role(role)
        if spec is None:
            raise PathError('unknown_role')
        extra = _parts(relative)
        if extra and (not spec.directory or spec.relative == '.'):
            raise PathError('invalid_reference')
        base = self._roots[spec.authority]
        parts = Path(spec.relative).parts + extra
        target = base.joinpath(*parts)
        identity = self._identities[spec.authority]
        if identity is None:
            return target, False
        # Only one descriptor chain is needed at a time. Recheck each parent
        # when opening its child and reject mount changes before descending.
        with PinnedDirectory(base, '.', expected_identity=identity) as pinned:
            fd = os.dup(pinned.fds[-1])
            try:
                for i, part in enumerate(parts):
                    info = _entry(fd, part)
                    if info is None:
                        return target, False
                    if stat.S_ISLNK(info.st_mode) or info.st_dev != pinned.device:
                        raise PathError('unsafe_path')
                    if stat.S_ISDIR(info.st_mode):
                        if i == len(parts) - 1 and not spec.directory:
                            raise PathError('wrong_type')
                        child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                        os.close(fd)
                        fd = child
                        if not os.path.samestat(info, os.fstat(fd)):
                            raise PathError('selection_changed')
                    elif (not stat.S_ISREG(info.st_mode) or i != len(parts) - 1
                          or (not extra and spec.directory)):
                        raise PathError('wrong_type')
            finally:
                os.close(fd)
                pinned.check()
        return target, True

    def resolve(self, role, relative=None):
        """Return a validated location, including a not-yet-created leaf."""
        self.check()
        try:
            target, _ = self._lookup(role, relative)
        except (OSError, StorageError) as exc:
            raise PathError('unsafe_path') from exc
        self.check()
        return target

    @contextmanager
    def pin(self, role, relative=None, *, create=False):
        """Pin a workspace directory. Only authorized writers request creation."""
        path = self.resolve(role, relative)
        spec = self._role(role)
        if spec.authority != 'workspace' or not spec.directory or spec.relative == '.':
            raise PathError('not_workspace_directory')
        try:
            directory = _SessionDirectory(self, path.relative_to(self._roots['workspace']), create=create)
        except (OSError, StorageError) as exc:
            raise PathError('unsafe_path') from exc
        with directory:
            directory.check()
            yield directory
            directory.check()

    def handoff(self):
        """Private worker inputs. Never include this identity token in a report."""
        self.check()
        return LAYOUT_VERSION, identity_token(self._identities['workspace'])

    def verify_handoff(self, version, token):
        if type(version) is not int or self.handoff() != (version, token):
            raise PathError('handoff_mismatch')

    def describe(self):
        self.check()
        rows = []
        for name in roles(self.mode):
            spec = self._role(name)
            try:
                _, ready = self._lookup(name)
                error = None if ready else 'missing'
            except PathError as exc:
                error = exc.code
            except (StorageError, OSError):
                error = 'unsafe_path'
            rows.append(dict(role=name, authority=spec.authority, relative=spec.relative,
                             ready=error is None, error=error))
        self.check()
        return dict(mode=self.mode, layout_version=LAYOUT_VERSION, roles=rows)


def _checkout_root(root):
    # Expand only macOS system aliases used by existing temporary checkouts.
    path = Path(root)
    if sys.platform == 'darwin' and path.parts[:2] in (('/', 'tmp'), ('/', 'var')):
        path = Path('/private').joinpath(*path.parts[1:])
    return _root(path)


def _volume_path(path):
    return len(path.parts) > 1 and _key(path.parts[1]) == 'volumes'


def checkout_guard(root):
    """For existing local-capable callers only. Mounted SSD commands stay strict."""
    path = _checkout_root(root)
    return WorkspaceGuard(path, require_mount=_volume_path(path))


def writer_paths(root, guard, *, resources=None):
    """Bind an authorized writer to its original guard, including worker checks."""
    workspace = _checkout_root(root)
    if not callable(getattr(guard, 'check', None)):
        raise PathError('invalid_guard')
    if hasattr(guard, 'root') and _checkout_root(guard.root) != workspace:
        raise PathError('conflicting_roots')
    code = workspace if resources is None else _checkout_root(resources)
    roots = dict(workspace=workspace, resources=code, static=code / 'frontend/dist')
    return Paths._select(roots, None, LAYOUT_VERSION, supplied_guard=guard,
                         resource_registry=resources is not None)


@dataclass(frozen=True, repr=False)
class ReadPaths:
    """Legacy read-only checkout view. No writer pin, worker token or root override."""

    _session: Paths

    @classmethod
    def checkout(cls, root):
        path = _checkout_root(root)
        if _volume_path(path):
            return cls(Paths.legacy(path))
        # The existing offline CLI also runs from ordinary non-SSD checkouts
        # in CI. Never retry a failed mounted selection as a local reader.
        roots = dict(workspace=path, resources=path, static=path / 'frontend/dist')
        return cls(Paths._select(roots, None, LAYOUT_VERSION, local_reader=True))

    def resolve(self, role, relative=None):
        return self._session.resolve(role, relative)

    def check(self):
        self._session.check()

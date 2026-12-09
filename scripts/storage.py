"""Resolve a macOS volume without depending on its label; detect replacement."""
import ctypes
import errno
import json
from functools import lru_cache
import os
from pathlib import Path
import stat
import struct
import sys


class StorageError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _getattrlist():
    function = ctypes.CDLL(None, use_errno=True).fgetattrlist
    function.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong)
    function.restype = ctypes.c_int
    return function


def directory_identity(fd):
    """Identify the opened directory even if macOS recycles its device and inode."""
    info = os.fstat(fd)
    if sys.platform != 'darwin':
        return (info.st_dev, info.st_ino)
    # Darwin attrlist (sys/attr.h): ATTR_VOL_INFO | ATTR_VOL_UUID.
    attributes = struct.pack('=HHIIIII', 5, 0, 0, 0x80040000, 0, 0, 0)
    result = ctypes.create_string_buffer(20)
    if _getattrlist()(fd, attributes, result, len(result), 0) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))
    size, volume_uuid = struct.unpack('=I16s', result.raw)
    if size != len(result) or not any(volume_uuid):
        raise OSError(errno.ENODEV, 'Filesystem volume UUID unavailable')
    return (info.st_dev, info.st_ino, volume_uuid)


def path_identity(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        return directory_identity(fd)
    finally:
        os.close(fd)


def identity_token(identity):
    """Serialize a pinned directory/volume identity for owned child processes."""
    return json.dumps([value.hex() if isinstance(value, bytes) else value for value in identity],
                      separators=(',', ':'))


def expected_mount(root):
    """Use the lexical volume component so a symlink cannot select another disk."""
    path = Path(os.path.abspath(root))
    if len(path.parts) >= 3 and path.parts[:2] == ('/', 'Volumes'):
        return Path('/Volumes') / path.parts[2]
    raise StorageError('Refusing content operation outside mounted SSD: expected /Volumes/<volume>')


class WorkspaceGuard:
    def __init__(self, root, mount=None, require_mount=True):
        self.root = Path(os.path.abspath(root))
        self.require_mount = require_mount
        self.mount = Path(mount) if mount is not None else (
            expected_mount(self.root) if require_mount else self.root)
        self.identity = self._identity()

    def _identity(self):
        try:
            if self.require_mount:
                if self.mount.is_symlink() or not self.mount.is_mount():
                    raise StorageError(f'Expected SSD is not mounted: {self.mount}')
                relative = self.root.relative_to(self.mount)
                current = self.mount
                for component in relative.parts:
                    current = current / component
                    if current.is_symlink():
                        raise StorageError('Workspace path contains a symlink')
            root = self.root.stat(follow_symlinks=False)
            mount = self.mount.stat(follow_symlinks=False)
            if not stat.S_ISDIR(root.st_mode) or not stat.S_ISDIR(mount.st_mode):
                raise StorageError('Workspace or mount is not a directory')
            if self.require_mount and root.st_dev != mount.st_dev:
                raise StorageError('Workspace is not on the expected SSD filesystem')
            return (path_identity(self.mount), path_identity(self.root))
        except (OSError, ValueError) as exc:
            raise StorageError('SSD mount or workspace unavailable; reconnect and restart the command') from exc

    def check(self):
        if self._identity() != self.identity:
            raise StorageError('SSD mount or workspace identity changed; restart the command')


class PinnedDirectory:
    """Pin a workspace descendant; never resolve write paths after validation."""

    def __init__(self, root, relative, create=False, expected_identity=None):
        self.root = Path(root).absolute()
        self.parts = Path(relative).parts
        if Path(relative).is_absolute() or '..' in self.parts:
            raise StorageError('Unsafe directory path')
        self.fds = []
        try:
            self.fds.append(os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
            root_stat = os.fstat(self.fds[0])
            self.device = root_stat.st_dev
            if expected_identity is not None and directory_identity(self.fds[0]) != expected_identity:
                raise StorageError("Workspace directory changed")
            for part in self.parts:
                if create:
                    try:
                        os.mkdir(part, 0o700, dir_fd=self.fds[-1])
                    except FileExistsError:
                        pass
                fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                             dir_fd=self.fds[-1])
                self.fds.append(fd)
                if os.fstat(fd).st_dev != self.device:
                    raise StorageError('Directory is not on the workspace filesystem')
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        for fd in reversed(self.fds):
            os.close(fd)
        self.fds = []

    def check(self):
        current = os.stat(self.root, follow_symlinks=False)
        original = os.fstat(self.fds[0])
        if (current.st_dev, current.st_ino) != (original.st_dev, original.st_ino):
            raise StorageError('Workspace directory changed')
        for i, part in enumerate(self.parts):
            current = os.stat(part, dir_fd=self.fds[i], follow_symlinks=False)
            original = os.fstat(self.fds[i + 1])
            if (current.st_dev, current.st_ino) != (original.st_dev, original.st_ino):
                raise StorageError('Destination directory changed')

    @staticmethod
    def _name(name):
        if not name or name in {'.', '..'} or '/' in name or '\\' in name:
            raise StorageError('Expected a single filename')
        return name

    def stat(self, name):
        return os.stat(self._name(name), dir_fd=self.fds[-1], follow_symlinks=False)

    def exists(self, name):
        try:
            self.stat(name)
            return True
        except FileNotFoundError:
            return False

    def open(self, name, mode):
        self.check()
        flags = os.O_NOFOLLOW | os.O_NONBLOCK
        flags |= os.O_RDONLY if mode == 'rb' else os.O_WRONLY | os.O_CREAT
        if mode == 'ab':
            flags |= os.O_APPEND
        fd = os.open(self._name(name), flags, 0o600, dir_fd=self.fds[-1])
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_dev != self.device or st.st_nlink != 1:
                raise StorageError('Unsafe staging or content file')
            if mode in {'w', 'wb'}:
                os.ftruncate(fd, 0)
            return os.fdopen(fd, mode)
        except BaseException:
            os.close(fd)
            raise

    def unlink(self, name):
        self.check()
        try:
            os.unlink(self._name(name), dir_fd=self.fds[-1])
        except FileNotFoundError:
            pass

    def replace(self, source, target):
        self.check()
        os.replace(self._name(source), self._name(target),
                   src_dir_fd=self.fds[-1], dst_dir_fd=self.fds[-1])

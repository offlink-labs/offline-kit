"""Atomic updates to the shared Maps registry, relative to its guarded directory."""
import fcntl
import json
import os
import stat
import uuid

from fastapi import HTTPException

SEARCH = "$places-index"


def read_registry(directory):
    try:
        fd = os.open("registry.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise HTTPException(409, "Map registry unavailable") from exc
    with os.fdopen(fd) as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise HTTPException(409, "Unsafe map registry")
        try:
            data = json.load(stream)
        except ValueError as exc:
            raise HTTPException(409, "Corrupt map registry") from exc
    if not isinstance(data, dict) or not isinstance(data.get(SEARCH, {}), dict):
        raise HTTPException(409, "Invalid map registry")
    return data


def change_registry(directory, edit):
    fcntl.flock(directory, fcntl.LOCK_EX)
    stage = ".registry-" + uuid.uuid4().hex
    try:
        data = read_registry(directory)
        edit(data)
        fd = os.open(stage, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=directory)
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(stage, "registry.json", src_dir_fd=directory, dst_dir_fd=directory)
        os.fsync(directory)
    finally:
        try:
            os.unlink(stage, dir_fd=directory)
        except FileNotFoundError:
            pass
        fcntl.flock(directory, fcntl.LOCK_UN)

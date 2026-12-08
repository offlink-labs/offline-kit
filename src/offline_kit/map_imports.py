"""Read-only, bounded discovery of user-provided regional PMTiles packages."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from contextlib import ExitStack
from pathlib import Path

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
EDITION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MAX_CANDIDATES = 256
MAX_MANIFEST_BYTES = 64 * 1024
MAX_ARCHIVE_BYTES = 10 * 1024 * 1024 * 1024
MAX_SCAN_BYTES = 10 * 1024 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024
REQUIRED_FIELDS = {
    "id", "name", "edition", "source_snapshot_date", "bounds", "min_zoom",
    "max_zoom", "bytes", "sha256", "license", "attribution", "build_recipe",
}
OPTIONAL_FIELDS = {"renderer_profile"}
MANAGED_FIELDS = {"origin", "source_import", "verification_state", "installed_state", "verified_sha256"}
TEXT_FIELDS = ("name", "source_snapshot_date", "license", "attribution", "build_recipe")
DIR_FLAGS = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
FILE_FLAGS = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)


def _open_dir(parent_fd: int, name: str) -> int:
    return os.open(name, DIR_FLAGS, dir_fd=parent_fd)


def _bounded_names(dir_fd: int, limit: int) -> tuple[list[str], bool]:
    names = []
    with os.scandir(dir_fd) as entries:
        for entry in entries:
            names.append(entry.name)
            if len(names) > limit:
                return sorted(names[:limit]), True
    return sorted(names), False


def _read_file(dir_fd: int, name: str, limit: int) -> tuple[bytes, os.stat_result]:
    fd = os.open(name, FILE_FLAGS, dir_fd=dir_fd)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
            raise ValueError(f"{name} is not a regular file or exceeds its size limit")
        chunks = []
        total = 0
        while True:
            chunk = os.read(fd, min(CHUNK_BYTES, limit + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > limit:
                raise ValueError(f"{name} exceeds its size limit")
        after = os.fstat(fd)
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
        ) or total != before.st_size:
            raise ValueError(f"{name} changed while being scanned")
        return b"".join(chunks), after
    finally:
        os.close(fd)


def _verify_archive(dir_fd: int, expected_size: int, expected_hash: str,
                   byte_budget: int) -> tuple[list[str], int]:
    errors: list[str] = []
    fd = os.open("region.pmtiles", FILE_FLAGS, dir_fd=dir_fd)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_ARCHIVE_BYTES:
            return ["Archive is not a regular file or exceeds its size limit"], 0
        if before.st_size > byte_budget:
            return ["Scan byte budget reached; archive was not read"], 0
        if before.st_size != expected_size:
            errors.append("Archive byte count does not match manifest")
        header = os.pread(fd, 8, 0)
        if header != b"PMTiles\x03":
            errors.append("Archive does not have a PMTiles v3 header")
        digest = hashlib.sha256()
        offset = 0
        while offset < before.st_size:
            chunk = os.pread(fd, min(CHUNK_BYTES, before.st_size - offset), offset)
            if not chunk:
                errors.append("Archive ended before its declared size")
                break
            digest.update(chunk)
            offset += len(chunk)
        after = os.fstat(fd)
        signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if signature(before) != signature(after):
            errors.append("Archive changed while being scanned")
        if offset != before.st_size:
            errors.append("Archive could not be read completely")
        if digest.hexdigest() != expected_hash:
            errors.append("Archive SHA-256 does not match manifest")
        return errors, offset
    finally:
        os.close(fd)


def _validate_manifest(value: object, package_id: str, edition: str) -> tuple[dict | None, list[str]]:
    errors: list[str] = []
    if not isinstance(value, dict):
        return None, ["Manifest must be a JSON object"]
    if value.keys() - REQUIRED_FIELDS - OPTIONAL_FIELDS - MANAGED_FIELDS:
        errors.append("Manifest contains unsupported fields")
    missing = sorted(REQUIRED_FIELDS - value.keys())
    if missing:
        errors.append("Manifest is missing required fields: " + ", ".join(missing))
    if value.get("id") != package_id or not isinstance(value.get("id"), str) or not ID_RE.fullmatch(value["id"]):
        errors.append("Manifest ID must match its safe directory name")
    if value.get("edition") != edition or not isinstance(value.get("edition"), str) or not EDITION_RE.fullmatch(value["edition"]):
        errors.append("Manifest edition must match its safe directory name")
    for field in TEXT_FIELDS:
        if not isinstance(value.get(field), str) or not value[field].strip():
            errors.append(f"{field} must be a non-empty string")
    if isinstance(value.get("license"), str) and value["license"].strip().lower() in {
        "unknown", "not recorded", "n/a", "none"
    }:
        errors.append("license must be recorded before an import can be installed")
    if isinstance(value.get("source_snapshot_date"), str) and value["source_snapshot_date"].strip().lower() in {
        "unknown", "not recorded", "n/a", "none"
    }:
        errors.append("source_snapshot_date must be recorded before an import can be installed")
    size = value.get("bytes")
    if not isinstance(size, int) or isinstance(size, bool) or not 8 <= size <= MAX_ARCHIVE_BYTES:
        errors.append("bytes must be an integer within the package size limit")
    digest = value.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        errors.append("sha256 must be a lowercase SHA-256 digest")
    if "renderer_profile" in value and value["renderer_profile"] not in {"protomaps", "shortbread"}:
        errors.append("renderer_profile must be protomaps or shortbread")
    value.setdefault("renderer_profile", "protomaps")
    bounds = value.get("bounds")
    if not isinstance(bounds, list) or len(bounds) != 4 or any(
        isinstance(x, bool) or not isinstance(x, (int, float)) for x in (bounds or [])
    ):
        errors.append("bounds must contain west, south, east, north numbers")
    else:
        west, south, east, north = bounds
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            errors.append("bounds are outside geographic limits or reversed")
    min_zoom, max_zoom = value.get("min_zoom"), value.get("max_zoom")
    if any(not isinstance(x, int) or isinstance(x, bool) for x in (min_zoom, max_zoom)) or not (
        isinstance(min_zoom, int) and isinstance(max_zoom, int) and 0 <= min_zoom <= max_zoom <= 22
    ):
        errors.append("min_zoom and max_zoom must be integers from 0 to 22 in order")
    return (dict(value) if not errors else None), errors


def _open_import_directory(root: Path, package_id: str, edition: str, root_guard=None):
    if not ID_RE.fullmatch(package_id) or not EDITION_RE.fullmatch(edition):
        raise ValueError("Import ID or edition is invalid")
    if root_guard:
        root_guard()
    stack = ExitStack()
    try:
        def own(fd):
            stack.callback(os.close, fd)
            return fd
        root_fd = own(os.open(root, DIR_FLAGS))
        maps_fd = own(_open_dir(root_fd, "maps"))
        imports_fd = own(_open_dir(maps_fd, "imports"))
        package_fd = own(_open_dir(imports_fd, package_id))
        edition_fd = own(_open_dir(package_fd, edition))
        names, too_many = _bounded_names(edition_fd, 16)
        if too_many or set(names) != {"manifest.json", "region.pmtiles"}:
            raise ValueError("Import must contain only manifest.json and region.pmtiles")
        raw, _ = _read_file(edition_fd, "manifest.json", MAX_MANIFEST_BYTES)
        manifest = json.loads(raw.decode("utf-8"))
        valid, errors = _validate_manifest(manifest, package_id, edition)
        if not valid:
            raise ValueError("; ".join(errors))
        return stack, edition_fd, valid
    except BaseException:
        stack.close()
        raise


def read_import_manifest(root: Path, package_id: str, edition: str,
                         root_guard=None) -> dict:
    stack, _dir_fd, manifest = _open_import_directory(root, package_id, edition, root_guard)
    try:
        return {key: manifest[key] for key in sorted(REQUIRED_FIELDS | (manifest.keys() & OPTIONAL_FIELDS))}
    finally:
        stack.close()


def import_id_is_unique(root: Path, package_id: str, edition: str,
                        root_guard=None) -> bool:
    if root_guard:
        root_guard()
    if not ID_RE.fullmatch(package_id) or not EDITION_RE.fullmatch(edition):
        return False
    stack = ExitStack()
    try:
        def own(fd):
            stack.callback(os.close, fd)
            return fd
        root_fd = own(os.open(root, DIR_FLAGS))
        maps_fd = own(_open_dir(root_fd, "maps"))
        imports_fd = own(_open_dir(maps_fd, "imports"))
        package_fd = own(_open_dir(imports_fd, package_id))
        editions, too_many = _bounded_names(package_fd, MAX_CANDIDATES)
        return not too_many and editions == [edition]
    except OSError:
        return False
    finally:
        stack.close()


def copy_import_to_stage(root: Path, package_id: str, edition: str, destination: Path,
                         expected_sha256: str, root_guard=None, progress_callback=None,
                         cancel_event=None) -> dict:
    """Copy one confirmed import into a caller-owned staging file and verify it."""
    stack, edition_fd, manifest = _open_import_directory(root, package_id, edition, root_guard)
    try:
        if manifest["sha256"] != expected_sha256:
            raise ValueError("Import changed since preview; scan it again before installation")
        source_fd = os.open("region.pmtiles", FILE_FLAGS, dir_fd=edition_fd)
        stack.callback(os.close, source_fd)
        source_before = os.fstat(source_fd)
        if (not stat.S_ISREG(source_before.st_mode) or
                source_before.st_size != manifest["bytes"] or
                source_before.st_size > MAX_ARCHIVE_BYTES):
            raise ValueError("Imported archive size is invalid")
        if os.pread(source_fd, 8, 0) != b"PMTiles\x03":
            raise ValueError("Imported archive is not PMTiles v3")

        destination = Path(destination)
        dest_fd = os.open(destination, FILE_FLAGS | os.O_WRONLY)
        stack.callback(os.close, dest_fd)
        dest_before = os.fstat(dest_fd)
        path_stat = destination.stat(follow_symlinks=False)
        if (not stat.S_ISREG(dest_before.st_mode) or dest_before.st_nlink != 1 or
                (dest_before.st_dev, dest_before.st_ino) != (path_stat.st_dev, path_stat.st_ino)):
            raise ValueError("Import staging file is unsafe")
        os.ftruncate(dest_fd, 0)
        digest = hashlib.sha256()
        total = 0
        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Import copy cancelled")
            chunk = os.read(source_fd, CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            if total > manifest["bytes"]:
                raise ValueError("Imported archive exceeds its declared size")
            digest.update(chunk)
            view = memoryview(chunk)
            while view:
                written = os.write(dest_fd, view)
                if written <= 0:
                    raise OSError("Could not write the staged map import")
                view = view[written:]
            if progress_callback:
                progress_callback(total, manifest["bytes"])
        source_after = os.fstat(source_fd)
        source_signature = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        if source_signature(source_before) != source_signature(source_after):
            raise ValueError("Imported archive changed during copy")
        if total != manifest["bytes"] or digest.hexdigest() != manifest["sha256"]:
            raise ValueError("Imported archive size or SHA-256 does not match its manifest")
        dest_after = os.fstat(dest_fd)
        dest_path_after = destination.stat(follow_symlinks=False)
        if ((dest_before.st_dev, dest_before.st_ino) != (dest_after.st_dev, dest_after.st_ino) or
                (dest_after.st_dev, dest_after.st_ino) !=
                (dest_path_after.st_dev, dest_path_after.st_ino) or dest_after.st_size != total):
            raise ValueError("Import staging file changed during copy")
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Import copy cancelled")
        os.fsync(dest_fd)
        return {key: manifest[key] for key in sorted(REQUIRED_FIELDS | (manifest.keys() & OPTIONAL_FIELDS))}
    finally:
        stack.close()


def scan_imports(root: Path, reserved_ids=(), root_guard=None) -> dict:
    """Inspect fixed import paths without creating files or trusting manifest paths."""
    root = Path(root)
    if root_guard:
        root_guard()
    imports: list[dict] = []
    scanned = 0
    bytes_scanned = 0
    truncated = False
    reserved = set(reserved_ids)
    root_fd = os.open(root, DIR_FLAGS)
    try:
        try:
            maps_fd = _open_dir(root_fd, "maps")
        except FileNotFoundError:
            return {"imports": [], "scanned_count": 0, "bytes_scanned": 0, "truncated": False}
        try:
            try:
                imports_fd = _open_dir(maps_fd, "imports")
            except FileNotFoundError:
                return {"imports": [], "scanned_count": 0, "bytes_scanned": 0, "truncated": False}
            try:
                ids, too_many_ids = _bounded_names(imports_fd, MAX_CANDIDATES)
                if too_many_ids:
                    truncated = True
                for package_id in ids:
                    if scanned >= MAX_CANDIDATES:
                        truncated = True
                        break
                    try:
                        package_fd = _open_dir(imports_fd, package_id)
                    except OSError as exc:
                        imports.append({"path": package_id, "state": "rejected",
                                        "errors": ["Import entry is not a safe directory"]})
                        continue
                    try:
                        editions, too_many_editions = _bounded_names(
                            package_fd, MAX_CANDIDATES - scanned)
                        if too_many_editions:
                            truncated = True
                        for edition in editions:
                            if scanned >= MAX_CANDIDATES:
                                truncated = True
                                break
                            scanned += 1
                            item = {"path": f"{package_id}/{edition}", "id": package_id,
                                    "edition": edition, "state": "rejected", "errors": []}
                            try:
                                edition_fd = _open_dir(package_fd, edition)
                            except OSError:
                                item["errors"].append("Edition entry is not a safe directory")
                                imports.append(item)
                                continue
                            try:
                                if not ID_RE.fullmatch(package_id) or not EDITION_RE.fullmatch(edition):
                                    item["errors"].append("Import directory names are invalid")
                                names, too_many_files = _bounded_names(edition_fd, 16)
                                if too_many_files:
                                    item["errors"].append("Import directory has too many files")
                                names = set(names)
                                if names != {"manifest.json", "region.pmtiles"}:
                                    item["errors"].append("Import must contain only manifest.json and region.pmtiles")
                                try:
                                    raw, _ = _read_file(edition_fd, "manifest.json", MAX_MANIFEST_BYTES)
                                    manifest = json.loads(raw.decode("utf-8"))
                                except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
                                    manifest = None
                                    item["errors"].append(f"Manifest could not be read: {exc}")
                                valid_manifest, manifest_errors = _validate_manifest(manifest, package_id, edition)
                                item["errors"].extend(manifest_errors)
                                if valid_manifest:
                                    item["metadata"] = {key: valid_manifest[key] for key in sorted(REQUIRED_FIELDS | (valid_manifest.keys() & OPTIONAL_FIELDS))}
                                    expected_size = valid_manifest["bytes"]
                                    if bytes_scanned + expected_size > MAX_SCAN_BYTES:
                                        truncated = True
                                        item["errors"].append("Scan byte budget reached; archive was not read")
                                    else:
                                        try:
                                            archive_errors, scanned_bytes = _verify_archive(
                                                edition_fd, expected_size, valid_manifest["sha256"],
                                                MAX_SCAN_BYTES - bytes_scanned)
                                            bytes_scanned += scanned_bytes
                                            item["errors"].extend(archive_errors)
                                        except (OSError, ValueError) as exc:
                                            item["errors"].append(f"Archive could not be verified: {exc}")
                                if not item["errors"]:
                                    item["state"] = "valid"
                                    if package_id in reserved:
                                        item["state"] = "conflict"
                                        item["errors"].append("Package ID conflicts with a trusted or installed package")
                            finally:
                                os.close(edition_fd)
                            imports.append(item)
                    finally:
                        os.close(package_fd)
                    if truncated:
                        break
            finally:
                os.close(imports_fd)
        finally:
            os.close(maps_fd)
    finally:
        os.close(root_fd)

    valid_counts: dict[str, int] = {}
    for item in imports:
        if item["state"] == "valid":
            valid_counts[item["id"]] = valid_counts.get(item["id"], 0) + 1
    for item in imports:
        if item["state"] == "valid" and valid_counts[item["id"]] > 1:
            item["state"] = "conflict"
            item["errors"].append("Multiple valid imports use the same package ID")
    return {"imports": imports, "scanned_count": scanned, "bytes_scanned": bytes_scanned,
            "truncated": truncated}

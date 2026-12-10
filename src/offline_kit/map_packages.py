"""Safe lifecycle for explicitly consented, catalog-pinned regional PMTiles.

The trusted catalog is application configuration. Installed manifests are
generated from it and never trusted as configuration when read back.
"""
from __future__ import annotations

import json
import os
import re
import stat
import shutil
import tempfile
import threading
import uuid
import hashlib
import zipfile
from contextlib import ExitStack
from urllib.parse import urlsplit
import urllib.request
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from starlette.background import BackgroundTask

from .download_transport import open_https
from .maps.preview import HEADROOM, storage_for

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
EDITION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MAX_PACKAGE_BYTES = 10 * 1024 * 1024 * 1024


class TransferCancelled(Exception):
    pass


_SAFE_DIR_FLAGS = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
_SAFE_FILE_FLAGS = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
_DOWNLOAD_RECEIPT_LIMIT = 64 * 1024


def _open_safe_child(parent_fd, name, device, *, create=False):
    try:
        fd = os.open(name, _SAFE_DIR_FLAGS, dir_fd=parent_fd)
    except FileNotFoundError:
        if not create:
            raise
        try:
            os.mkdir(name, 0o700, dir_fd=parent_fd)
        except FileExistsError:
            pass
        fd = os.open(name, _SAFE_DIR_FLAGS, dir_fd=parent_fd)
    if os.fstat(fd).st_dev != device:
        os.close(fd)
        raise HTTPException(409, "Map data is on a different volume")
    return fd


def _read_bounded_at(directory_fd, name, limit, device):
    fd = os.open(name, _SAFE_FILE_FLAGS, dir_fd=directory_fd)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_dev != device or before.st_size > limit:
            raise HTTPException(409, "Downloaded map receipt is unsafe")
        chunks, total = [], 0
        while True:
            chunk = os.read(fd, min(16 * 1024, limit + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > limit:
                raise HTTPException(409, "Downloaded map receipt exceeds its size limit")
        after = os.fstat(fd)
        if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) !=
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) or
                total != before.st_size):
            raise HTTPException(409, "Downloaded map receipt changed while being read")
        return b"".join(chunks)
    finally:
        os.close(fd)


def _stage_downloaded_pmtiles_import(root, artifact, provider, root_guard=None):
    """Expose a verified download to the existing importer as a same-volume hard link.

    Direct archives share bytes with the original. ZIP imports retain an
    extracted copy. The importer makes one additional managed copy in both cases.
    """
    if root_guard:
        root_guard()
    artifact_id, edition = artifact["id"], artifact["edition"]
    fmt = artifact.get("format", "").lower()
    profile = artifact.get("installer_profile")
    zip_profile = fmt == "pmtiles-shortbread-zip" and profile == "pmtiles-v3-shortbread-zip"
    direct_profile = fmt == "pmtiles" and profile == "pmtiles-v3-region"
    if (not ID_RE.fullmatch(artifact_id) or not EDITION_RE.fullmatch(edition) or
            not (zip_profile or direct_profile)):
        raise HTTPException(409, "Map artifact is not supported by the PMTiles installer")
    try:
        free = shutil.disk_usage(root).free
    except OSError as exc:
        raise HTTPException(503, "Map storage availability could not be checked") from exc
    # A local receipt can predate transfer limits. Its pinned byte count
    # bounds the original without allowing an unbounded ZIP member.
    plan = storage_for({"max_bytes": artifact.get("bytes"), **artifact}, free)
    if plan is None:
        raise HTTPException(409, "Map installation size or profile is unsupported")
    required = plan["install_required"]
    if free < required:
        raise HTTPException(507, f"Insufficient space: need {required} bytes for map installation and reserve")
    source_name = f"{artifact_id}-{edition}{'.zip' if zip_profile else '.pmtiles'}"
    relative = f"knowledge/maps/{artifact_id}/{edition}/{source_name}"
    expected_size, expected_sha = artifact["bytes"], artifact["sha256"]

    root_fd = os.open(root, _SAFE_DIR_FLAGS)
    device = os.fstat(root_fd).st_dev
    source_fd = source_edition_fd = imports_fd = package_fd = edition_fd = None
    created_package = created_edition = False
    try:
        knowledge_fd = _open_safe_child(root_fd, "knowledge", device)
        try:
            knowledge_maps_fd = _open_safe_child(knowledge_fd, "maps", device)
        finally:
            os.close(knowledge_fd)
        try:
            source_package_fd = _open_safe_child(knowledge_maps_fd, artifact_id, device)
            try:
                source_edition_fd = _open_safe_child(source_package_fd, edition, device)
            finally:
                os.close(source_package_fd)
        finally:
            os.close(knowledge_maps_fd)

        raw_receipt = _read_bounded_at(source_edition_fd, "download-receipt.json",
                                       _DOWNLOAD_RECEIPT_LIMIT, device)
        try:
            receipt = json.loads(raw_receipt.decode("utf-8"))
        except (UnicodeError, ValueError) as exc:
            raise HTTPException(409, "Downloaded map receipt is invalid") from exc
        expected_receipt = {
            "schema_version": 1, "artifact_id": artifact_id, "edition": edition,
            "name": artifact["name"], "provider_id": artifact["provider_id"],
            "source_url": artifact["source_url"], "source_page": artifact["source_page"],
            "source_snapshot_date": artifact["source_snapshot_date"],
            "format": artifact["format"], "bytes": expected_size,
            "sha256": expected_sha, "integrity_basis": artifact["integrity_basis"],
            "license": artifact["license"], "attribution": artifact["attribution"],
            "state": "downloaded", "path": relative,
        }
        if not isinstance(receipt, dict) or any(receipt.get(key) != value
                                                for key, value in expected_receipt.items()):
            raise HTTPException(409, "Download receipt does not match the reviewed map artifact")

        source_fd = os.open(source_name, _SAFE_FILE_FLAGS, dir_fd=source_edition_fd)
        source_stat = os.fstat(source_fd)
        if (not stat.S_ISREG(source_stat.st_mode) or source_stat.st_dev != device or
                source_stat.st_size != expected_size):
            raise HTTPException(409, "Downloaded PMTiles file has an invalid size or volume")
        if zip_profile:
            digest = hashlib.sha256()
            offset = 0
            while offset < source_stat.st_size:
                chunk = os.pread(source_fd, min(1024 * 1024, source_stat.st_size - offset), offset)
                if not chunk:
                    raise HTTPException(409, "Downloaded Shortbread ZIP ended before its declared size")
                digest.update(chunk)
                offset += len(chunk)
            after_hash = os.fstat(source_fd)
            signature = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                       value.st_mtime_ns, value.st_ctime_ns)
            if signature(source_stat) != signature(after_hash) or digest.hexdigest() != expected_sha:
                raise HTTPException(409, "Downloaded Shortbread ZIP changed or failed its reviewed SHA-256")
            source_stat = after_hash
        header = os.pread(source_fd, 127, 0) if direct_profile else b""
        if direct_profile and (len(header) < 102 or header[:8] != b"PMTiles\x03"):
            raise HTTPException(409, "Downloaded map is not a valid PMTiles v3 archive")
        min_zoom, max_zoom = (header[100], header[101]) if direct_profile else (0, 14)
        if direct_profile and not 0 <= min_zoom <= max_zoom <= 22:
            raise HTTPException(409, "PMTiles zoom range is invalid")

        coverage = artifact.get("coverage")
        coords = [point for ring in coverage["coordinates"] for point in ring]
        bounds = [min(point[0] for point in coords), min(point[1] for point in coords),
                  max(point[0] for point in coords), max(point[1] for point in coords)]
        import_hash = artifact.get("inner_sha256", expected_sha) if zip_profile else expected_sha
        import_bytes = artifact.get("inner_bytes", expected_size) if zip_profile else expected_size
        manifest = {
            "id": artifact_id, "name": artifact["name"], "edition": edition,
            "source_snapshot_date": artifact["source_snapshot_date"],
            "bounds": bounds, "min_zoom": min_zoom, "max_zoom": max_zoom,
            "bytes": import_bytes, "sha256": import_hash,
            "license": artifact["license"], "attribution": artifact["attribution"],
            "build_recipe": (f"Extracted the reviewed Shortbread PMTiles v3 member from provider {provider['id']} ZIP with bounded streaming; no conversion."
                             if zip_profile else f"Prebuilt PMTiles v3 from reviewed provider {provider['id']}; no conversion."),
        }
        if zip_profile:
            manifest["renderer_profile"] = "shortbread"

        maps_fd = _open_safe_child(root_fd, "maps", device)
        try:
            imports_fd = _open_safe_child(maps_fd, "imports", device, create=True)
        finally:
            os.close(maps_fd)
        try:
            try:
                os.mkdir(artifact_id, 0o700, dir_fd=imports_fd)
                created_package = True
            except FileExistsError:
                pass
            package_fd = _open_safe_child(imports_fd, artifact_id, device)
            if created_package:
                try:
                    os.mkdir(edition, 0o700, dir_fd=package_fd)
                    created_edition = True
                except FileExistsError:
                    raise HTTPException(409, "Generated import directory is unsafe") from None
            try:
                edition_fd = _open_safe_child(package_fd, edition, device)
            except FileNotFoundError as exc:
                raise HTTPException(409, "Existing map import folder is not a generated retry entry") from exc

            if not created_edition:
                # A failed install can leave this generated import for retry.
                with os.scandir(edition_fd) as entries:
                    names = sorted(entry.name for entry in entries)
                if names != ["manifest.json", "region.pmtiles"]:
                    raise HTTPException(409, "Existing import entry is not managed by this map download")
                linked = os.stat("region.pmtiles", dir_fd=edition_fd, follow_symlinks=False)
                raw_manifest = _read_bounded_at(edition_fd, "manifest.json",
                                                64 * 1024, device)
                try:
                    prior_manifest = json.loads(raw_manifest.decode("utf-8"))
                except (UnicodeError, ValueError) as exc:
                    raise HTTPException(409, "Existing generated import manifest is invalid") from exc
                if (prior_manifest != manifest or not stat.S_ISREG(linked.st_mode) or
                        linked.st_size != import_bytes):
                    raise HTTPException(409, "Existing import entry does not match this downloaded map")
                check_fd = os.open("region.pmtiles", _SAFE_FILE_FLAGS, dir_fd=edition_fd)
                try:
                    opened = os.fstat(check_fd)
                    if (not stat.S_ISREG(opened.st_mode) or
                            (opened.st_dev, opened.st_ino, opened.st_size) !=
                            (linked.st_dev, linked.st_ino, linked.st_size)):
                        raise HTTPException(409, "Existing import archive changed during verification")
                    digest = hashlib.sha256()
                    offset = 0
                    while offset < linked.st_size:
                        chunk = os.pread(check_fd, min(1024 * 1024, linked.st_size-offset), offset)
                        if not chunk: break
                        digest.update(chunk); offset += len(chunk)
                    if offset != import_bytes or digest.hexdigest() != import_hash:
                        raise HTTPException(409, "Existing import archive does not match the reviewed map")
                finally:
                    os.close(check_fd)
            else:
                if direct_profile:
                    os.link(source_name, "region.pmtiles", src_dir_fd=source_edition_fd,
                            dst_dir_fd=edition_fd, follow_symlinks=False)
                else:
                    member_name = artifact.get("archive_member")
                    if not isinstance(member_name, str) or member_name.startswith("/") or ".." in member_name.split("/"):
                        raise HTTPException(409, "Reviewed Shortbread archive member is invalid")
                    archive_file = os.fdopen(os.dup(source_fd), "rb")
                    try:
                        archive = zipfile.ZipFile(archive_file)
                        infos = archive.infolist()
                        if len(infos) > 16 or sum(entry.file_size for entry in infos) > 16 * 1024 * 1024:
                            raise HTTPException(409, "Shortbread ZIP exceeds its extraction limits")
                        info = archive.getinfo(member_name)
                        if (info.is_dir() or info.file_size != import_bytes or
                                info.file_size < 1024 or info.file_size > 16 * 1024 * 1024 or
                                info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                            raise HTTPException(409, "Shortbread PMTiles member is invalid")
                        checksum_name = member_name.rsplit("/", 1)[0] + "/CHECKSUM.txt"
                        checksum_info = archive.getinfo(checksum_name)
                        if checksum_info.file_size > 4096:
                            raise HTTPException(409, "Shortbread ZIP checksum manifest exceeds its limit")
                        checksum = archive.read(checksum_name).decode("ascii", "strict")
                        expected_md5 = artifact.get("inner_md5")
                        expected_filename = member_name.rsplit("/", 1)[-1]
                        checksum_match = re.search(
                            r"([0-9a-f]{32})\s+[* ]?" + re.escape(expected_filename.lower()),
                            checksum.lower())
                        if not checksum_match or checksum_match.group(1) != expected_md5:
                            raise HTTPException(409, "Shortbread ZIP checksum manifest is invalid")
                        flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
                        output_fd = os.open("region.pmtiles", flags, 0o600, dir_fd=edition_fd)
                        digest, md5, total = hashlib.sha256(), hashlib.md5(), 0
                        try:
                            with archive.open(info) as source:
                                while True:
                                    chunk = source.read(1024 * 1024)
                                    if not chunk: break
                                    total += len(chunk)
                                    if total > import_bytes:
                                        raise HTTPException(409, "Shortbread PMTiles member exceeds its size limit")
                                    digest.update(chunk); md5.update(chunk)
                                    view = memoryview(chunk)
                                    while view:
                                        written = os.write(output_fd, view)
                                        if written <= 0: raise OSError("Could not write extracted PMTiles")
                                        view = view[written:]
                            if total != info.file_size or total != import_bytes or md5.hexdigest() != artifact["inner_md5"] or digest.hexdigest() != import_hash:
                                raise HTTPException(409, "Shortbread PMTiles member failed its embedded checksum")
                            archive_header = os.pread(output_fd, 127, 0)
                            if len(archive_header) < 102 or archive_header[:8] != b"PMTiles\x03" or (archive_header[100], archive_header[101]) != (0, 14):
                                raise HTTPException(409, "Extracted Shortbread archive has an unexpected PMTiles header")
                        finally:
                            os.fsync(output_fd); os.close(output_fd)
                        if total != info.file_size:
                            raise HTTPException(409, "Shortbread ZIP member was truncated")
                        if signature(source_stat) != signature(os.fstat(source_fd)):
                            raise HTTPException(409, "Downloaded Shortbread ZIP changed during extraction")
                    except (zipfile.BadZipFile, KeyError, UnicodeError, OSError) as exc:
                        raise HTTPException(409, "Shortbread ZIP could not be safely extracted") from exc
                    finally:
                        archive_file.close()
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
                manifest_fd = os.open("manifest.json", flags, 0o600, dir_fd=edition_fd)
                with os.fdopen(manifest_fd, "w", encoding="utf-8") as out:
                    json.dump(manifest, out, sort_keys=True, indent=2)
                    out.write("\n")
                    out.flush()
                    os.fsync(out.fileno())
                os.fsync(edition_fd)
        except Exception:
            if created_edition and edition_fd is not None:
                # A failed extraction can leave a member before the manifest exists.
                for name in ("manifest.json", "region.pmtiles"):
                    try:
                        os.unlink(name, dir_fd=edition_fd)
                    except OSError:
                        pass
            if created_edition:
                try:
                    os.rmdir(edition, dir_fd=package_fd)
                except OSError:
                    pass
            if created_package:
                try:
                    os.rmdir(artifact_id, dir_fd=imports_fd)
                except OSError:
                    pass
            raise
        finally:
            if edition_fd is not None:
                os.close(edition_fd)
            if package_fd is not None:
                os.close(package_fd)
            if imports_fd is not None:
                os.close(imports_fd)
    finally:
        if source_fd is not None:
            os.close(source_fd)
        if source_edition_fd is not None:
            os.close(source_edition_fd)
        os.close(root_fd)


def _valid_entry(entry):
    required = {"id", "name", "edition", "source_url", "source_snapshot_date",
                "bounds", "min_zoom", "max_zoom", "bytes", "sha256", "license",
                "attribution", "build_recipe"}
    if not isinstance(entry, dict) or not required <= entry.keys():
        return False
    if (not isinstance(entry["id"], str) or not ID_RE.fullmatch(entry["id"]) or
            not isinstance(entry["edition"], str) or not EDITION_RE.fullmatch(entry["edition"])):
        return False
    if (not isinstance(entry["bytes"], int) or isinstance(entry["bytes"], bool) or
            not 8 <= entry["bytes"] <= MAX_PACKAGE_BYTES):
        return False
    if not isinstance(entry["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
        return False
    text_fields = ("name", "license", "attribution", "build_recipe", "source_snapshot_date")
    if any(not isinstance(entry[key], str) or not entry[key].strip() for key in text_fields):
        return False
    if entry["license"].strip().lower() in {"unknown", "not recorded"}:
        return False
    url = entry["source_url"]
    if not isinstance(url, str):
        return False
    try:
        parsed_url = urlsplit(url)
        if (parsed_url.scheme != "https" or not parsed_url.hostname or
                parsed_url.username is not None or parsed_url.password is not None):
            return False
    except ValueError:
        return False
    try:
        if not isinstance(entry["bounds"], (list, tuple)) or len(entry["bounds"]) != 4:
            return False
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in entry["bounds"]):
            return False
        west, south, east, north = (float(x) for x in entry["bounds"])
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            return False
        zooms = (entry["min_zoom"], entry["max_zoom"])
        if any(not isinstance(x, int) or isinstance(x, bool) for x in zooms):
            return False
        if not (0 <= zooms[0] <= zooms[1] <= 22):
            return False
    except (TypeError, ValueError):
        return False
    return True


class RegionPackages:
    def __init__(self, root: Path, catalog: list[dict], fetch=None, root_guard=None, admission=None):
        self.root = Path(root)
        valid = [e for e in catalog if _valid_entry(e)] if isinstance(catalog, list) else []
        counts = {}
        for entry in valid:
            counts[entry["id"]] = counts.get(entry["id"], 0) + 1
        # Ambiguous package identity must never silently select one of two
        # trusted catalog records based on JSON order.
        self.catalog = {e["id"]: e for e in valid if counts[e["id"]] == 1}
        self.fetch = fetch or self._fetch
        self.root_guard = root_guard or (lambda: None)
        self.admission = admission
        self._verification_cache = {}
        self.recovery_issues = []
        self._recovery_lock = threading.RLock()
        self._active_stages = set()
        self._active_lock = threading.Lock()
        self._jobs = {}
        self._active_jobs = {}
        self._jobs_lock = threading.Lock()
        self._package_locks = {package_id: threading.RLock() for package_id in self.catalog}

    @staticmethod
    def _managed_directory(path):
        """Return true only for a plain directory containing package-owned files."""
        try:
            if path.is_symlink() or not path.is_dir():
                return False
            children = list(path.iterdir())
            if any(child.name not in {"region.pmtiles", "manifest.json"} or
                   child.is_symlink() or not child.is_file() for child in children):
                return False
            return True
        except OSError:
            return False

    @staticmethod
    def _record_for(item):
        record = {k: v for k, v in item.items() if k != "source_url"}
        record.update({"verification_state": "verified", "installed_state": "installed",
                       "verified_sha256": item["sha256"]})
        return record

    @staticmethod
    def _is_user_import(package_id, record):
        manifest = record.get("manifest") if isinstance(record, dict) else None
        if (not isinstance(manifest, dict) or manifest.get("origin") != "user-import" or
                manifest.get("source_import") != f"maps/imports/{package_id}/{record.get('edition')}"):
            return False
        from .map_imports import _validate_manifest
        valid, _errors = _validate_manifest(manifest, package_id, record.get("edition"))
        return bool(valid and manifest.get("verified_sha256") == manifest.get("sha256") and
                    manifest.get("verification_state") == "verified" and
                    manifest.get("installed_state") == "installed")

    def _recover(self):
        with self._recovery_lock:
            return self._recover_locked()

    def _recover_locked(self):
        """Reconcile only catalog-owned package paths after interrupted lifecycle work."""
        staging, packages, registry = self._paths()
        installed = self._installed(registry)
        issues = []

        # Complete an install/update interrupted after package promotion but
        # before the registry transaction. Only the current trusted edition
        # may be adopted, and only after the full catalog hash verifies.
        if packages.is_dir():
            for package_dir in packages.iterdir():
                package_id = package_dir.name
                if package_id == "registry.json" or not ID_RE.fullmatch(package_id):
                    continue
                item = self.catalog.get(package_id)
                if item is None or package_dir.is_symlink() or not package_dir.is_dir():
                    continue
                edition_dir = package_dir / item["edition"]
                current = installed.get(package_id, {})
                if edition_dir.exists() and current.get("edition") != item["edition"]:
                    archive = edition_dir / "region.pmtiles"
                    if (self._managed_directory(edition_dir) and
                            self._verified_archive(archive, item) == "verified"):
                        updated = dict(installed)
                        updated[package_id] = {"edition": item["edition"],
                                               "manifest": self._record_for(item)}
                        self._atomic_json(registry, updated)
                        installed = updated
                        old_edition = current.get("edition")
                        old_dir = package_dir / old_edition if isinstance(old_edition, str) else None
                        if old_dir and old_dir != edition_dir and self._managed_directory(old_dir):
                            shutil.rmtree(old_dir)
                    else:
                        issues.append(f"Unverified interrupted package preserved: {package_id}/{item['edition']}")
                elif current.get("edition") == item["edition"]:
                    # Finish cleanup if a crash followed the registry swap in
                    # an update but preceded deletion of the previous edition.
                    for old_dir in package_dir.iterdir():
                        if (old_dir != edition_dir and not old_dir.is_symlink() and
                                EDITION_RE.fullmatch(old_dir.name) and self._managed_directory(old_dir)):
                            shutil.rmtree(old_dir)

        # A removal first moves its edition into staging and then commits the
        # registry. Restore it if the registry still references that edition;
        # otherwise finish deleting that exact managed tombstone.
        if staging.is_dir():
            for tombstone in staging.iterdir():
                if not self._managed_directory(tombstone):
                    continue
                match = None
                for candidate_id in sorted(self.catalog, key=len, reverse=True):
                    prefix = f"remove-{candidate_id}-"
                    edition_candidate = tombstone.name[len(prefix):]
                    if tombstone.name.startswith(prefix) and EDITION_RE.fullmatch(edition_candidate):
                        match = (candidate_id, edition_candidate)
                        break
                if match is None:
                    continue
                package_id, edition = match
                prior = installed.get(package_id, {})
                target = packages / package_id / edition
                if prior.get("edition") == edition:
                    if target.exists() or target.is_symlink():
                        issues.append(f"Removal recovery conflict preserved: {package_id}/{edition}")
                    else:
                        target.parent.mkdir(exist_ok=True)
                        os.replace(tombstone, target)
                elif package_id in self.catalog:
                    shutil.rmtree(tombstone)

            # Stale partial files are safe to remove only when their names map
            # to a current trusted package and no in-process transfer owns them.
            with self._active_lock:
                active = set(self._active_stages)
            for partial in staging.iterdir():
                for package_id, item in self.catalog.items():
                    prefix = f"{package_id}-{item['edition']}-"
                    if (partial.name.startswith(prefix) and partial.name.endswith(".part") and
                            partial not in active and not partial.is_symlink() and partial.is_file()):
                        partial.unlink()
                        break

        self.recovery_issues = issues

    @staticmethod
    def _fetch(url, output, expected_bytes, progress_callback=None, cancel_event=None):
        request = urllib.request.Request(url, headers={"User-Agent": "OFFLINE-KIT/1.0"})
        with open_https(request, timeout=30) as response:
            final_url = response.geturl()
            if not final_url.startswith("https://"):
                raise ValueError("Package source redirected away from HTTPS")
            # The caller creates a unique staging file with mkstemp. Reopen
            # that inode without following a swapped symlink.
            flags = os.O_WRONLY | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(output, flags)
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                os.close(fd)
                raise ValueError("Package staging target is not a regular file")
            target = os.fdopen(fd, "wb")
            total = 0
            with target:
                while chunk := response.read(1024 * 1024):
                    if cancel_event is not None and cancel_event.is_set():
                        raise TransferCancelled("Transfer cancelled by user")
                    total += len(chunk)
                    if total > expected_bytes:
                        raise ValueError("Package exceeded its declared size")
                    target.write(chunk)
                    if progress_callback is not None:
                        progress_callback(total, expected_bytes)
                if cancel_event is not None and cancel_event.is_set():
                    raise TransferCancelled("Transfer cancelled by user")
                target.flush()
                os.fsync(target.fileno())

    def _set_job(self, job_id, **changes):
        with self._jobs_lock:
            job = self._jobs.get(job_id)
            if job is not None:
                job.update(changes)

    def _package_lock_for(self, package_id):
        with self._jobs_lock:
            return self._package_locks.setdefault(package_id, threading.RLock())

    def _run_install_job(self, job_id, package_id, cancel_event):
        if self.admission and not self.admission.enter(job_id, cancel_event):
            self._set_job(job_id, state="cancelled", error="Map installation cancelled while waiting for Maps to become available")
            with self._jobs_lock:
                if self._active_jobs.get(package_id) == job_id:
                    del self._active_jobs[package_id]
            self.admission.release(job_id)
            return
        self._set_job(job_id, state="downloading")
        def progress(done, total):
            self._set_job(job_id, state="verifying" if done >= total else "downloading",
                          bytes_done=done, bytes_total=total)
        def begin_activation():
            with self._jobs_lock:
                if cancel_event.is_set():
                    raise TransferCancelled("Transfer cancelled before activation")
                job = self._jobs.get(job_id)
                if job is not None:
                    job["state"] = "activating"
        try:
            self.install(package_id, True, progress_callback=progress, cancel_event=cancel_event,
                         activation_callback=begin_activation)
        except Exception as exc:
            cancelled = cancel_event.is_set()
            error = exc.detail if isinstance(exc, HTTPException) else str(exc)
            self._set_job(job_id, state="cancelled" if cancelled else "failed", error=error)
        else:
            # Use the immutable catalog size; do not read the mutable job
            # dictionary outside its lock while the polling client is active.
            self._set_job(job_id, state="installed",
                          bytes_done=self.catalog[package_id]["bytes"])
        finally:
            if self.admission:
                self.admission.release(job_id)
            with self._jobs_lock:
                if self._active_jobs.get(package_id) == job_id:
                    del self._active_jobs[package_id]

    def start_install(self, package_id, consent):
        if consent is not True:
            raise HTTPException(400, "Explicit user consent is required before regional map installation")
        item = self.catalog.get(package_id)
        if item is None:
            raise HTTPException(404, "Unknown or unverified regional package")
        with self._package_locks[package_id]:
            with self._jobs_lock:
                active = self._active_jobs.get(package_id)
                if active:
                    return {k: v for k, v in self._jobs[active].items() if not k.startswith("_")}
                # Bound retained job metadata; completed jobs are only needed while
                # a client is polling the current operation.
                for job_id, job in list(self._jobs.items()):
                    if job["state"] in {"installed", "failed", "cancelled"}:
                        del self._jobs[job_id]
                job_id = uuid.uuid4().hex
                if self.admission:
                    self.admission.reserve(job_id)
                cancel_event = threading.Event()
                job = {"job_id": job_id, "package_id": package_id, "state": "queued",
                       "bytes_done": 0, "bytes_total": item["bytes"], "error": None}
                self._jobs[job_id] = job
                self._active_jobs[package_id] = job_id
                worker = threading.Thread(target=self._run_install_job,
                                          args=(job_id, package_id, cancel_event), daemon=True)
                job["_cancel_event"] = cancel_event
                try:
                    worker.start()
                except Exception:
                    if self.admission:
                        self.admission.release(job_id)
                    self._active_jobs.pop(package_id, None)
                    self._jobs.pop(job_id, None)
                    raise
                return {k: v for k, v in job.items() if not k.startswith("_")}

    def _run_import_install_job(self, job_id, package_id, edition, expected_sha256, cancel_event):
        if self.admission and not self.admission.enter(job_id, cancel_event):
            self._set_job(job_id, state="cancelled", error="Map installation cancelled while waiting for Maps to become available")
            with self._jobs_lock:
                if self._active_jobs.get(package_id) == job_id:
                    del self._active_jobs[package_id]
            self.admission.release(job_id)
            return
        self._set_job(job_id, state="copying")
        def progress(done, total):
            self._set_job(job_id, state="copying", bytes_done=done, bytes_total=total)
        def begin_activation():
            with self._jobs_lock:
                if cancel_event.is_set():
                    raise TransferCancelled("Import cancelled before activation")
                job = self._jobs.get(job_id)
                if job is not None:
                    job["state"] = "activating"
        try:
            result = self.install_import(package_id, edition, True, expected_sha256,
                                         progress_callback=progress, cancel_event=cancel_event,
                                         activation_callback=begin_activation)
        except Exception as exc:
            cancelled = cancel_event.is_set()
            error = exc.detail if isinstance(exc, HTTPException) else str(exc)
            self._set_job(job_id, state="cancelled" if cancelled else "failed", error=error)
        else:
            self._set_job(job_id, state="installed", bytes_done=result["bytes"])
        finally:
            if self.admission:
                self.admission.release(job_id)
            with self._jobs_lock:
                if self._active_jobs.get(package_id) == job_id:
                    del self._active_jobs[package_id]

    def start_import_install(self, package_id, edition, consent, expected_sha256):
        if consent is not True:
            raise HTTPException(400, "Explicit user consent is required before map import installation")
        if (not isinstance(package_id, str) or not ID_RE.fullmatch(package_id) or
                not isinstance(edition, str) or not EDITION_RE.fullmatch(edition) or
                not isinstance(expected_sha256, str) or
                not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)):
            raise HTTPException(400, "Map import selection is invalid")
        if package_id in self.catalog:
            raise HTTPException(409, "Import ID conflicts with a trusted regional package")
        from .map_imports import import_id_is_unique, read_import_manifest
        if not import_id_is_unique(self.root, package_id, edition, self.root_guard):
            raise HTTPException(409, "Import ID is ambiguous; keep one edition in maps/imports and scan again")
        try:
            item = read_import_manifest(self.root, package_id, edition, self.root_guard)
        except (OSError, ValueError) as exc:
            raise HTTPException(409, f"Map import is invalid or unavailable: {exc}") from exc
        if item["sha256"] != expected_sha256:
            raise HTTPException(409, "Map import changed since preview; scan it again before installation")
        _staging, _packages, registry = self._paths()
        installed = self._installed(registry)
        if package_id in installed:
            raise HTTPException(409, "A package with this ID is already installed")
        lock = self._package_lock_for(package_id)
        with lock:
            with self._jobs_lock:
                active = self._active_jobs.get(package_id)
                if active:
                    raise HTTPException(409, "A regional package operation is already active for this ID")
                for old_job_id, job in list(self._jobs.items()):
                    if job["state"] in {"installed", "failed", "cancelled"}:
                        del self._jobs[old_job_id]
                job_id = uuid.uuid4().hex
                if self.admission:
                    self.admission.reserve(job_id)
                cancel_event = threading.Event()
                job = {"job_id": job_id, "package_id": package_id, "state": "queued",
                       "edition": edition, "sha256": expected_sha256,
                       "bytes_done": 0, "bytes_total": item["bytes"], "error": None}
                self._jobs[job_id] = job
                self._active_jobs[package_id] = job_id
                worker = threading.Thread(target=self._run_import_install_job,
                                          args=(job_id, package_id, edition, expected_sha256,
                                                cancel_event), daemon=True)
                job["_cancel_event"] = cancel_event
                try:
                    worker.start()
                except Exception:
                    if self.admission:
                        self.admission.release(job_id)
                    self._active_jobs.pop(package_id, None)
                    self._jobs.pop(job_id, None)
                    raise
                return {key: value for key, value in job.items() if not key.startswith("_")}

    def install_import(self, package_id, edition, consent, expected_sha256,
                       progress_callback=None, cancel_event=None, activation_callback=None):
        if consent is not True:
            raise HTTPException(400, "Explicit user consent is required before map import installation")
        if (not isinstance(package_id, str) or not ID_RE.fullmatch(package_id) or
                not isinstance(edition, str) or not EDITION_RE.fullmatch(edition) or
                not isinstance(expected_sha256, str) or
                not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)):
            raise HTTPException(400, "Map import selection is invalid")
        if package_id in self.catalog:
            raise HTTPException(409, "Import ID conflicts with a trusted regional package")
        lock = self._package_lock_for(package_id)
        with lock:
            return self._install_import_locked(package_id, edition, expected_sha256,
                                               progress_callback, cancel_event,
                                               activation_callback)

    def _install_import_locked(self, package_id, edition, expected_sha256,
                               progress_callback, cancel_event, activation_callback):
        from .map_imports import copy_import_to_stage, import_id_is_unique, read_import_manifest
        if not import_id_is_unique(self.root, package_id, edition, self.root_guard):
            raise HTTPException(409, "Import ID is ambiguous; keep one edition in maps/imports and scan again")
        try:
            item = read_import_manifest(self.root, package_id, edition, self.root_guard)
        except (OSError, ValueError) as exc:
            raise HTTPException(409, f"Map import is invalid or unavailable: {exc}") from exc
        if item["sha256"] != expected_sha256:
            raise HTTPException(409, "Map import changed since preview; scan it again before installation")
        self._recover()
        staging, packages, registry = self._paths(create=True)
        installed = self._installed(registry)
        if package_id in installed:
            raise HTTPException(409, "A package with this ID is already installed")
        required = item["bytes"] + HEADROOM
        if shutil.disk_usage(self.root).free < required:
            raise HTTPException(507, f"Insufficient space: need {required} bytes to preserve the import and install a managed copy")

        package_dir = packages / package_id
        if package_dir.is_symlink():
            raise HTTPException(409, "Regional package destination is unsafe")
        package_dir.mkdir(exist_ok=True)
        final_dir = package_dir / edition
        record = {**item, "origin": "user-import",
                  "source_import": f"maps/imports/{package_id}/{edition}",
                  "verification_state": "verified", "installed_state": "installed",
                  "verified_sha256": item["sha256"]}

        if final_dir.exists():
            if (self._managed_directory(final_dir) and
                    self._verified_archive(final_dir / "region.pmtiles", item) == "verified"):
                try:
                    prior_manifest = json.loads((final_dir / "manifest.json").read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    prior_manifest = {}
                if (prior_manifest.get("origin") == "user-import" and
                        prior_manifest.get("id") == package_id and
                        prior_manifest.get("edition") == edition and
                        prior_manifest.get("sha256") == item["sha256"]):
                    self._atomic_json(registry, {**installed,
                        package_id: {"edition": edition, "manifest": record}})
                    return {"installed": True, "id": package_id, "edition": edition,
                            "bytes": item["bytes"], "verified_sha256": item["sha256"],
                            "recovered": True}
            raise HTTPException(409, "An unregistered package path already exists; it was preserved")

        stage_dir = Path(tempfile.mkdtemp(prefix=f"import-{package_id}-{edition}-", dir=staging))
        stage = stage_dir / "region.pmtiles"
        stage_fd = os.open(stage, os.O_CREAT | os.O_EXCL | os.O_WRONLY |
                           getattr(os, "O_NOFOLLOW", 0), 0o600)
        os.close(stage_fd)
        registered = False
        try:
            try:
                copied = copy_import_to_stage(self.root, package_id, edition, stage,
                                              expected_sha256, self.root_guard,
                                              progress_callback, cancel_event)
            except InterruptedError as exc:
                raise TransferCancelled(str(exc)) from exc
            if copied["bytes"] != item["bytes"] or copied["sha256"] != item["sha256"]:
                raise ValueError("Map import changed during installation")
            if cancel_event is not None and cancel_event.is_set():
                raise TransferCancelled("Import cancelled before activation")
            if activation_callback:
                activation_callback()
            manifest_fd = os.open(stage_dir / "manifest.json",
                                  os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(manifest_fd, "w", encoding="utf-8") as stream:
                json.dump(record, stream, sort_keys=True, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            directory_fd = os.open(stage_dir, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            if final_dir.exists() or final_dir.is_symlink():
                raise HTTPException(409, "Regional package destination appeared during import; it was preserved")
            os.rename(stage_dir, final_dir)
            updated = {**installed, package_id: {"edition": edition, "manifest": record}}
            self._atomic_json(registry, updated)
            registered = True
            return {"installed": True, "id": package_id, "edition": edition,
                    "bytes": item["bytes"], "verified_sha256": item["sha256"]}
        except HTTPException:
            raise
        except Exception as exc:
            # A fully verified promoted edition is retained if registry writing
            # failed, so a later explicit install can validate and adopt it.
            raise HTTPException(502, f"Map import was not installed: {exc}") from exc
        finally:
            if stage_dir.exists() and not stage_dir.is_symlink():
                shutil.rmtree(stage_dir, ignore_errors=True)

    def job_status(self, job_id):
        with self._jobs_lock:
            job = self._jobs.get(job_id)
            return ({k: v for k, v in job.items() if not k.startswith("_")}
                    if job is not None else None)

    def job_summaries(self, limit=64):
        """Return bounded, sanitized progress records without raw exceptions."""
        fields = ("job_id", "package_id", "state", "bytes_done", "bytes_total")
        with self._jobs_lock:
            jobs = list(self._jobs.values())[-min(max(int(limit), 1), 64):]
            summaries = []
            for job in reversed(jobs):
                summary = {key: job.get(key) for key in fields}
                if "edition" in job:
                    summary.update(edition=job["edition"], sha256=job["sha256"])
                state = summary.get("state")
                summary["message"] = (
                    "Map operation failed. Check the map details and available SSD space, then retry."
                    if state == "failed" else
                    "Map operation was cancelled."
                    if state == "cancelled" else None
                )
                summaries.append(summary)
            return summaries

    def cancel_job(self, job_id):
        with self._jobs_lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            event = job.get("_cancel_event")
            if event is not None and job["state"] in {"queued", "downloading", "copying", "verifying"}:
                event.set()
            return {k: v for k, v in job.items() if not k.startswith("_")}

    def _paths(self, create=False):
        self.root_guard()
        staging = self.root / "maps/staging"
        packages = self.root / "maps/packages/regions"
        registry = packages / "registry.json"
        for path in (self.root, self.root / "maps", staging, self.root / "maps/packages", packages):
            if path.exists() and path.is_symlink():
                raise HTTPException(409, "Map storage path contains a symlink")
            if create:
                path.mkdir(exist_ok=True)
        return staging, packages, registry

    @staticmethod
    def _atomic_json(path, data):
        from .map_registry import SEARCH, change_registry

        def replace_tiles(registry):
            search = registry.get(SEARCH)
            registry.clear()
            registry.update(data)
            if search is not None:
                registry[SEARCH] = search

        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            change_registry(directory, replace_tiles)
        finally:
            os.close(directory)

    def _installed(self, registry):
        if not registry.exists():
            return {}
        if registry.is_symlink():
            raise HTTPException(409, "Regional package registry is unsafe")
        try:
            value = json.loads(registry.read_text(encoding="utf-8"))
            if not isinstance(value, dict):
                raise ValueError("registry root must be an object")
            from .map_registry import SEARCH
            if not isinstance(value.pop(SEARCH, {}), dict):
                raise ValueError("Invalid search registry")
            for package_id, record in value.items():
                manifest = record.get("manifest") if isinstance(record, dict) else None
                size = manifest.get("bytes") if isinstance(manifest, dict) else None
                sha256 = manifest.get("sha256") if isinstance(manifest, dict) else None
                if (not isinstance(package_id, str) or not ID_RE.fullmatch(package_id) or
                        not isinstance(record, dict) or
                        not isinstance(record.get("edition"), str) or
                        not EDITION_RE.fullmatch(record["edition"]) or
                        not isinstance(manifest, dict) or not isinstance(size, int) or
                        isinstance(size, bool) or not 8 <= size <= MAX_PACKAGE_BYTES or
                        not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256)):
                    raise ValueError("registry contains an unsafe package record")
            return value
        except (OSError, ValueError):
            raise HTTPException(409, "Regional package registry is corrupt; previous packages were preserved")

    def _verified_archive(self, path, expected):
        try:
            st = path.stat(follow_symlinks=False)
        except OSError:
            return "unavailable"
        if not path.is_file() or path.is_symlink() or st.st_size != expected["bytes"]:
            return "corrupted"
        key = str(path)
        identity = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        cached = self._verification_cache.get(key)
        if cached and cached[0] == identity:
            return cached[1]
        try:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            with path.open("rb") as stream:
                valid = digest.hexdigest() == expected["sha256"] and stream.read(8) == b"PMTiles\x03"
        except OSError:
            return "unavailable"
        state = "verified" if valid else "corrupted"
        self._verification_cache[key] = (identity, state)
        return state

    def listing(self):
        self._recover()
        staging, packages, registry = self._paths()
        installed = self._installed(registry)
        results = []
        for item in sorted(self.catalog.values(), key=lambda x: x["id"]):
            prior = installed.get(item["id"], {})
            state = "not_installed"
            if prior:
                target = packages / item["id"] / str(prior.get("edition", "")) / "region.pmtiles"
                state = "unavailable"
                if (target.is_file() and not target.is_symlink() and
                        not target.parent.is_symlink() and not target.parent.parent.is_symlink()):
                    state = (self._verified_archive(target, item)
                             if prior.get("edition") == item["edition"] else "incompatible")
            old_bytes = (prior.get("manifest", {}).get("bytes", 0)
                         if isinstance(prior.get("manifest"), dict) else 0)
            results.append({**item, "disk_required_bytes": item["bytes"] * 2 + HEADROOM + old_bytes,
                            "installed": bool(prior), "installed_edition": prior.get("edition"),
                            "verification_state": state})
        for package_id, prior in sorted(installed.items()):
            if package_id in self.catalog or not self._is_user_import(package_id, prior):
                continue
            item = prior["manifest"]
            target = packages / package_id / prior["edition"] / "region.pmtiles"
            state = "unavailable"
            if (target.is_file() and not target.is_symlink() and
                    not target.parent.is_symlink() and not target.parent.parent.is_symlink()):
                state = self._verified_archive(target, item)
            results.append({**item, "disk_required_bytes": item["bytes"] + HEADROOM,
                            "installed": True, "installed_edition": prior["edition"],
                            "verification_state": state})
        return {"packages": results, "installed_count": len(installed),
                "global_overview_independent": True,
                "recovery_issues": list(self.recovery_issues)}

    def install(self, package_id, consent, progress_callback=None, cancel_event=None,
                activation_callback=None):
        lock = self._package_locks.get(package_id)
        if lock is None:
            raise HTTPException(404, "Unknown or unverified regional package")
        with lock:
            return self._install_locked(package_id, consent, progress_callback,
                                        cancel_event, activation_callback)

    def _install_locked(self, package_id, consent, progress_callback, cancel_event,
                        activation_callback):
        if consent is not True:
            raise HTTPException(400, "Explicit user consent is required before regional map installation")
        item = self.catalog.get(package_id)
        if item is None:
            raise HTTPException(404, "Unknown or unverified regional package")
        self._recover()
        staging, packages, registry = self._paths(create=True)
        installed = self._installed(registry)
        usage = shutil.disk_usage(self.root)
        old_bytes = (installed.get(package_id, {}).get("manifest", {}).get("bytes", 0)
                     if isinstance(installed.get(package_id, {}).get("manifest"), dict) else 0)
        required = item["bytes"] * 2 + HEADROOM + old_bytes
        if usage.free < required:
            raise HTTPException(507, f"Insufficient space: need {required} bytes including staging and headroom")

        package_dir = packages / package_id
        if package_dir.exists() and package_dir.is_symlink():
            raise HTTPException(409, "Regional package destination is unsafe")
        package_dir.mkdir(exist_ok=True)
        final_dir = package_dir / item["edition"]
        if final_dir.exists():
            if self._managed_directory(final_dir) and self._verified_archive(final_dir / "region.pmtiles", item) == "corrupted":
                shutil.rmtree(final_dir)
            else:
                raise HTTPException(409, "This package edition already exists; it was preserved for recovery")
        registry_updated = False
        old_edition = installed.get(package_id, {}).get("edition")
        if old_edition and not EDITION_RE.fullmatch(str(old_edition)):
            raise HTTPException(409, "Installed package metadata is unsafe; existing package was preserved")
        old_target = package_dir / old_edition if old_edition else None
        stage = None
        try:
            if cancel_event is not None and cancel_event.is_set():
                raise TransferCancelled("Transfer cancelled by user")
            fd, stage_name = tempfile.mkstemp(prefix=f"{package_id}-{item['edition']}-", suffix=".part", dir=staging)
            os.close(fd)
            stage = Path(stage_name)
            stage_stat = stage.stat(follow_symlinks=False)
            with self._active_lock:
                self._active_stages.add(stage)
            if getattr(self.fetch, "__func__", None) is RegionPackages._fetch:
                self.fetch(item["source_url"], stage, item["bytes"], progress_callback, cancel_event)
            else:
                self.fetch(item["source_url"], stage, item["bytes"])
            if cancel_event is not None and cancel_event.is_set():
                raise TransferCancelled("Transfer cancelled by user")
            current_stage = stage.stat(follow_symlinks=False)
            if (not stat.S_ISREG(current_stage.st_mode) or
                    (current_stage.st_dev, current_stage.st_ino) != (stage_stat.st_dev, stage_stat.st_ino)):
                raise ValueError("Package staging file changed during transfer")
            digest = hashlib.sha256()
            read_fd = os.open(stage, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(read_fd, "rb") as stream:
                opened = os.fstat(stream.fileno())
                if (not stat.S_ISREG(opened.st_mode) or
                        (opened.st_dev, opened.st_ino) != (stage_stat.st_dev, stage_stat.st_ino)):
                    raise ValueError("Package staging file changed before verification")
                if opened.st_size != item["bytes"]:
                    raise ValueError("Downloaded package size does not match its manifest")
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                stream.seek(0)
                if digest.hexdigest() != item["sha256"] or stream.read(8) != b"PMTiles\x03":
                    raise ValueError("Downloaded package checksum or PMTiles header is invalid")
            if cancel_event is not None and cancel_event.is_set():
                raise TransferCancelled("Transfer cancelled before activation")
            if activation_callback is not None:
                activation_callback()
            os.mkdir(final_dir)
            os.replace(stage, final_dir / "region.pmtiles")
            record = self._record_for(item)
            (final_dir / "manifest.json").write_text(json.dumps(record, sort_keys=True, indent=2), encoding="utf-8")
            updated = dict(installed)
            updated[package_id] = {"edition": item["edition"], "manifest": record}
            self._atomic_json(registry, updated)
            registry_updated = True
            if old_target and old_target != final_dir and old_target.exists() and not old_target.is_symlink():
                try:
                    shutil.rmtree(old_target)
                except OSError:
                    return {"installed": True, "id": package_id, "edition": item["edition"],
                            "verified_sha256": digest.hexdigest(), "cleanup_pending": True,
                            "detail": "New edition is installed; previous edition cleanup needs retry",
                            "global_overview_independent": True}
            return {"installed": True, "id": package_id, "edition": item["edition"],
                    "verified_sha256": digest.hexdigest(), "global_overview_independent": True}
        except HTTPException:
            raise
        except Exception as exc:
            if final_dir.exists() and not registry_updated:
                shutil.rmtree(final_dir, ignore_errors=True)
            raise HTTPException(502, f"Regional package was not installed: {exc}")
        finally:
            if stage is not None:
                with self._active_lock:
                    self._active_stages.discard(stage)
            if stage is not None and (stage.exists() or stage.is_symlink()):
                stage.unlink()

    def remove(self, package_id, consent):
        if not isinstance(package_id, str) or not ID_RE.fullmatch(package_id):
            raise HTTPException(404, "Unknown regional package")
        lock = self._package_lock_for(package_id)
        with lock:
            with self._recovery_lock:
                return self._remove_locked(package_id, consent)

    def _remove_locked(self, package_id, consent):
        if consent is not True:
            raise HTTPException(400, "Explicit user consent is required before removing a regional map")
        with self._jobs_lock:
            active_job = self._active_jobs.get(package_id)
            if active_job and self._jobs[active_job]["state"] in {
                    "queued", "downloading", "copying", "verifying", "activating"}:
                raise HTTPException(409, "Cancel or finish the regional transfer before removal")
        self._recover()
        staging, packages, registry = self._paths(create=True)
        installed = self._installed(registry)
        prior = installed.get(package_id)
        if not prior:
            if package_id not in self.catalog:
                raise HTTPException(404, "Unknown regional package")
            return {"removed": False, "id": package_id, "detail": "Package is not installed",
                    "global_overview_independent": True}
        if package_id not in self.catalog and not self._is_user_import(package_id, prior):
            raise HTTPException(404, "Unknown or unverified regional package")
        edition = prior.get("edition", "")
        if not EDITION_RE.fullmatch(str(edition)):
            raise HTTPException(409, "Installed package metadata is unsafe; nothing was removed")
        package_dir = packages / package_id
        target = package_dir / edition
        if package_dir.is_symlink() or (target.exists() and target.is_symlink()):
            raise HTTPException(409, "Installed package path is unsafe; nothing was removed")
        tombstone = staging / f"remove-{package_id}-{edition}"
        if tombstone.exists() or tombstone.is_symlink():
            raise HTTPException(409, "A prior interrupted removal needs manual recovery; package was preserved")
        try:
            os.replace(target, tombstone)
        except OSError as exc:
            raise HTTPException(409, f"Installed package is missing or cannot be moved safely; registry preserved: {exc}")
        updated = dict(installed)
        del updated[package_id]
        try:
            self._atomic_json(registry, updated)
        except Exception:
            os.replace(tombstone, target)
            raise
        try:
            shutil.rmtree(tombstone, ignore_errors=False)
        except OSError as exc:
            return {"removed": True, "id": package_id, "cleanup_pending": True,
                    "detail": f"Package was unregistered; temporary cleanup needs retry: {exc}",
                    "global_overview_independent": True}
        try:
            package_dir.rmdir()
        except OSError:
            pass
        return {"removed": True, "id": package_id, "global_overview_independent": True}


def register_region_packages(app, root: Path, catalog_path: Path | None = None, fetch=None,
                             root_guard=None, identity=None, open_file=None,
                             map_source_catalog_loader=None, require_write=None,
                             admission=None):
    path = catalog_path or Path(__file__).resolve().parents[2] / "config/map-package-catalog.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        entries = raw.get("packages", []) if isinstance(raw, dict) else []
    except (OSError, ValueError):
        entries = []
    manager = RegionPackages(root, entries, fetch=fetch, root_guard=root_guard,
                             admission=admission)
    region_slots = threading.BoundedSemaphore(8)
    import_scan_slot = threading.Lock()

    def require_map_write(request: Request):
        if require_write is None:
            raise HTTPException(503, "Map write confirmation is not configured")
        require_write(request)

    from .maps.world_api import register_world
    register_world(app, manager, require_map_write)

    if open_file is not None and identity is not None:
        @app.api_route("/api/maps/regions/{package_id}/region.pmtiles", methods=["GET", "HEAD"])
        def region_archive(package_id: str, request: Request):
            manager._recover()
            staging, packages, registry = manager._paths()
            installed = manager._installed(registry).get(package_id)
            if not installed:
                raise HTTPException(404, "Verified current regional package is not installed")
            item = manager.catalog.get(package_id)
            if item is None:
                if not manager._is_user_import(package_id, installed):
                    raise HTTPException(404, "Unknown regional package")
                item = installed["manifest"]
            if installed.get("edition") != item["edition"]:
                raise HTTPException(404, "Verified current regional package is not installed")
            if manager._verified_archive(
                    packages / package_id / item["edition"] / "region.pmtiles", item) != "verified":
                raise HTTPException(409, "Regional package is unavailable or failed integrity verification")
            relative = f"maps/packages/regions/{package_id}/{item['edition']}/region.pmtiles"
            if not region_slots.acquire(timeout=2):
                raise HTTPException(503, "Regional map reads busy; retry", headers={"Retry-After": "1"})
            stack = ExitStack()
            stack.callback(region_slots.release)
            try:
                fd, _, st = stack.enter_context(open_file(root, identity, relative, "maps"))
                signature = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
                cache_key = str(packages / package_id / item["edition"] / "region.pmtiles")
                cached = manager._verification_cache.get(cache_key)
                if not cached or cached[0] != signature:
                    digest = hashlib.sha256()
                    offset = 0
                    while offset < st.st_size:
                        chunk = os.pread(fd, min(1024 * 1024, st.st_size - offset), offset)
                        if not chunk:
                            break
                        digest.update(chunk)
                        offset += len(chunk)
                    after = os.fstat(fd)
                    after_signature = (after.st_dev, after.st_ino, after.st_size,
                                       after.st_mtime_ns, after.st_ctime_ns)
                    if (offset != item["bytes"] or digest.hexdigest() != item["sha256"] or
                            os.pread(fd, 8, 0) != b"PMTiles\x03" or after_signature != signature):
                        raise HTTPException(409, "Regional package integrity check failed")
                    manager._verification_cache[cache_key] = (signature, "verified")
                etag = '"' + item["sha256"] + '"'
                headers = {"Accept-Ranges": "bytes", "ETag": etag, "Cache-Control": "no-store"}
                size, start, end, code = st.st_size, 0, st.st_size - 1, 200
                if request.headers.get("if-none-match") == etag:
                    stack.close()
                    return Response(status_code=304, headers=headers)
                requested = request.headers.get("range")
                if requested and request.headers.get("if-range", etag) == etag:
                    match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", requested)
                    if not match or not any(match.groups()):
                        raise HTTPException(416, "One byte range required", headers={"Content-Range": f"bytes */{size}"})
                    a, b = match.groups()
                    if a:
                        start, end = int(a), min(int(b), size - 1) if b else size - 1
                    else:
                        start, end = max(0, size - int(b)), size - 1
                    if start > end or start >= size or end - start + 1 > 4 * 1024 * 1024:
                        raise HTTPException(416, "Range outside archive or exceeds 4 MiB",
                                            headers={"Content-Range": f"bytes */{size}"})
                    code = 206
                    headers["Content-Range"] = f"bytes {start}-{end}/{size}"
                headers["Content-Length"] = str(end - start + 1)
                if request.method == "HEAD":
                    stack.close()
                    return Response(status_code=code, headers=headers,
                                    media_type="application/octet-stream")

                def chunks():
                    try:
                        offset = start
                        while offset <= end:
                            with open_file(root, identity, relative, "maps") as (_, _, current):
                                current_signature = (current.st_dev, current.st_ino, current.st_size,
                                                     current.st_mtime_ns, current.st_ctime_ns)
                                if current_signature != signature:
                                    raise OSError("Regional archive changed during read")
                            data = os.pread(fd, min(65536, end - offset + 1), offset)
                            if not data:
                                raise OSError("Incomplete regional archive read")
                            offset += len(data)
                            yield data
                    finally:
                        stack.close()
                return StreamingResponse(chunks(), status_code=code, headers=headers,
                                         media_type="application/octet-stream",
                                         background=BackgroundTask(stack.close))
            except BaseException:
                stack.close()
                raise

    @app.get("/api/maps/regions")
    def region_list():
        return manager.listing()

    @app.post("/api/maps/imports/scan")
    def map_import_scan(request: Request):
        require_map_write(request)
        from .map_imports import scan_imports
        if not import_scan_slot.acquire(blocking=False):
            raise HTTPException(409, "A map import scan is already in progress")
        try:
            _staging, _packages, registry = manager._paths()
            installed = manager._installed(registry)
            reserved = set(manager.catalog) | set(installed)
            return scan_imports(root, reserved_ids=reserved, root_guard=root_guard)
        except OSError as exc:
            raise HTTPException(409, "Map import folder is unavailable or contains an unsafe path") from exc
        finally:
            import_scan_slot.release()

    @app.post("/api/maps/imports/{package_id}/{edition}/install")
    def map_import_install(package_id: str, edition: str, body: dict, request: Request):
        from fastapi.responses import JSONResponse
        require_map_write(request)
        return JSONResponse(status_code=202, content=manager.start_import_install(
            package_id, edition, body.get("consent") is True, body.get("sha256")))

    @app.post("/api/maps/downloads/{artifact_id}/{edition}/install")
    def map_download_install(artifact_id: str, edition: str, body: dict, request: Request):
        """Install a verified downloaded PMTiles original without removing it."""
        from fastapi.responses import JSONResponse

        require_map_write(request)
        if body.get("consent") is not True:
            raise HTTPException(400, "Explicit user consent is required before map installation")
        if (not isinstance(artifact_id, str) or not ID_RE.fullmatch(artifact_id) or
                not isinstance(edition, str) or not EDITION_RE.fullmatch(edition)):
            raise HTTPException(400, "Downloaded map selection is invalid")
        if map_source_catalog_loader is None:
            from .map_source_catalog import load_catalog
            catalog = load_catalog()
        else:
            catalog = map_source_catalog_loader()
        artifacts = [item for item in catalog.get("artifacts", [])
                     if isinstance(item, dict) and item.get("id") == artifact_id]
        if len(artifacts) != 1:
            raise HTTPException(404, "Unknown downloaded map")
        artifact = artifacts[0]
        providers = {item.get("id"): item for item in catalog.get("providers", [])
                     if isinstance(item, dict)}
        from .map_source_catalog import is_downloadable
        if not is_downloadable(artifact, providers.get(artifact.get("provider_id"))):
            raise HTTPException(409, "This artifact has no reviewed install profile")
        if not artifact.get("source_snapshot_date"):
            raise HTTPException(409, "A verified source snapshot date is required before installation")
        if artifact.get("edition") != edition:
            raise HTTPException(409, "Downloaded map edition changed; review it again")
        expected_sha = artifact.get("sha256")
        if body.get("sha256") != expected_sha:
            raise HTTPException(409, "Downloaded map changed since preview; review it again")
        if artifact_id in manager.catalog:
            raise HTTPException(409, "Map artifact ID conflicts with a configured regional package")
        _staging, _packages, registry = manager._paths()
        if artifact_id in manager._installed(registry):
            raise HTTPException(409, "This map is already installed")
        _stage_downloaded_pmtiles_import(root, artifact, providers[artifact["provider_id"]],
                                         root_guard)
        import_sha = (artifact.get("inner_sha256")
                      if artifact.get("installer_profile") == "pmtiles-v3-shortbread-zip"
                      else expected_sha)
        return JSONResponse(status_code=202, content=manager.start_import_install(
            artifact_id, edition, True, import_sha))

    @app.post("/api/maps/regions/{package_id}/install")
    def region_install(package_id: str, body: dict, request: Request):
        from fastapi.responses import JSONResponse
        require_map_write(request)
        return JSONResponse(status_code=202,
                            content=manager.start_install(package_id, body.get("consent") is True))

    @app.get("/api/maps/regions/jobs/{job_id}")
    def region_job(job_id: str):
        job = manager.job_status(job_id)
        if job is None:
            raise HTTPException(404, "Regional map transfer is no longer available")
        return job

    @app.get("/api/maps/regions/jobs")
    def region_jobs():
        return {"jobs": manager.job_summaries()}

    @app.post("/api/maps/regions/jobs/{job_id}/cancel")
    def region_job_cancel(job_id: str, request: Request):
        require_map_write(request)
        job = manager.cancel_job(job_id)
        if job is None:
            raise HTTPException(404, "Regional map transfer is no longer available")
        return job

    @app.post("/api/maps/regions/{package_id}/remove")
    def region_remove(package_id: str, body: dict, request: Request):
        require_map_write(request)
        return manager.remove(package_id, body.get("consent") is True)

    return manager

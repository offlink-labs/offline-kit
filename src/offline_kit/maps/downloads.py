"""Explicit, streamed map artifact downloads into the local SSD workspace.

Downloads preserve source bytes and receipts. They do not install, convert,
index, register or open map data.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import threading
import time
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request

from ..download_transport import open_https
from .preview import HEADROOM, MAX_ARTIFACT_BYTES, compatibility_reason, storage_for

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
EDITION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
CHUNK_SIZE = 1024 * 1024
MAX_LOCAL_DOWNLOADS = 256
RECEIPT_LIMIT = 64 * 1024
MAX_LOCAL_MAP_FILES = 512
MAX_LOCAL_MAP_ENTRIES = 10_000
MAX_LOCAL_MAP_DEPTH = 6
LOCAL_MAP_SUFFIXES = (".osm.pbf", ".pmtiles", ".mbtiles", ".gpkg", ".geojson", ".json",
                      ".pbf", ".shp", ".kml", ".kmz", ".tiff", ".tif")
# Internal bookkeeping is not a map dataset. Keep JSON map data discoverable.
INTERNAL_MAP_FILES = {"registry.json", "manifest.json", "download-receipt.json"}
IGNORED_MAP_DIRS = {"fonts", "sprites", "styles", "glyphs"}


class DownloadCancelled(Exception):
    pass


def _artifact(catalog, artifact_id):
    entries = catalog.get("artifacts", []) if isinstance(catalog, dict) else []
    matches = [e for e in entries if isinstance(e, dict) and e.get("id") == artifact_id]
    if len(matches) != 1:
        raise HTTPException(404, "Unknown map download")
    item = matches[0]
    providers = {p.get("id"): p for p in catalog.get("providers", []) if isinstance(p, dict)}
    from ..map_source_catalog import is_downloadable
    if not is_downloadable(item, providers.get(item.get("provider_id"))):
        raise HTTPException(409, "This map source is not verified for download")
    url = item.get("source_url")
    try:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError
    except (TypeError, ValueError):
        raise HTTPException(409, "Map source URL is invalid") from None
    for key, regex in (("id", ID_RE), ("edition", EDITION_RE)):
        if not isinstance(item.get(key), str) or not regex.fullmatch(item[key]):
            raise HTTPException(409, "Map source identity is invalid")
    expected = item.get("bytes")
    maximum = item.get("max_bytes")
    if (not isinstance(expected, int) or isinstance(expected, bool) or expected < 1 or
            not isinstance(maximum, int) or isinstance(maximum, bool) or
            maximum < expected or maximum > MAX_ARTIFACT_BYTES):
        raise HTTPException(409, "Map source size is not bounded")
    digest = item.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise HTTPException(409, "Map source checksum is unavailable")
    suffix = item.get("format", "").lower()
    extensions = {"pmtiles": ".pmtiles", "pmtiles-shortbread-zip": ".zip", "osm.pbf": ".osm.pbf", "pbf": ".pbf", "mbtiles": ".mbtiles", "gpkg": ".gpkg", "geopackage": ".gpkg"}
    extension = extensions.get(suffix)
    if extension is None:
        raise HTTPException(409, "Map source format is not supported for download")
    return item, expected, maximum, digest, extension


def _open_directory(parent_fd: int, name: str, create: bool, expected_device: int) -> int:
    try:
        fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0), dir_fd=parent_fd)
    except FileNotFoundError:
        if not create:
            raise
        os.mkdir(name, 0o700, dir_fd=parent_fd)
        fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0), dir_fd=parent_fd)
    if os.fstat(fd).st_dev != expected_device:
        os.close(fd)
        raise HTTPException(409, "Map download folder is on a different volume")
    return fd


def _ensure_workspace(root: Path, guard):
    if guard:
        guard()
    root = Path(root)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0))
    return fd


def _check_download_space(root, artifact, *, require_installer=False):
    try:
        free = shutil.disk_usage(root).free
    except OSError as exc:
        raise HTTPException(503, "Map storage availability could not be checked") from exc
    plan = storage_for(artifact, free)
    if plan is None and require_installer:
        raise HTTPException(409, "No bounded, supported installer for this map edition")
    # Older download-only requests may still save raw data, without preparing it.
    required = plan["download_required"] if plan else artifact["bytes"] + HEADROOM
    if free < required:
        raise HTTPException(507, f"Insufficient space: need {required} bytes including map storage and reserve")


def _download(root, artifact, expected, maximum, expected_sha, extension, cancel, progress, opener=None, root_guard=None):
    root_fd = _ensure_workspace(root, root_guard)
    device = os.fstat(root_fd).st_dev
    partial_name = f".{artifact['id']}-{artifact['edition']}.part"
    final_name = f"{artifact['id']}-{artifact['edition']}{extension}"
    try:
        # The job may have waited for another transfer since its preview.
        _check_download_space(root, artifact)
        knowledge_fd = _open_directory(root_fd, "knowledge", True, device)
        try:
            maps_fd = _open_directory(knowledge_fd, "maps", True, device)
        finally:
            os.close(knowledge_fd)
        try:
            artifact_fd = _open_directory(maps_fd, artifact["id"], True, device)
            try:
                edition_fd = _open_directory(artifact_fd, artifact["edition"], True, device)
            finally:
                os.close(artifact_fd)
        finally:
            os.close(maps_fd)
    except FileNotFoundError as exc:
        os.close(root_fd)
        raise HTTPException(409, "The knowledge folder is unavailable") from exc
    except Exception:
        os.close(root_fd)
        raise
    try:
        if root_guard:
            root_guard()
        for name in (final_name, "download-receipt.json", ".download-receipt.part"):
            try:
                os.stat(name, dir_fd=edition_fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            raise HTTPException(409, "Map file or receipt already exists. Review the saved edition before retrying.")
        request = urllib.request.Request(artifact["source_url"], headers={"User-Agent": "OFFLINE-KIT map downloader"})
        request_source = opener.open if opener else open_https
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(partial_name, flags, 0o600, dir_fd=edition_fd)
        total = 0
        digest = hashlib.sha256()
        try:
            with os.fdopen(fd, "wb", closefd=True) as stream, request_source(request, timeout=30) as response:
                content_length = response.headers.get("Content-Length")
                if content_length and (not content_length.isdigit() or int(content_length) != expected):
                    raise ValueError("Provider size differs from the reviewed map edition")
                while True:
                    if root_guard:
                        root_guard()
                    if cancel.is_set():
                        raise DownloadCancelled("Download cancelled")
                    chunk = response.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > maximum or total > expected:
                        raise ValueError("Map source exceeded the reviewed size limit")
                    stream.write(chunk)
                    digest.update(chunk)
                    progress(total, expected)
                stream.flush()
                os.fsync(stream.fileno())
            if total != expected:
                raise ValueError("Map source ended before the reviewed size")
            if digest.hexdigest() != expected_sha:
                raise ValueError("Map source checksum does not match the reviewed edition")
            if cancel.is_set():
                raise DownloadCancelled("Download cancelled")
            if root_guard:
                root_guard()
            receipt = {"schema_version": 1, "artifact_id": artifact["id"], "edition": artifact["edition"],
                       "name": artifact["name"], "provider_id": artifact["provider_id"],
                       "source_url": artifact["source_url"], "source_page": artifact["source_page"],
                       "source_snapshot_date": artifact["source_snapshot_date"], "format": artifact["format"],
                       "bytes": total, "sha256": expected_sha, "integrity_basis": artifact["integrity_basis"],
                       "license": artifact["license"], "attribution": artifact["attribution"],
                       "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "state": "downloaded", "path": f"knowledge/maps/{artifact['id']}/{artifact['edition']}/{final_name}"}
            receipt_tmp = ".download-receipt.part"
            receipt_fd = os.open(receipt_tmp, flags, 0o600, dir_fd=edition_fd)
            try:
                with os.fdopen(receipt_fd, "w", encoding="utf-8") as out:
                    json.dump(receipt, out, sort_keys=True, indent=2)
                    out.write("\n"); out.flush(); os.fsync(out.fileno())
                # A second process can publish during the transfer. Never replace
                # either file, including a receipt for another format or digest.
                os.link(partial_name, final_name, src_dir_fd=edition_fd,
                        dst_dir_fd=edition_fd, follow_symlinks=False)
                try:
                    os.link(receipt_tmp, "download-receipt.json", src_dir_fd=edition_fd,
                            dst_dir_fd=edition_fd, follow_symlinks=False)
                except Exception:
                    if os.path.samestat(os.stat(partial_name, dir_fd=edition_fd, follow_symlinks=False),
                                        os.stat(final_name, dir_fd=edition_fd, follow_symlinks=False)):
                        os.unlink(final_name, dir_fd=edition_fd)
                    raise
                os.unlink(partial_name, dir_fd=edition_fd)
            finally:
                os.unlink(receipt_tmp, dir_fd=edition_fd)
            os.fsync(edition_fd)
            return receipt
        except Exception:
            try:
                os.unlink(partial_name, dir_fd=edition_fd)
            except FileNotFoundError:
                pass
            raise
    finally:
        os.close(edition_fd)
        os.close(root_fd)


class MapDownloads:
    """One serialized transfer queue with bounded in-memory job records."""
    def __init__(self, root, catalog_loader, *, root_guard=None, opener=None, admission=None):
        self.root = Path(root)
        self.catalog_loader = catalog_loader
        self.root_guard = root_guard
        self.opener = opener
        self.admission = admission
        self.jobs, self.active = {}, None
        self.lock = threading.RLock()

    def start(self, artifact_id, consent, *, edition=None, sha256=None):
        if consent is not True:
            raise HTTPException(400, "Explicit consent is required for this map download")
        catalog = self.catalog_loader()
        item, expected, maximum, digest, extension = _artifact(catalog, artifact_id)
        if (edition, sha256) != (None, None) and (edition, sha256) != (item['edition'], digest):
            raise HTTPException(409, "Map edition changed. Refresh the map options before downloading.")
        provider = next((entry for entry in catalog.get('providers', [])
                         if isinstance(entry, dict) and entry.get('id') == item['provider_id']), {})
        with self.lock:
            if self.active:
                job = self.jobs[self.active]
                if (job["artifact_id"], job["edition"], job["sha256"]) == (artifact_id, item["edition"], digest):
                    return {k:v for k,v in job.items() if not k.startswith("_")}
                raise HTTPException(409, "Another map transfer is active; wait for it to finish")
            if self.root_guard:
                self.root_guard()
            _check_download_space(self.root, item, require_installer=edition is not None)
            for key in list(self.jobs):
                if self.jobs[key]["state"] in {"downloaded", "failed", "cancelled"}:
                    del self.jobs[key]
            job_id = uuid.uuid4().hex
            if self.admission:
                self.admission.reserve(job_id)
            cancel = threading.Event()
            job = {"job_id":job_id,"artifact_id":artifact_id,"edition":item["edition"],"sha256":digest,"name":item['name'],"source_name":provider.get('name'),"state":"queued","bytes_done":0,"bytes_total":expected,"error":None,"_cancel":cancel}
            self.jobs[job_id] = job; self.active = job_id
            def run():
                try:
                    if self.admission and not self.admission.enter(job_id, cancel):
                        job.update(state="cancelled", error="Map download cancelled while waiting for Maps to become available")
                        return
                    job["state"] = "downloading"
                    receipt = _download(self.root,item,expected,maximum,digest,extension,cancel,
                        lambda done,total: job.update(bytes_done=done,bytes_total=total),self.opener,self.root_guard)
                    job.update(state="downloaded",bytes_done=receipt["bytes"],receipt=receipt)
                except Exception as exc:
                    job.update(state="cancelled" if isinstance(exc,DownloadCancelled) else "failed",error=str(exc))
                finally:
                    if self.admission:
                        self.admission.release(job_id)
                    with self.lock:
                        if self.active == job_id: self.active = None
            worker = threading.Thread(target=run, daemon=True)
            try:
                worker.start()
            except Exception:
                if self.admission:
                    self.admission.release(job_id)
                self.jobs.pop(job_id, None)
                if self.active == job_id:
                    self.active = None
                raise
            return {k:v for k,v in job.items() if not k.startswith("_")}

    def status(self, job_id):
        with self.lock:
            job=self.jobs.get(job_id)
            return {k:v for k,v in job.items() if not k.startswith("_")} if job else None

    def list_jobs(self):
        """Return bounded, presentation-safe transfer summaries for Downloads."""
        fields = ("job_id", "artifact_id", "edition", "sha256", "name", "source_name", "state", "bytes_done", "bytes_total", "error")
        with self.lock:
            return [{key: job.get(key) for key in fields} for job in self.jobs.values()]

    def list_local_downloads(self):
        """List completed catalog downloads still present under knowledge/maps.

        Receipts identify downloads across app restarts. The listing checks the
        receipt and file identity without rereading large map payloads; install
        rechecks the pinned digest before using any downloaded bytes.
        """
        root_fd = _ensure_workspace(self.root, self.root_guard)
        device = os.fstat(root_fd).st_dev
        held = []

        def optional_dir(parent, name, *, keep=False):
            try:
                fd = _open_directory(parent, name, False, device)
            except FileNotFoundError:
                return None
            if keep:
                held.append(fd)
            return fd

        results = []
        overflow = False
        try:
            knowledge_fd = optional_dir(root_fd, "knowledge", keep=True)
            maps_fd = optional_dir(knowledge_fd, "maps", keep=True) if knowledge_fd is not None else None
            if maps_fd is None:
                return {"downloads": [], "truncated": False}

            catalog = self.catalog_loader()
            current = {}
            from ..map_source_catalog import is_downloadable
            providers = {p.get("id"): p for p in catalog.get("providers", []) if isinstance(p, dict)}
            for item in catalog.get("artifacts", []):
                if (isinstance(item, dict) and item.get("id")
                        and is_downloadable(item, providers.get(item.get("provider_id")))
                        and compatibility_reason(item) is None):
                    current.setdefault(item["id"], []).append(item)
            required = ("schema_version", "artifact_id", "edition", "name", "provider_id", "source_url",
                        "source_page", "source_snapshot_date", "format", "bytes", "sha256", "integrity_basis",
                        "license", "attribution", "state", "path")

            with os.scandir(maps_fd) as entries:
                artifact_ids = []
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False) and ID_RE.fullmatch(entry.name):
                        artifact_ids.append(entry.name)
                        if len(artifact_ids) > MAX_LOCAL_DOWNLOADS:
                            overflow = True
                            break

            for artifact_id in sorted(artifact_ids[:MAX_LOCAL_DOWNLOADS]):
                artifact_fd = optional_dir(maps_fd, artifact_id)
                if artifact_fd is None:
                    continue
                try:
                    with os.scandir(artifact_fd) as entries:
                        editions = []
                        for entry in entries:
                            if entry.is_dir(follow_symlinks=False) and EDITION_RE.fullmatch(entry.name):
                                editions.append(entry.name)
                                if len(editions) > MAX_LOCAL_DOWNLOADS:
                                    overflow = True
                                    break
                finally:
                    os.close(artifact_fd)
                if overflow and len(editions) > MAX_LOCAL_DOWNLOADS:
                    break

                for edition in sorted(editions):
                    if len(results) >= MAX_LOCAL_DOWNLOADS:
                        overflow = True
                        break
                    artifact_fd = optional_dir(maps_fd, artifact_id)
                    if artifact_fd is None:
                        continue
                    try:
                        edition_fd = optional_dir(artifact_fd, edition)
                    finally:
                        os.close(artifact_fd)
                    if edition_fd is None:
                        continue
                    try:
                        try:
                            receipt_fd = os.open("download-receipt.json", os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=edition_fd)
                        except FileNotFoundError:
                            continue
                        try:
                            receipt_stat = os.fstat(receipt_fd)
                            if (not stat.S_ISREG(receipt_stat.st_mode) or receipt_stat.st_dev != device or
                                    receipt_stat.st_size > RECEIPT_LIMIT):
                                continue
                            with os.fdopen(os.dup(receipt_fd), "rb") as stream:
                                receipt = json.loads(stream.read(RECEIPT_LIMIT + 1).decode("utf-8"))
                        finally:
                            os.close(receipt_fd)

                        if (not isinstance(receipt, dict) or any(key not in receipt for key in required) or
                                receipt.get("schema_version") != 1 or receipt.get("artifact_id") != artifact_id or
                                receipt.get("edition") != edition or receipt.get("state") != "downloaded" or
                                not isinstance(receipt.get("name"), str) or not isinstance(receipt.get("format"), str) or
                                type(receipt.get("bytes")) is not int or not 1 <= receipt["bytes"] <= MAX_ARTIFACT_BYTES or
                                not isinstance(receipt.get("sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", receipt["sha256"])):
                            continue
                        extension = {"pmtiles": ".pmtiles", "pmtiles-shortbread-zip": ".zip", "osm.pbf": ".osm.pbf",
                                     "pbf": ".pbf", "mbtiles": ".mbtiles", "gpkg": ".gpkg", "geopackage": ".gpkg"}.get(receipt["format"])
                        if not extension:
                            continue
                        filename = f"{artifact_id}-{edition}{extension}"
                        relative = f"knowledge/maps/{artifact_id}/{edition}/{filename}"
                        if receipt.get("path") != relative:
                            continue

                        state, file_bytes = "missing", 0
                        try:
                            file_fd = os.open(filename, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=edition_fd)
                        except FileNotFoundError:
                            file_fd = None
                        if file_fd is not None:
                            try:
                                file_stat = os.fstat(file_fd)
                                if stat.S_ISREG(file_stat.st_mode) and file_stat.st_dev == device:
                                    file_bytes = file_stat.st_size
                                    state = "downloaded" if file_bytes == receipt["bytes"] else "changed"
                            finally:
                                os.close(file_fd)
                        matches = [candidate for candidate in current.get(artifact_id, [])
                                   if all(candidate.get(k) == receipt[k] for k in (
                                       "edition", "sha256", "bytes", "format", "provider_id", "name",
                                       "source_url", "source_page", "source_snapshot_date", "license",
                                       "attribution", "integrity_basis"))]
                        source = matches[0] if len(matches) == 1 else None
                        results.append({
                            "id": artifact_id, "artifact_id": artifact_id, "edition": edition,
                            "name": receipt["name"], "format": receipt["format"],
                            "source_snapshot_date": receipt.get("source_snapshot_date"),
                            "bytes": receipt["bytes"], "file_bytes": file_bytes, "sha256": receipt["sha256"],
                            "license": receipt.get("license"), "attribution": receipt.get("attribution"),
                            "source_page": receipt.get("source_page"), "path": relative, "state": state,
                            "installable": bool(source) and state == "downloaded",
                            "renderer_profile": source.get("renderer_profile") if source else None,
                            "inner_bytes": source.get("inner_bytes") if source else None,
                        })
                    except (OSError, UnicodeError, ValueError, json.JSONDecodeError):
                        continue
                    finally:
                        os.close(edition_fd)
                if len(results) >= MAX_LOCAL_DOWNLOADS:
                    overflow = True
                    break

            return {"downloads": sorted(results, key=lambda item: (item["name"].casefold(), item["edition"])),
                    "truncated": overflow}
        finally:
            for fd in reversed(held):
                os.close(fd)
            os.close(root_fd)

    def list_local_map_files(self):
        """Discover map datasets across the known SSD map folders.

        This deliberately reads only directory entries and stat metadata. It
        never opens map payloads, follows symlinks, or searches the whole SSD.
        """
        root_fd = _ensure_workspace(self.root, self.root_guard)
        device = os.fstat(root_fd).st_dev
        files, seen = [], set()
        entries_seen = 0
        truncated = False
        roots = (("maps", "raw"), ("maps", "derived"), ("maps", "imports"),
                 ("maps", "packages"), ("knowledge", "maps"))
        try:
            pending = [(parts, 0) for parts in roots]
            while pending:
                parts, depth = pending.pop()
                parent_fd = root_fd
                owned_fds = []
                try:
                    for component in parts:
                        try:
                            child_fd = _open_directory(parent_fd, component, False, device)
                        except FileNotFoundError:
                            child_fd = None
                        if child_fd is None:
                            break
                        owned_fds.append(child_fd)
                        parent_fd = child_fd
                    else:
                        with os.scandir(parent_fd) as entries:
                            child_dirs = []
                            for entry in entries:
                                entries_seen += 1
                                if entries_seen > MAX_LOCAL_MAP_ENTRIES:
                                    truncated = True
                                    break
                                if entry.name.startswith(".") or entry.name in IGNORED_MAP_DIRS:
                                    continue
                                try:
                                    mode = entry.stat(follow_symlinks=False)
                                except OSError:
                                    continue
                                if stat.S_ISDIR(mode.st_mode):
                                    if depth < MAX_LOCAL_MAP_DEPTH:
                                        child_dirs.append(entry.name)
                                    continue
                                if (not stat.S_ISREG(mode.st_mode) or mode.st_dev != device or
                                        entry.name.endswith((".part", ".partial", ".tmp", ".bak", ".corrupt")) or
                                        entry.name.casefold() in INTERNAL_MAP_FILES):
                                    continue
                                lower_name = entry.name.lower()
                                suffix = next((value for value in LOCAL_MAP_SUFFIXES if lower_name.endswith(value)), None)
                                if suffix is None:
                                    continue
                                path_parts = (*parts, entry.name)
                                local_path = "/".join(path_parts)
                                if local_path == "maps/packages/global-overview/world.pmtiles" or local_path in seen:
                                    continue
                                seen.add(local_path)
                                name = entry.name[:-len(suffix)] or entry.name
                                if name.casefold() == "region" and len(parts) >= 2:
                                    name = parts[-2]
                                files.append({
                                    "path": local_path,
                                    "name": name,
                                    "format": suffix[1:].upper(),
                                    "bytes": mode.st_size,
                                    "category": ("download" if parts[0] == "knowledge" else
                                                 "import" if len(parts) > 1 and parts[1] == "imports" else
                                                 "package" if len(parts) > 1 and parts[1] == "packages" else "local"),
                                })
                                if len(files) >= MAX_LOCAL_MAP_FILES:
                                    truncated = True
                                    break
                            if not truncated:
                                pending.extend(((*parts, name), depth + 1) for name in child_dirs)
                except OSError:
                    continue
                finally:
                    for fd in reversed(owned_fds):
                        os.close(fd)
                if truncated:
                    break
            files.sort(key=lambda item: (item["name"].casefold(), item["path"].casefold()))
            return {"files": files, "truncated": truncated}
        finally:
            os.close(root_fd)

    def cancel(self, job_id):
        with self.lock:
            job=self.jobs.get(job_id)
            if job is None:return None
            if job["state"] in {"queued","downloading"}:job["_cancel"].set()
            return {k:v for k,v in job.items() if not k.startswith("_")}


class _DownloadRequest:
    """Small dict-backed body model to keep this module's API contract explicit."""
    @staticmethod
    async def read(request):
        try:
            value = await request.json()
        except Exception:
            raise HTTPException(400, "Invalid map download request") from None
        if not isinstance(value, dict) or set(value) not in ({"artifact_id", "consent"}, {"artifact_id", "consent", "edition", "sha256"}):
            raise HTTPException(400, "Choose a map artifact and confirm its download")
        return value


def register_map_downloads(app, root, catalog_loader, *, require_write, root_guard=None, opener=None, admission=None):
    """Register authenticated download job routes; no source URL comes from clients."""
    manager = MapDownloads(root, catalog_loader, root_guard=root_guard, opener=opener,
                            admission=admission)
    router = APIRouter()

    @router.post("/api/maps/downloads", status_code=202)
    async def start_download(request: Request):
        require_write(request)
        data = await _DownloadRequest.read(request)
        return manager.start(**data)

    @router.get("/api/maps/downloads/jobs/{job_id}")
    def download_status(job_id: str):
        if not re.fullmatch(r"[a-f0-9]{32}", job_id):
            raise HTTPException(404, "Map download job not found")
        result = manager.status(job_id)
        if result is None:
            raise HTTPException(404, "Map download job not found")
        return result

    @router.get("/api/maps/downloads/jobs")
    def download_jobs():
        return {"jobs": manager.list_jobs()}

    @router.get("/api/maps/downloads/local")
    def local_downloads():
        return manager.list_local_downloads()

    @router.get("/api/maps/files/local")
    def local_map_files():
        return manager.list_local_map_files()

    @router.post("/api/maps/downloads/jobs/{job_id}/cancel")
    def cancel_download(job_id: str, request: Request):
        require_write(request)
        if not re.fullmatch(r"[a-f0-9]{32}", job_id):
            raise HTTPException(404, "Map download job not found")
        result = manager.cancel(job_id)
        if result is None:
            raise HTTPException(404, "Map download job not found")
        return result

    app.include_router(router)
    return manager

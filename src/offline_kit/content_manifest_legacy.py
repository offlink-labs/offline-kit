"""Pure v1/v2 manifest compatibility; existing download consumers retain v2."""
import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlparse

SCHEMA_VERSION = 2
DESTINATION_ROOTS = {"knowledge", "maps", "datasets", "installers"}
CONNECTORS = {"direct_https", "kiwix_zim"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


class ManifestError(ValueError):
    """Raised when a registry cannot safely be used."""


def _require_keys(record, allowed, label):
    unknown = set(record) - allowed
    if unknown:
        raise ManifestError(f"Unknown {label} field(s): {', '.join(sorted(unknown))}")


def _id(value, label):
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise ManifestError(f"Invalid {label}: {value!r}")
    return value


def _https_url(value, label):
    if not isinstance(value, str):
        raise ManifestError(f"{label} must be a HTTPS URL")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ManifestError(f"{label} must be a credential-free HTTPS URL")
    return value


def _destination(value):
    if not isinstance(value, str):
        raise ManifestError("destination must be a relative path")
    path = Path(value)
    if path.is_absolute() or not path.parts or ".." in path.parts or path.parts[0] not in DESTINATION_ROOTS:
        raise ManifestError(f"Unsafe destination: {value!r}")
    return value


def _positive_int(value, label):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ManifestError(f"{label} must be a positive integer")
    return value


def migrate_v1(data):
    """Convert legacy schema v1 data to v2 without changing *data*."""
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ManifestError("Expected schema_version 1")
    _require_keys(data, {"schema_version", "packs"}, "manifest")
    if not isinstance(data.get("packs"), list):
        raise ManifestError("packs must be a list")
    packs, sources = [], []
    for pack in data["packs"]:
        if not isinstance(pack, dict):
            raise ManifestError("pack must be an object")
        _require_keys(pack, {"id", "description", "manual_url", "files"}, "v1 pack")
        pack_id = _id(pack.get("id"), "pack id")
        result = {"id": pack_id, "description": pack.get("description", "")}
        if not isinstance(result["description"], str):
            raise ManifestError("pack description must be a string")
        if "manual_url" in pack:
            result["manual_url"] = _https_url(pack["manual_url"], "manual_url")
        packs.append(result)
        files = pack.get("files", [])
        if not isinstance(files, list):
            raise ManifestError("files must be a list")
        for file in files:
            if not isinstance(file, dict):
                raise ManifestError("v1 file must be an object")
            _require_keys(file, {"id", "url", "path", "max_mb", "refresh_days", "license", "source_page", "format", "estimated_mb", "sha256", "version", "index_policy", "enabled_by_default", "notice"}, "v1 file")
            if "url" not in file or "path" not in file or "max_mb" not in file or "license" not in file or "format" not in file:
                raise ManifestError("v1 file requires id, url, path, max_mb, license, and format")
            source = {
                "id": file.get("id"), "pack": pack_id, "connector": "direct_https",
                "source_url": file["url"], "destination": file["path"],
                "format": file["format"], "max_bytes": int(float(file["max_mb"]) * 1_000_000),
                "refresh_days": file.get("refresh_days", 90), "license": file["license"],
            }
            if "source_page" in file: source["source_page"] = file["source_page"]
            if "estimated_mb" in file: source["estimated_bytes"] = int(float(file["estimated_mb"]) * 1_000_000)
            if "sha256" in file: source["publisher_sha256"] = file["sha256"]
            for key in ("version", "index_policy", "enabled_by_default", "notice"):
                if key in file: source[key] = file[key]
            sources.append(source)
    return {"schema_version": SCHEMA_VERSION, "packs": packs, "sources": sources}


def validate_v2(data):
    """Return canonical v2 data or raise ManifestError without filesystem effects."""
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise ManifestError("Expected schema_version 2")
    _require_keys(data, {"schema_version", "packs", "sources"}, "manifest")
    if not isinstance(data.get("packs"), list) or not isinstance(data.get("sources"), list):
        raise ManifestError("packs and sources must be lists")
    packs, pack_ids = [], set()
    for pack in data["packs"]:
        if not isinstance(pack, dict): raise ManifestError("pack must be an object")
        _require_keys(pack, {"id", "description", "manual_url", "hide_when_content_at"}, "pack")
        pack_id = _id(pack.get("id"), "pack id")
        if pack_id in pack_ids: raise ManifestError(f"Duplicate pack ID: {pack_id}")
        pack_ids.add(pack_id)
        description = pack.get("description", "")
        if not isinstance(description, str): raise ManifestError("pack description must be a string")
        item = {"id": pack_id, "description": description}
        if "manual_url" in pack: item["manual_url"] = _https_url(pack["manual_url"], "manual_url")
        if "hide_when_content_at" in pack:
            paths = pack["hide_when_content_at"]
            if not isinstance(paths, list) or not paths or len(paths) > 8:
                raise ManifestError("hide_when_content_at must be a non-empty list of up to 8 SSD-relative folders")
            checked_paths = []
            for value in paths:
                if (not isinstance(value, str) or "\\" in value or "\x00" in value):
                    raise ManifestError("hide_when_content_at entries must be safe SSD-relative folders")
                path = Path(value)
                if (path.is_absolute() or not path.parts or ".." in path.parts or
                        path.parts[0] not in {"knowledge", "maps", "datasets", "models"}):
                    raise ManifestError(f"Unsafe hide_when_content_at folder: {value!r}")
                if path.as_posix() != value or value in checked_paths:
                    raise ManifestError("hide_when_content_at entries must be unique normalized paths")
                checked_paths.append(value)
            item["hide_when_content_at"] = checked_paths
        packs.append(item)
    sources, source_ids, destinations = [], set(), set()
    allowed = {"id", "pack", "connector", "source_url", "source_page", "destination", "format", "version", "edition", "notice", "estimated_bytes", "max_bytes", "refresh_days", "license", "publisher_sha256", "reviewed_sha256", "index_policy", "enabled_by_default", "published_at", "verified_at"}
    required = {"id", "pack", "connector", "source_url", "destination", "format", "max_bytes", "refresh_days", "license"}
    for source in data["sources"]:
        if not isinstance(source, dict): raise ManifestError("source must be an object")
        _require_keys(source, allowed, "source")
        missing = required - set(source)
        if missing: raise ManifestError(f"Source missing required field(s): {', '.join(sorted(missing))}")
        item = dict(source)
        item["id"] = _id(item["id"], "source id")
        if item["id"] in source_ids: raise ManifestError(f"Duplicate source ID: {item['id']}")
        source_ids.add(item["id"])
        item["pack"] = _id(item["pack"], "source pack")
        if item["pack"] not in pack_ids: raise ManifestError(f"Unknown source pack: {item['pack']}")
        if item["connector"] not in CONNECTORS: raise ManifestError(f"Unsupported connector: {item['connector']!r}")
        if item["connector"] == "kiwix_zim":
            if item.get("index_policy") != "kiwix_native":
                raise ManifestError("kiwix_zim sources require index_policy kiwix_native")
            if not isinstance(item.get("edition"), str) or not item["edition"].strip():
                raise ManifestError("kiwix_zim sources require an edition")
        item["source_url"] = _https_url(item["source_url"], "source_url")
        if "source_page" in item: item["source_page"] = _https_url(item["source_page"], "source_page")
        item["destination"] = _destination(item["destination"])
        if item["destination"] in destinations: raise ManifestError(f"Duplicate destination: {item['destination']}")
        destinations.add(item["destination"])
        if not isinstance(item["format"], str) or not item["format"]: raise ManifestError("format must be a non-empty string")
        item["max_bytes"] = _positive_int(item["max_bytes"], "max_bytes")
        item["refresh_days"] = _positive_int(item["refresh_days"], "refresh_days")
        if not isinstance(item["license"], str) or not item["license"].strip(): raise ManifestError("license must be a non-empty string")
        if "notice" in item and (not isinstance(item["notice"], str) or not item["notice"].strip()):
            raise ManifestError("notice must be a non-empty string")
        if "estimated_bytes" in item: item["estimated_bytes"] = _positive_int(item["estimated_bytes"], "estimated_bytes")
        for digest_key in ("publisher_sha256", "reviewed_sha256"):
            if digest_key in item and (not isinstance(item[digest_key], str) or not SHA256_RE.fullmatch(item[digest_key])):
                raise ManifestError(f"{digest_key} must be a SHA-256 hex digest")
        if "publisher_sha256" in item and "reviewed_sha256" in item and item["publisher_sha256"].lower() != item["reviewed_sha256"].lower():
            raise ManifestError("Reviewed and publisher SHA-256 digests disagree")
        if "enabled_by_default" in item and not isinstance(item["enabled_by_default"], bool): raise ManifestError("enabled_by_default must be boolean")
        parsed_dates = {}
        for date_key in ("published_at", "verified_at"):
            if date_key in item:
                try:
                    parsed_date = dt.datetime.fromisoformat(item[date_key].replace('Z', '+00:00'))
                    if parsed_date.tzinfo is None: raise ValueError('timezone required')
                except (AttributeError, ValueError) as exc:
                    raise ManifestError(f"{date_key} must be an ISO-8601 timestamp with timezone") from exc
                parsed_dates[date_key] = parsed_date
        if parsed_dates.get("published_at") and parsed_dates.get("verified_at"):
            if parsed_dates["published_at"] > parsed_dates["verified_at"]:
                raise ManifestError("published_at cannot be later than verified_at")
        sources.append(item)
    return {"schema_version": SCHEMA_VERSION, "packs": packs, "sources": sources}


def normalize(data):
    if not isinstance(data, dict): raise ManifestError("manifest must be an object")
    version = data.get("schema_version")
    if version == 1: data = migrate_v1(data)
    elif version != SCHEMA_VERSION: raise ManifestError(f"Unsupported manifest schema_version: {version!r}")
    return validate_v2(data)


def load_manifest(path):
    try:
        return normalize(json.loads(Path(path).read_text()))
    except json.JSONDecodeError as exc:
        raise ManifestError(f"Malformed manifest JSON: {exc.msg}") from exc

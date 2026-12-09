"""Read-only regional pack previews. Inputs come from the validated local catalog."""
from __future__ import annotations

import re

HEADROOM = 20 * 1024 * 1024
MAX_ARTIFACT_BYTES = 2 * 1024 * 1024 * 1024


def compatibility_reason(item):
    fmt = item.get("format", "").lower()
    profile = item.get("installer_profile")
    if fmt in ("osm.pbf", "pbf"):
        return "Raw OSM data. Conversion is required before viewing."
    if fmt in ("gpkg", "geopackage"):
        return "Only registered local GeoPackages can be installed from Your maps."
    if fmt == "pmtiles" and profile == "pmtiles-v3-region":
        if item.get("renderer_profile", "protomaps") != "protomaps":
            return "This PMTiles style is unsupported by the direct installer."
        if type(item.get("bytes")) is not int or item["bytes"] < 102:
            return "The PMTiles header size cannot be verified."
    elif fmt == "pmtiles-shortbread-zip" and profile == "pmtiles-v3-shortbread-zip":
        inner = item.get("inner_bytes")
        if (type(inner) is not int or not 1024 <= inner <= 16 * 1024 * 1024
                or item.get("renderer_profile") != "shortbread"
                or not all(item.get(key) for key in ("archive_member", "inner_sha256", "inner_md5"))):
            return "The Shortbread archive lacks a supported, bounded member."
    else:
        return "No compatible installer for this format and edition."
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", item.get("id", "")):
        return "This map identifier is unsupported."
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", item.get("edition", "")):
        return "This edition identifier is unsupported."
    if (type(item.get("bytes")) is not int or type(item.get("max_bytes")) is not int
            or not 0 < item["bytes"] <= item["max_bytes"] <= MAX_ARTIFACT_BYTES):
        return "Download size is unknown or exceeds the transfer limit."
    return None


def storage_for(item, free_bytes):
    """Upper bounds for a fresh install. Retrying may reuse an extracted import."""
    if compatibility_reason(item):
        return None
    zipped = item["format"].lower() == "pmtiles-shortbread-zip"
    installed = item["inner_bytes"] if zipped else item["bytes"]
    # Direct imports hard-link the original. ZIP extraction allocates a second
    # file. The staged managed copy is promoted by rename in both paths.
    additional = installed * (2 if zipped else 1)
    retained = item["bytes"] + additional
    return dict(installed_bytes=installed, retained_bytes=retained,
                download_required=retained + HEADROOM,
                install_required=additional + HEADROOM, free_bytes=free_bytes)


def annotate(rows, free_bytes):
    """Recommend only an affordable, approved option with full declared scope."""
    result = []
    choices = []
    for item in rows:
        reason = compatibility_reason(item)
        if not reason and not item["enabled"]:
            reason = "Unavailable for this edition. Approval is required."
        storage = storage_for(item, free_bytes)
        row = dict(item, compatibility_reason=reason, storage=storage, recommended=False)
        result.append(row)
        if (not reason and free_bytes is not None and storage["download_required"] <= free_bytes
                and item.get("coverage_match") != "overlap"):
            choices.append(row)
    if choices:
        # Never recommend a broader region ahead of a direct match. A smaller
        # retained footprint wins only among candidates with equivalent advertised detail.
        direct = [r for r in choices if r.get("coverage_match") == "direct"]
        candidates = direct or choices
        reference = candidates[0]
        equivalent = [r for r in candidates if r["coverage"] == reference["coverage"]
                      and set(r["capabilities"]) == set(reference["capabilities"])]
        if len(equivalent) == len(candidates):
            best = min(equivalent, key=lambda r: (r["storage"]["retained_bytes"], r["bytes"], r["id"]))
            best["recommended"] = True
    return result

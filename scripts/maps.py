#!/usr/bin/env python3
"""Convert reviewed OSM extracts and query local GeoPackages without a network."""
import argparse
from contextlib import closing
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REGISTRY = ROOT / "config" / "map-regions.json"
QGIS_OGR = Path("/Applications/QGIS.app/Contents/MacOS/ogr2ogr")
QGIS_GDAL_DATA = "/Applications/QGIS.app/Contents/Resources/qgis/gdal"
QGIS_PROJ_DATA = "/Applications/QGIS.app/Contents/Resources/qgis/proj"


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def registry(path):
    data = json.loads(Path(path).read_text())
    expected = {"schema_version", "attribution", "regions"}
    if not isinstance(data, dict) or data.get("schema_version") != 1 or set(data) != expected:
        raise ValueError("invalid map region registry")
    regions = {}
    required = {"id", "name", "raw_path", "derived_path", "source_url", "source_page", "license", "source_edition", "retrieved_at", "raw_sha256", "conversion_command", "converted_at", "derived_sha256"}
    for item in data["regions"]:
        if not isinstance(item, dict) or set(item) != required:
            raise ValueError("invalid map region fields")
        if not item["id"] or item["id"] in regions:
            raise ValueError("map region ids must be unique")
        regions[item["id"]] = item
    return data, regions


def resolve_path(value):
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def require_bbox(args):
    values = (args.west, args.south, args.east, args.north)
    if any(value is None for value in values):
        raise ValueError("bbox requires --west --south --east --north")
    west, south, east, north = values
    if not -180 <= west < east <= 180 or not -90 <= south < north <= 90:
        raise ValueError("bbox coordinates must be ordered longitude/latitude values in range")
    return values


def provenance(item, derived):
    display_path = derived.relative_to(ROOT) if derived.is_relative_to(ROOT) else derived
    return {
        "region": item["id"], "name": item["name"], "source_url": item["source_url"],
        "source_page": item["source_page"], "license": item["license"],
        "source_edition": item["source_edition"], "retrieved_at": item["retrieved_at"],
        "raw_sha256": item["raw_sha256"], "derived_path": str(display_path),
        "derived_sha256": item["derived_sha256"], "attribution": "OpenStreetMap contributors",
    }


def query(item, command, value, args):
    derived = resolve_path(item["derived_path"])
    if not derived.is_file():
        raise ValueError(f"local derived map is missing for {item['id']}: {derived}")
    uri = f"file:{derived.as_posix()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        if command == "name":
            if not value or not value.strip():
                raise ValueError("name query requires a non-empty search value")
            rows = connection.execute(
                "SELECT name FROM points WHERE name LIKE ? AND name IS NOT NULL LIMIT 20",
                (f"%{value.strip()}%",),
            ).fetchall()
            results = [{"name": row[0]} for row in rows]
        else:
            west, south, east, north = require_bbox(args)
            exists = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rtree_points_geom'").fetchone()
            if not exists:
                raise ValueError("derived map has no SQLite R-Tree spatial index")
            rows = connection.execute(
                "SELECT p.name, r.minx, r.miny, r.maxx, r.maxy "
                "FROM rtree_points_geom AS r JOIN points AS p ON p.fid = r.id "
                "WHERE r.maxx >= ? AND r.minx <= ? AND r.maxy >= ? AND r.miny <= ? "
                "AND p.name IS NOT NULL LIMIT 50",
                (west, east, south, north),
            ).fetchall()
            results = [{"name": row[0], "bbox": [row[1], row[2], row[3], row[4]]} for row in rows]
    print(json.dumps({"provenance": provenance(item, derived), "results": results}, indent=2))
    return 0 if results else 1


def convert(raw, output):
    if not raw.is_file() or raw.suffix != ".pbf":
        raise ValueError("convert requires an existing local .pbf input")
    if not QGIS_OGR.is_file():
        raise ValueError("QGIS GDAL is not installed at the reviewed local path")
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{output.stem}.", suffix=".part.gpkg", dir=output.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    temporary.unlink()
    environment = dict(os.environ, GDAL_DATA=QGIS_GDAL_DATA, PROJ_DATA=QGIS_PROJ_DATA)
    try:
        subprocess.run([str(QGIS_OGR), "-f", "GPKG", str(temporary), str(raw)], check=True, env=environment)
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    print(json.dumps({"converted": str(output), "sha256": sha256(output)}, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description="Offline OSM GeoPackage conversion and lookup")
    parser.add_argument("command", choices=("regions", "name", "bbox", "convert"))
    parser.add_argument("value", nargs="?")
    parser.add_argument("--region", default="us-georgia")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--west", type=float)
    parser.add_argument("--south", type=float)
    parser.add_argument("--east", type=float)
    parser.add_argument("--north", type=float)
    args = parser.parse_args()
    try:
        data, regions = registry(args.registry)
        if args.command == "regions":
            payload = {"attribution": data["attribution"], "regions": [{"id": key, "name": value["name"], "available": resolve_path(value["derived_path"]).is_file()} for key, value in regions.items()]}
            print(json.dumps(payload, indent=2))
            return 0
        if args.region not in regions:
            raise ValueError(f"unknown map region: {args.region}")
        item = regions[args.region]
        if args.command == "convert":
            return convert(args.input or resolve_path(item["raw_path"]), args.output or resolve_path(item["derived_path"]))
        return query(item, args.command, args.value, args)
    except (OSError, ValueError, json.JSONDecodeError, sqlite3.Error, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

"""Offline MAP-14 structural checks for bounded PMTiles v3 vector profiles.

Checks sample the directory and tile payloads. Rendering and full-file identity
remain separate release evidence.
"""
from __future__ import annotations

import io
import json
import math
import os
import stat
import struct
import zlib

from ..map_imports import MAX_ARCHIVE_BYTES

# Source layers used by the bundled styles in Maps.tsx and @protomaps/basemaps.
_STYLE_LAYERS = {
    "protomaps": {"earth", "landcover", "landuse", "water", "roads", "places",
                  "pois", "buildings", "boundaries"},
    "shortbread": {"land", "water_polygons", "sites", "street_polygons", "boundaries",
                   "water_lines", "streets", "buildings", "place_labels", "street_labels",
                   "street_labels_points", "pois", "water_polygons_labels"},
}
_MIB = 1024 * 1024
_SAMPLES = 33


def _section(stream, start, length, compression, limit):
    if not 0 < length <= limit:
        raise ValueError("PMTiles section exceeds the read limit")
    stream.seek(start)
    raw = stream.read(length)
    if len(raw) != length:
        raise ValueError("Truncated PMTiles section")
    if compression == 1:
        return raw
    if compression != 2:
        raise ValueError("Unsupported PMTiles compression")
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        decoded = decoder.decompress(raw, limit + 1)
    except zlib.error as exc:
        raise ValueError("Invalid gzip section") from exc
    if len(decoded) > limit or not decoder.eof or decoder.unused_data:
        raise ValueError("Truncated or oversized gzip section")
    return decoded


def _uint(buf):
    value = 0
    for shift in range(0, 64, 7):
        byte = buf.read(1)
        if not byte or (shift == 63 and byte[0] > 1):
            raise ValueError("Malformed PMTiles or MVT varint")
        value |= (byte[0] & 127) << shift
        if byte[0] < 128:
            return value
    raise ValueError("Overlong PMTiles or MVT varint")


def _directory(raw, lower, upper, leaf_length, tile_length):
    buf = io.BytesIO(raw)
    count = _uint(buf)
    if not 1 <= count <= 65536 or count * 4 > len(raw):
        raise ValueError("Invalid PMTiles directory count")
    tile_ids = []
    current = 0
    for _ in range(count):
        current += _uint(buf)
        tile_ids.append(current)
    runs = [_uint(buf) for _ in range(count)]
    lengths = [_uint(buf) for _ in range(count)]
    result = []
    end = 0
    for i, tile_id in enumerate(tile_ids):
        run, length = runs[i], lengths[i]
        next_id = tile_ids[i + 1] if i + 1 < count else upper
        encoded = _uint(buf)
        if (tile_id < lower or tile_id + max(1, run) > next_id
                or not length or (not encoded and not i)):
            raise ValueError("Invalid PMTiles directory run or tile ID")
        offset = encoded - 1 if encoded else end
        end = offset + length
        if end > (tile_length if run else leaf_length):
            raise ValueError("PMTiles directory offset outside its section")
        result.append((tile_id, next_id, run, offset, length))
    if buf.read(1):
        raise ValueError("Trailing data in PMTiles directory")
    return result


def _fields(data):
    """Read bounded protobuf fields, rejecting groups and truncated values."""
    buf = io.BytesIO(data)
    while buf.tell() < len(data):
        tag = _uint(buf)
        field, wire = tag >> 3, tag & 7
        if not field or wire not in (0, 1, 2, 5):
            raise ValueError("Invalid MVT field")
        if wire == 0:
            yield field, _uint(buf)
        else:
            size = _uint(buf) if wire == 2 else 8 if wire == 1 else 4
            if size > len(data) - buf.tell():
                raise ValueError("Truncated MVT field")
            yield field, buf.read(size)


def _has_feature(data):
    kind = geometry = None
    for field, value in _fields(data):
        if field == 3:
            kind = value
        elif field == 4:
            geometry = value
    if kind not in (1, 2, 3) or not isinstance(geometry, bytes):
        raise ValueError("Invalid MVT feature type or geometry")
    buf = io.BytesIO(geometry)
    while True:
        move = _uint(buf)
        if move & 7 != 1 or move < 9 or (kind != 1 and move != 9):
            raise ValueError("Invalid MVT MoveTo command")
        for _ in range(move >> 3):
            _uint(buf)
            _uint(buf)
        if kind != 1:
            line = _uint(buf)
            if line & 7 != 2 or line >> 3 < kind - 1:
                raise ValueError("Invalid MVT LineTo command")
            for _ in range(line >> 3):
                _uint(buf)
                _uint(buf)
            if kind == 3 and _uint(buf) != 15:
                raise ValueError("Invalid MVT polygon close command")
        if buf.tell() == len(geometry):
            return True
        if kind == 1:
            raise ValueError("Trailing MVT point geometry")


def _layers(data):
    names = set()
    for field, layer in _fields(data):
        if field != 3:
            continue
        if not isinstance(layer, bytes):
            raise ValueError("Invalid MVT layer")
        name = version = None
        populated = False
        for key, value in _fields(layer):
            if key == 1 and isinstance(value, bytes):
                name = value.decode("utf-8")
            elif key == 15:
                version = value
            elif key == 2 and isinstance(value, bytes) and not populated:
                populated = _has_feature(value)
        if not name or version not in (1, 2):
            raise ValueError("Invalid MVT layer name or version")
        if len(name) > 256 or len(names) >= 512:
            raise ValueError("MVT layer metadata exceeds limits")
        if populated:
            names.add(name)
    return names


def _inspect(stream, size, bounds, min_zoom, max_zoom, required_layers, renderer):
    header = stream.read(127)
    if len(header) != 127 or header[:8] != b"PMTiles\x03":
        raise ValueError("Truncated or unsupported PMTiles v3 header")
    root, roots, meta, metas, leaf, leaves, tiles, length, count, entries, contents = (
        struct.unpack_from("<11Q", header, 8))
    internal, codec, kind, lo, hi = header[97:102]
    if kind != 1 or internal not in (1, 2) or codec not in (1, 2):
        raise ValueError("Unsupported PMTiles vector encoding or compression")
    if not 0 <= lo <= hi <= 22 or (lo, hi) != (min_zoom, max_zoom):
        raise ValueError("PMTiles zoom mismatch")
    actual = [x / 10**7 for x in struct.unpack_from("<4i", header, 102)]
    west, south, east, north = actual
    if (not -180 <= west < east <= 180 or not -90 <= south < north <= 90
            or not isinstance(bounds, (list, tuple)) or len(bounds) != 4
            or any(type(b) not in (int, float) or not math.isclose(a, b, abs_tol=1e-7, rel_tol=0)
                   for a, b in zip(actual, bounds))):
        raise ValueError("PMTiles coverage bounds mismatch")
    if (not roots or not metas or not length or not 127 <= root < root + roots <= 16384
            or not 0 < contents <= entries <= count <= (4**(hi+1)-4**lo)//3):
        raise ValueError("Invalid PMTiles root directory or header counts")
    end = 127
    for offset, n in sorted(((root, roots), (meta, metas), (leaf, leaves), (tiles, length))):
        if n:
            if offset < end or offset + n > size:
                raise ValueError("Overlapping or truncated PMTiles sections")
            end = offset + n
    try:
        metadata = json.loads(_section(stream, meta, metas, internal, _MIB))
    except (json.JSONDecodeError, UnicodeError, RecursionError) as exc:
        raise ValueError("Invalid PMTiles metadata") from exc
    vectors = metadata.get("vector_layers") if isinstance(metadata, dict) else None
    if (not isinstance(vectors, list) or not 1 <= len(vectors) <= 512
            or any(not isinstance(v, dict) or not isinstance(v.get("id"), str)
                   or not 1 <= len(v["id"]) <= 256 for v in vectors)):
        raise ValueError("Missing or invalid PMTiles vector layer metadata")
    declared = {v["id"] for v in vectors}
    if not isinstance(required_layers, (list, tuple, set, frozenset)) or not required_layers or not all(
            isinstance(layer, str) for layer in required_layers):
        raise ValueError("Expected nonempty required layers")
    required = set(required_layers)
    if missing := required - declared:
        raise ValueError("Missing required metadata layers: " + ", ".join(sorted(missing)))
    if not isinstance(renderer, str) or not required <= _STYLE_LAYERS.get(renderer, set()):
        raise ValueError("Incompatible renderer style for required layers")
    directory = _directory(_section(stream, root, roots, internal, _MIB),
                           (4**lo-1)//3, (4**(hi+1)-1)//3, leaves, length)
    if all(entry[2] for entry in directory):
        if len(directory) != entries or sum(entry[2] for entry in directory) != count:
            raise ValueError("PMTiles directory counts disagree with header")
    sampled, observed = [], set()
    # Deterministic quantiles include both endpoints, even for large leaf trees.
    for i in range(_SAMPLES):
        start, stop, run, offset, n = directory[round(i*(len(directory)-1)/(_SAMPLES-1))]
        if not run:
            children = _directory(_section(stream, leaf + offset, n, internal, _MIB),
                                  start, stop, 0, length)
            start, _, _, offset, n = children[round(i*(len(children)-1)/(_SAMPLES-1))]
        if start not in sampled:
            observed.update(_layers(_section(stream, tiles + offset, n, codec, 4*_MIB)))
            sampled.append(start)
    if missing := required - observed:
        raise ValueError("Missing populated layers in sampled MVT tiles: " + ", ".join(sorted(missing)))
    return dict(bounds=actual, min_zoom=lo, max_zoom=hi, renderer=renderer, tile_count=count,
                metadata_layers=sorted(declared), sampled_layers=sorted(observed),
                sampled_tile_ids=sampled)


def inspect_pmtiles(path, *, bounds, min_zoom, max_zoom, required_layers, renderer):
    """Inspect a local archive without following an endpoint symlink or opening a FIFO."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 127 <= before.st_size <= MAX_ARCHIVE_BYTES:
                raise ValueError("Invalid PMTiles archive size or file type")
            result = _inspect(stream, before.st_size, bounds, min_zoom, max_zoom, required_layers, renderer)
            after = os.fstat(fd)
            if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                    after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise ValueError("PMTiles archive changed during inspection")
            return result
    except OSError as exc:
        raise ValueError("Unable to read local PMTiles archive") from exc

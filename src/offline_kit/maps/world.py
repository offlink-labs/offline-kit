"""Bounded PMTiles v3 cutouts from a single HTTPS Protomaps planet edition."""
import bisect
import datetime as dt
import gzip
import hashlib
import io
import json
import math
import re
import struct
import time
from urllib.error import HTTPError
from urllib.request import Request

from ..download_transport import open_https
from .tile_checks import _directory, _section, _layers

MIB = 1024 * 1024
MAX_BYTES = 256 * MIB
MAX_TILES = 2048
MAX_RANGES = 384
LIMIT = 85.0511287
CREDIT = '© OpenStreetMap contributors · Protomaps · Natural Earth'


def tile_id(z, x, y):
    """PMTiles orders each zoom level along a Hilbert curve."""
    result = (4**z - 1) // 3
    step = (1 << z) // 2
    while step:
        a, b = int(bool(x & step)), int(bool(y & step))
        result += step * step * ((3 * a) ^ b)
        if not b:
            if a:
                x, y = step - 1 - x, step - 1 - y
            x, y = y, x
        step //= 2
    return result


def selection(bounds, zoom):
    if (type(zoom) is not int or zoom not in (10, 13, 15) or
            not isinstance(bounds, list) or len(bounds) != 4 or
            any(type(v) not in (int, float) or not -180 <= v <= 180 for v in bounds)):
        raise ValueError('Choose a valid rectangle and detail level.')
    w, s, e, n = [round(v, 7) for v in bounds]
    if not (-180 <= w < e <= 180 and -LIMIT <= s < n <= LIMIT):
        raise ValueError('Use west, south, east, north within ±85.0511287°. Split date-line areas into two maps.')
    ids = []
    for z in range(zoom + 1):
        side = 1 << z
        def row(lat):
            return (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) * side / 2
        left, right = int((w + 180) * side / 360), math.ceil((e + 180) * side / 360)
        top, bottom = int(row(n)), math.ceil(row(s))
        if (right-left)*(bottom-top) + len(ids) > MAX_TILES:
            raise ValueError('Area too large. Zoom in, lower the detail or save separate areas.')
        ids.extend(tile_id(z, x, y) for x in range(left, right) for y in range(top, bottom))
    return [w, s, e, n], sorted(ids)


class Planet:
    def __init__(self, day):
        self.day = day
        self.url = 'https://build.protomaps.com/' + day.strftime('%Y%m%d') + '.pmtiles'
        self.etag = None
        self.total = None
        self.header = self.read(0, 127)

    def read(self, offset, size):
        if not 0 < size <= 8*MIB or offset < 0 or (self.total and offset + size > self.total):
            raise ValueError('Unsafe map byte range.')
        last = offset + size - 1
        headers = {'Range': f'bytes={offset}-{last}', 'Accept-Encoding': 'identity',
                   'User-Agent': 'OfflineKit-CustomMaps/1.0 (+https://offlinekit.org/topics/maps/)'}
        if self.etag:
            headers['If-Match'] = self.etag
        with open_https(Request(self.url, headers=headers), timeout=25) as response:
            tag = response.headers.get('ETag', '')
            match = re.fullmatch(f'bytes {offset}-{last}/([0-9]{{1,15}})', response.headers.get('Content-Range', ''))
            if (response.status != 206 or response.url != self.url or not match or
                    not re.fullmatch(r'"[A-Za-z0-9._-]{1,128}"', tag) or
                    int(match[1]) <= last or (self.etag and (self.etag, self.total) != (tag, int(match[1])))):
                raise ValueError('The provider edition or requested range changed. Check size again.')
            self.etag, self.total = tag, int(match[1])
            data = response.read(size + 1)
            if len(data) != size:
                raise ValueError('Incomplete map response.')
            return data

    def section(self, offset, size):
        if size > MIB:
            raise ValueError('Map index is too large.')
        raw = self.read(offset, size)
        return _section(io.BytesIO(raw), 0, size, 2, MIB)


def recent():
    today = dt.datetime.now(dt.timezone.utc).date()
    for age in range(5):
        try:
            return Planet(today - dt.timedelta(days=age))
        except HTTPError as error:
            if error.code != 404:
                raise
    raise ValueError('No recent Protomaps build available. Try again later.')


def varint(value):
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    out.append(value)
    return out


def make_index(rows):
    previous = 0
    ids = bytearray()
    for key, _, _ in rows:
        ids.extend(varint(key - previous))
        previous = key
    data = varint(len(rows)) + ids + bytes([1])*len(rows)
    for _, _, length in rows:
        data.extend(varint(length))
    for _, offset, _ in rows:
        data.extend(varint(offset + 1))
    return gzip.compress(bytes(data), mtime=0)


def plan(bounds, zoom, provider=recent):
    bounds, ids = selection(bounds, zoom)
    src = provider()
    h = src.header
    if h[:8] != b'PMTiles\x03' or h[97:102] != bytes([2, 2, 1, 0, 15]):
        raise ValueError('Unsupported Protomaps edition.')
    root, roots, meta, metas, leaf, leaves, tiles, length = struct.unpack_from('<8Q', h, 8)
    if any(off < 127 or off + size > src.total for off, size in
           [(root, roots), (meta, metas), (leaf, leaves), (tiles, length)]):
        raise ValueError('Invalid planet sections.')
    metadata = json.loads(src.section(meta, metas))
    if not {'roads', 'water', 'places'} <= {v['id'] for v in metadata['vector_layers']}:
        raise ValueError('Incompatible Protomaps style.')
    metadata = gzip.compress(json.dumps({'vector_layers': metadata['vector_layers'],
                                        'attribution': CREDIT}).encode(), mtime=0)
    entries = _directory(src.section(root, roots), 0, (4**16-1)//3, leaves, length)
    found = {}
    started = time.monotonic()
    indexes = 0
    def collect(entries):
        nonlocal indexes
        for first, stop, run, offset, size in entries:
            start = bisect.bisect_left(ids, first)
            end = bisect.bisect_left(ids, first + run if run else stop)
            if start == end:
                continue
            if run:
                for key in ids[start:end]:
                    found[key] = (tiles + offset, size)
            else:
                indexes += 1
                if indexes > 64 or time.monotonic() - started > 90:
                    raise ValueError('Too many index requests. Select a smaller area.')
                collect(_directory(src.section(leaf + offset, size), first, stop, 0, length))
    collect(entries)
    if len(found) != len(ids):
        raise ValueError('Incomplete tile coverage. Choose another area.')
    ranges, offsets, payload = [], {}, 0
    for offset, size in sorted(set(found.values())):
        if size > 4*MIB:
            raise ValueError('Oversized vector tile.')
        if ranges and offset == sum(ranges[-1]) and ranges[-1][1] + size <= 8*MIB:
            ranges[-1][1] += size
        else:
            ranges.append([offset, size])
        offsets[offset, size] = payload
        payload += size
    if len(ranges) > MAX_RANGES or payload > MAX_BYTES:
        raise ValueError('Download too large. Choose a smaller area or lower detail.')
    index = make_index([(key, offsets[found[key]], found[key][1]) for key in ids])
    if len(index) > 16384-127:
        raise ValueError('Index too large. Select a smaller area.')
    header = bytearray(h)
    start = 127 + len(index) + len(metadata)
    struct.pack_into('<11Q', header, 8, 127, len(index), 127+len(index), len(metadata),
                     start, 0, start, payload, len(ids), len(ids), len(offsets))
    header[96], header[101] = 0, zoom
    w, s, e, n = bounds
    struct.pack_into('<4iB2i', header, 102, *[round(v*1e7) for v in bounds],
                     min(zoom, 10), round((w+e)*5e6), round((s+n)*5e6))
    return dict(src=src, ranges=ranges, prefix=bytes(header)+index+metadata, bounds=bounds,
                zoom=zoom, size=start+payload, count=len(ids), transfer=payload)


def extract(item, stream, cancelled, progress):
    digest = hashlib.sha256()
    stream.write(item['prefix'])
    digest.update(item['prefix'])
    done = 0
    for offset, size in item['ranges']:
        if cancelled():
            raise ValueError('Download cancelled.')
        data = item['src'].read(offset, size)
        stream.write(data)
        digest.update(data)
        done += size
        progress(done)
    if stream.tell() != item['size']:
        raise ValueError('Incorrect archive length.')
    stream.flush()
    h = item['prefix']
    _, roots, _, _, _, _, start, length = struct.unpack_from('<8Q', h, 8)
    rows = _directory(_section(stream, 127, roots, 2, MIB), 0,
                      (4**(item['zoom']+1)-1)//3, 0, length)
    for i in range(min(33, len(rows))):
        _, _, _, offset, size = rows[round(i*(len(rows)-1)/min(32, len(rows)-1))]
        _layers(_section(stream, start+offset, size, 2, 4*MIB))
    return digest.hexdigest()

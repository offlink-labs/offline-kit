"""Read bounded PalmDB/MOBI metadata and optional raster cover bytes."""

from html import unescape


def mobi_metadata(source, *, cover=False):
    def uint(data, offset, size=4):
        return int.from_bytes(data[offset:offset + size], 'big')

    length = source.seek(0, 2)
    source.seek(0)
    header = source.read(78)
    if len(header) != 78 or header[60:68] != b'BOOKMOBI':
        raise ValueError('Unsupported MOBI container')
    count = uint(header, 76, 2)
    directory_end = 78 + 8 * count

    def record(index, limit):
        if not 0 <= index < count or directory_end > length:
            raise ValueError('Invalid MOBI record index')
        source.seek(78 + 8 * index)
        offsets = source.read(16 if index + 1 < count else 8)
        start = uint(offsets, 0)
        end = uint(offsets, 8) if index + 1 < count else length
        if not directory_end <= start < end <= length or end - start > limit:
            raise ValueError('Invalid MOBI record size')
        source.seek(start)
        return source.read(end - start)

    metadata = record(0, 512_000)
    if len(metadata) < 132 or metadata[16:20] != b'MOBI' or uint(metadata, 12, 2):
        raise ValueError('Unsupported MOBI metadata')
    encoding = 'cp1252' if uint(metadata, 28) == 1252 else 'utf-8'

    def label(data):
        return unescape(data.decode(encoding, errors='replace')).strip('\x00 \t\r\n')[:512]

    start, size = uint(metadata, 84), uint(metadata, 88)
    title = label(metadata[start:start + min(size, 4096)])
    authors, images = [], {}
    offset = 16 + uint(metadata, 20)
    if uint(metadata, 128) & 64 and metadata[offset:offset + 4] == b'EXTH':
        end = offset + uint(metadata, offset + 4)
        entries = uint(metadata, offset + 8)
        offset += 12
        if end > len(metadata) or entries > 1024:
            raise ValueError('MOBI metadata exceeds its budget')
        for _ in range(entries):
            kind, size = uint(metadata, offset), uint(metadata, offset + 4)
            if size < 8 or offset + size > end:
                raise ValueError('Invalid MOBI metadata entry')
            value = metadata[offset + 8:offset + size]
            if kind == 100 and len(authors) < 64:
                author = label(value[:4096])
                if author:
                    authors.append(author)
            if kind == 503:
                title = label(value[:4096]) or title
            if kind in {201, 202} and len(value) == 4 and uint(value, 0) < 0xffffffff:
                images[kind] = uint(value, 0)
            offset += size
    image_offset = images.get(201, images.get(202))
    image = record(uint(metadata, 108) + image_offset, 1024 * 1024) if cover and image_offset is not None else None
    return title, authors, image

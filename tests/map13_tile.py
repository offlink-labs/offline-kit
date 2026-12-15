"""Tiny offline PMTiles v3 archive with one synthetic MVT earth polygon."""
import struct


def archive():
    # MVT polygon at extent 4096: MoveTo, LineTo three corners, ClosePath.
    geometry = bytes.fromhex('09 00 00 1a 8040 00 00 8040 ff3f 00 0f')
    feature = bytes([24, 3, 34, len(geometry)]) + geometry
    layer = b'\x78\x02\x0a\x05earth' + bytes([18, len(feature)]) + feature
    tile = bytes([26, len(layer)]) + layer
    directory = bytes([1, 0, 1, len(tile), 1])
    metadata = b'{"vector_layers":[{"id":"earth","fields":{}}]}'
    start = 127 + len(directory)
    header = bytearray(b'PMTiles\x03' + bytes(119))
    struct.pack_into('<11Q', header, 8, 127, len(directory), start, len(metadata),
                     start+len(metadata), 0, start+len(metadata), len(tile), 1, 1, 1)
    header[96:102] = bytes([1, 1, 1, 1, 0, 0])
    struct.pack_into('<4i', header, 102, -1800000000, -850000000, 1800000000, 850000000)
    return bytes(header) + directory + metadata + tile

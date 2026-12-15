"""Offline per-edition archive checks using tiny local vector archives."""
import gzip
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"src"))
from map13_tile import archive
from offline_kit.maps.tile_checks import inspect_pmtiles


def compressed_archive(*, metadata=None, layer=b"earth"):
    """Use one gzip leaf and one gzip tile instead of a direct root run."""
    source = archive()
    start = struct.unpack_from("<Q", source, 56)[0]
    tile = gzip.compress(source[start:].replace(b"earth", layer))
    child = gzip.compress(bytes([1, 0, 1, len(tile), 1]))
    root = gzip.compress(bytes([1, 0, 0, len(child), 1]))
    if metadata is None:
        metadata = json.dumps({"vector_layers": [{"id": layer.decode()}]}).encode()
    data = gzip.compress(metadata)
    hdr = bytearray(source[:127])
    meta = 127 + len(root)
    leaves = meta + len(data)
    struct.pack_into("<8Q", hdr, 8, 127, len(root), meta, len(data), leaves, len(child),
                     leaves + len(child), len(tile))
    hdr[97:99] = b"\x02\x02"
    return bytes(hdr) + root + data + child + tile


class TileEvidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name)/"region.pmtiles"

    def check_tile(self, payload, **changes):
        self.file.write_bytes(payload)
        options = dict(bounds=[-180, -85, 180, 85], min_zoom=0, max_zoom=0,
                       renderer="protomaps", required_layers=["earth"])
        return inspect_pmtiles(self.file, **{**options, **changes})

    def test_direct_and_gzip_leaf_are_equivalent(self):
        report = self.check_tile(archive())
        self.assertEqual(report["sampled_tile_ids"], [0])
        self.assertEqual(report["sampled_layers"], ["earth"])
        self.assertEqual(self.check_tile(compressed_archive()), report)
        self.assertEqual(json.loads(json.dumps(report)), report)
        shortbread = self.check_tile(compressed_archive(layer=b"sites"),
                                     renderer="shortbread", required_layers=["sites"])
        self.assertEqual(shortbread["sampled_layers"], ["sites"])

    def test_header_and_directory(self):
        for pos, value, reason in [(7, 2, "header"), (99, 2, "encoding"), (98, 4, "compression"),
                                   (8, 128, "overlapping|Overlapping"), (127, 0, "directory count"),
                                   (128, 1, "tile ID"), (130, 126, "outside"),
                                   (131, 0, "directory run")]:
            with self.subTest(pos=pos):
                data = bytearray(archive())
                data[pos] = value
                with self.assertRaisesRegex(ValueError, reason):
                    self.check_tile(data)
        with self.assertRaisesRegex(ValueError, "truncated"):
            self.check_tile(archive()[:-1])

    def test_coverage_zoom_and_style(self):
        for kwargs, reason in [({"bounds": [0, 0, 1, 1]}, "coverage"),
                               ({"max_zoom": 2}, "zoom"),
                               ({"renderer": "shortbread"}, "style"),
                               ({"required_layers": ["roads"]}, "metadata layers")]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                self.check_tile(archive(), **kwargs)

    def test_declared_metadata_cannot_replace_a_renderable_feature(self):
        data = bytearray(archive())
        i = data.rindex(b"earth")
        data[i:i+5] = b"water"
        with self.assertRaisesRegex(ValueError, "sampled MVT"):
            self.check_tile(data)
        with self.assertRaisesRegex(ValueError, "polygon close"):
            self.check_tile(archive()[:-1] + b"\x00")

    def test_bounded_metadata_and_symlinks(self):
        with self.assertRaisesRegex(ValueError, "oversized gzip"):
            self.check_tile(compressed_archive(metadata=b"x" * (1024*1024+1)))
        with self.assertRaisesRegex(ValueError, "metadata"):
            self.check_tile(compressed_archive(metadata=b"[]"))
        link = self.file.with_name("linked")
        link.symlink_to(self.file)
        with self.assertRaisesRegex(ValueError, "Unable to read"):
            inspect_pmtiles(link, bounds=[-180,-85,180,85], min_zoom=0, max_zoom=0,
                            required_layers=["earth"], renderer="protomaps")

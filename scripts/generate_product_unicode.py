#!/usr/bin/env python3
"""Reproduce the frozen data using a local Python with UCD 13.0.0 only."""
import json
from pathlib import Path
import unicodedata

if unicodedata.unidata_version != '13.0.0':
    raise SystemExit('Requires a local CPython Unicode 13.0.0 database; never download or upgrade automatically')
ranges, folding, start = [], {}, None
for point in range(0x110000):
    char = chr(point)
    assigned = unicodedata.category(char) not in ('Cn', 'Cs')
    if assigned and start is None:
        start = point
    if not assigned and start is not None:
        ranges.append([start, point - 1]); start = None
    if assigned and char.casefold() != char:
        folding[str(point)] = char.casefold()
if start is not None:
    ranges.append([start, 0x10ffff])
path = Path(__file__).resolve().parents[1] / 'schemas/product/unicode-13.json'
path.write_text(json.dumps({'unicode_version': '13.0.0', 'assigned_ranges': ranges, 'casefold': folding},
                           ensure_ascii=True, separators=(',', ':')) + '\n')

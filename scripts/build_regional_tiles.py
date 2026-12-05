#!/usr/bin/env python3
"""Build one configured metro cache, retaining the Atlanta CLI for compatibility."""
import argparse
import json
from pathlib import Path
from build_atlanta_tiles import build
from offline_kit.atlanta_tiles import PROFILES

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('region', choices=PROFILES)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    regions = json.loads((root/'config/map-regions.json').read_text())['regions']
    region = next(r for r in regions if r['id'] == args.region)
    output, coverage = PROFILES[args.region]
    build(root/region['derived_path'], root/output, coverage)

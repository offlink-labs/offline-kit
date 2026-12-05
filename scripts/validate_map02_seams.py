#!/usr/bin/env python3
"""Check captured maps for the known #cccccc background regression (requires Pillow).

This narrow pixel check does not validate labels, geometry, or all tile joins.
"""
import argparse
import json
from pathlib import Path
from PIL import Image


def sample(path):
    with Image.open(path) as image:
        rgb = image.convert('RGB')
        count = rgb.getcolors(rgb.width * rgb.height) or []
        gray = sum(n for n, color in count if color == (204, 204, 204))
        fraction = gray / (rgb.width * rgb.height)
    return {'file': path.name, 'gray_fraction': fraction, 'passed': fraction < 0.01}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--fixed', action='store_true', help='Also require the 81 fixed edge/corner/island captures')
    parser.add_argument('--known-bad', type=Path, required=True)
    args = parser.parse_args()
    paths = sorted(p for p in args.directory.glob('*-area-candidate-*.png') if '-fixed-' not in p.name)
    baseline = sample(args.known_bad)
    results = [sample(path) for path in paths]
    expected = {f'{region}-area-candidate-{view}.png'
                for region in ('atlanta', 'valencia', 'portugal')
                for view in ('west', 'east', 'north', 'south', 'zoom-out')}
    if args.fixed:
        fixed = {f'{region}-area-candidate-fixed-{view}-z{zoom}.png'
                 for region in ('atlanta', 'valencia', 'portugal')
                 for view in (['west','east','north','south','nw','ne','sw','se'] +
                              (['lisbon','azores','madeira'] if region == 'portugal' else []))
                 for zoom in (5,8,11 if region == 'portugal' else 12)}
        expected |= fixed
        paths += sorted(args.directory.glob('*-fixed-*.png'))
        results = [sample(path) for path in paths]
    complete = {p.name for p in paths} == expected
    passed = complete and not baseline['passed'] and all(x['passed'] for x in results)
    print(json.dumps({'scope': 'Known gray-background regression only',
                      'max_gray_fraction': 0.01, 'known_bad': baseline,
                      'expected_views': len(expected), 'complete_view_matrix': complete,
                      'results': results, 'passed': passed}, indent=2))
    raise SystemExit(0 if passed else 1)

"""Turn local provider index snapshots into a pending review queue on stdout."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.map_source_catalog import MAX_RECORDS, MAX_CATALOG_BYTES, _https, _identifier


def discover(paths):
    """Read normalized indexes or Geofabrik-style GeoJSON. Never fetch URLs."""
    pending = {}
    count = 0
    for path in paths:
        with path.open('rb') as stream:
            raw = stream.read(MAX_CATALOG_BYTES + 1)
        if len(raw) > MAX_CATALOG_BYTES:
            raise ValueError('index exceeds snapshot limit')
        index = json.loads(raw)
        geo = index.get('type') == 'FeatureCollection'
        provider = 'geofabrik' if geo else index['provider_id']
        _identifier(provider, 'provider')
        rows = index['features'] if geo else index['entries']
        for row in rows:
            count += 1
            if count > MAX_RECORDS:
                raise ValueError('too many index records')
            item = row['properties'] if geo else row
            if geo and not item.get('urls', {}).get('pbf'):
                continue
            url = item['urls']['pbf'] if geo else item['source_url']
            _https(url, 'candidate')
            key = (provider, item['id'], item.get('edition') or 'unknown')
            name = item['name']
            fmt = 'osm.pbf' if geo else item['format']
            if not all(isinstance(v, str) and 0 < len(v) <= 256 for v in (*key, name, fmt)):
                raise ValueError('invalid candidate metadata')
            candidate = dict(provider_id=provider, external_id=key[1], edition=key[2],
                             name=name, source_url=url, format=fmt, status='pending',
                             enabled=False, requires_conversion=fmt == 'osm.pbf')
            if pending.setdefault(key, candidate) != candidate:
                raise ValueError('conflicting provider edition')
    return {'pending': [pending[key] for key in sorted(pending)]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('indexes', type=Path, nargs='+')
    try:
        print(json.dumps(discover(parser.parse_args().indexes), indent=2))
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        parser.error(str(exc))

#!/usr/bin/env python3
"""Compile browser adapters and compare shared fixtures to Python, offline."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]
from offline_kit.product.contracts import ContractError, parse, validate
from offline_kit.product.domain import adapt_job, metadata_search, normalize, readiness
from offline_kit.product.bridge import export_catalog, IDENTITY_PATH
from scripts.storage import WorkspaceGuard


def evaluate(item):
    try:
        action = item['action']
        if action == 'validate':
            validate(item['name'], item['value'])
            return {'valid': True}
        if action == 'search':
            return metadata_search(item['catalogs'], item['request'], item.get('capabilities'))
        if action == 'readiness':
            return readiness(item['value'])
        if action == 'job':
            return adapt_job(item['value'])
        if action == 'normalize':
            return normalize(item['value'])
        if action == 'parse':
            return parse(item['value'])
        raise ValueError('Unknown action')
    except ContractError as exc:
        return {'error': exc.code}


def vectors():
    cases = json.loads((ROOT / 'tests/fixtures/product/cases.json').read_text())
    catalogs = [json.loads((ROOT / f'docs/product/fixtures/{name}/catalog.json').read_text()) for name in ('alpha', 'beta')]
    for q in json.loads((ROOT / 'docs/product/fixtures/metadata-cases.json').read_text())['cases']:
        cases.append({'id': 'query-' + q['id'], 'input': {'action': 'search', 'catalogs': catalogs,
                      'request': {'contract_version': 1, 'query': q['query'], 'filters': {'library_ids': q['library_ids']}}},
                      'expected_refs': q['expected_refs']})
    return cases


def bridge_vectors():
    """Feed real bridge output and a successful continuation to both consumers."""
    with tempfile.TemporaryDirectory(prefix='offline-kit-bridge-') as temporary:
        root = Path(temporary)
        (root / 'knowledge').mkdir(); (root / 'index').mkdir()
        paths = []
        for source in sorted((ROOT / 'docs/product/fixtures/alpha').glob('*.txt')):
            (root / 'knowledge' / source.name).write_bytes(source.read_bytes())
            paths.append('knowledge/' + source.name)
        with closing(sqlite3.connect(root / 'index/catalog.sqlite')) as con:
            con.execute('CREATE TABLE files(path TEXT,name TEXT,content_id TEXT)')
            con.executemany('INSERT INTO files VALUES (?,?,?)', [(p, Path(p).stem, 'path:' + p) for p in paths])
            con.commit()
        catalog = export_catalog(root, 'knowledge', paths, write_identities=True,
                                 guard=WorkspaceGuard(root, require_mount=False))['catalog']
        identity = json.loads((root / IDENTITY_PATH).read_text())
    request = {'contract_version': 1, 'query': '', 'limit': 1}
    first = metadata_search([catalog], request)
    assert first['next_offset'] == 1
    return [
        {'id': 'bridge-catalog', 'input': {'action': 'validate', 'name': 'catalog', 'value': catalog}, 'expected': {'valid': True}},
        {'id': 'bridge-identity', 'input': {'action': 'validate', 'name': 'identity', 'value': identity}, 'expected': {'valid': True}},
        {'id': 'bridge-page-one', 'input': {'action': 'search', 'catalogs': [catalog], 'request': request}},
        {'id': 'bridge-page-two', 'input': {'action': 'search', 'catalogs': [catalog],
         'request': dict(request, snapshot=first['snapshot'], offset=first['next_offset'])}},
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--node', default='node')
    parser.add_argument('--tsc', type=Path, default=ROOT / 'frontend/node_modules/typescript/bin/tsc')
    args = parser.parse_args()
    subprocess.run([sys.executable, str(ROOT / 'scripts/generate_product_contracts.py'), '--check'], check=True)
    cases = vectors() + bridge_vectors()
    python = [evaluate(c['input']) for c in cases]
    for case, actual in zip(cases, python):
        if 'expected' in case and actual != case['expected']:
            raise AssertionError((case['id'], actual, case['expected']))
        if 'expected_refs' in case:
            assert [[r['library_id'], r['item_id']] for r in actual['refs']] == case['expected_refs'], case['id']
    with tempfile.TemporaryDirectory(prefix='offline-kit-contracts-') as temporary:
        out = Path(temporary)
        (out / 'package.json').write_text('{"type":"module"}')
        subprocess.run([args.node, str(args.tsc), '--target', 'ES2022', '--module', 'ES2022',
                        '--moduleResolution', 'bundler', '--strict', '--skipLibCheck', '--outDir', str(out),
                        str(ROOT / 'packages/contracts/src/contracts.ts')], check=True)
        result = subprocess.run([args.node, str(ROOT / 'packages/contracts/tests/runner.mjs'), str(out / 'contracts.js')],
                                input=json.dumps([c['input'] for c in cases]), text=True, capture_output=True, check=True)
        browser = json.loads(result.stdout)
        assert len(browser) == len(python)
        for case, left, right in zip(cases, python, browser):
            assert left == right, (case['id'], left, right)
    print(f'PASS: {len(cases)} shared Python/TypeScript conformance vectors; golden results and snapshot tokens agree')


if __name__ == '__main__':
    main()

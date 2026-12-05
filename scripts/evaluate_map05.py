"""Read-only MAP-05 candidate accuracy and warm-query evaluator."""
import argparse
import json
from pathlib import Path
import resource
import subprocess
import os
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi.testclient import TestClient
from offline_kit.web import create_app


def evaluate(root, fixture):
    cases = json.loads(fixture.read_text())
    if len(cases['global']) < 20 or len(cases['regional']) < 20:
        raise ValueError('Expected at least 20 global and 20 regional cases')
    client = TestClient(create_app(root), base_url='http://127.0.0.1')
    checks = []
    targets = [('/api/maps/search', item) for item in cases['global']]
    targets += [('/api/maps/search/regions/pt-lisbon-addresses', item) for item in cases['regional']]
    try:
        indexes = client.get('/api/maps/search/regions').json()['indexes']
        active = next(index for index in indexes if index['region'] == 'pt-lisbon-addresses')
        active = {key: active[key] for key in ('region', 'edition', 'sha256', 'bytes', 'state', 'recovery')}
        edition_ok = (active['state'] == 'verified' and active['recovery'] is None and
                      ('edition' not in cases or (active['edition'] == cases['edition'] and
                                                  active['sha256'] == cases['sha256'])))
        for path, item in targets:
            response = client.get(path, params={'q': item['q']})
            body = response.json()
            rows = body.get('results', [])
            actual = [row['id'] for row in rows]
            expected = item['ids']
            passed = response.status_code == 200 and (set(expected) <= set(actual) if expected else not actual)
            passed = passed and len(actual) <= 10
            if path != '/api/maps/search':
                passed = passed and body.get('edition') == active['edition']
            if 'kind' in item:
                passed = passed and any(row['id'] in expected and row['kind'] == item['kind'] for row in rows)
            first_ids = item.get('first_ids')
            if first_ids is not None:
                passed = passed and bool(actual) and actual[0] in first_ids
            first_detail = {}
            if 'first_result' in item:
                first_detail = {key: rows[0].get(key) if rows else None for key in item['first_result']}
                passed = passed and first_detail == item['first_result']
            passed = passed and len(actual) == len(set(actual))
            checks.append({'scope': 'global' if path == '/api/maps/search' else 'regional',
                           'query': item['q'], 'passed': passed, 'status': response.status_code,
                           'expected_ids': expected, 'actual_ids': actual,
                           **({'first_result': first_detail} if first_detail else {}),
                           **({'expected_first_ids': first_ids} if first_ids is not None else {})})
    finally:
        client.close()
    return {'fixture_status': cases['status'], 'root': str(root),
            'active_regional': active, 'passed': edition_ok and all(x['passed'] for x in checks), 'passed_cases': sum(x['passed'] for x in checks),
            'total_cases': len(checks), 'checks': checks,
            'scope_measurements': {scope: json.loads(subprocess.check_output(
                [sys.executable, __file__, '--root', str(root), '--fixture', str(fixture),
                 '--measure-scope', scope], text=True)) for scope in ('global', 'regional')},
            'network_isolation_verified': False,
            'limitations': ['Candidate cases need independent review.',
                            'TestClient bypasses browser network tracing and app startup.',
                            'Process maximum RSS is not search-only peak memory.']}


def measure_scope(root, cases, scope):
    endpoint = '/api/maps/search' if scope == 'global' else '/api/maps/search/regions/pt-lisbon-addresses'
    with TestClient(create_app(root), base_url='http://127.0.0.1') as client:
        client.get('/api/maps/search', params={'q': ''})  # initialize the ASGI transport before the baseline
        baseline = int(subprocess.check_output(['ps', '-o', 'rss=', '-p', str(os.getpid())])) * 1024
        unit = 1 if sys.platform == 'darwin' else 1024
        prior_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * unit
        timings = []
        for i in range(len(cases) + 30):
            start = time.perf_counter()
            response = client.get(endpoint, params={'q': cases[i % len(cases)]['q']})
            response.raise_for_status()
            if i >= len(cases):
                timings.append((time.perf_counter() - start) * 1000)
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * unit
    return {'warm_requests': len(timings), 'warm_p95_ms': sorted(timings)[28],
            'warm_ms': timings, 'baseline_rss_bytes': baseline, 'prior_peak_bytes': prior_peak,
            'peak_rss_bytes': peak, 'peak_growth_upper_bound_bytes': max(0, peak-baseline)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--fixture', type=Path,
                        default=Path(__file__).resolve().parents[1] / 'docs/evidence/maps/map05/accuracy-v4.json')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--measure-scope', choices=('global', 'regional'), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.measure_scope:
        cases = json.loads(args.fixture.read_text())[args.measure_scope]
        print(json.dumps(measure_scope(args.root, cases, args.measure_scope)))
        sys.exit(0)
    report = evaluate(args.root, args.fixture)
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.write_text(rendered)
    print(json.dumps({key: report[key] for key in ('passed', 'passed_cases', 'total_cases')},
                     ensure_ascii=False))
    sys.exit(0 if report['passed'] else 1)

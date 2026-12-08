#!/usr/bin/env python3
"""Replay saved evidence through extractive assembly without any model calls.

This isolates assembly from retrieval/selection variability. Automatic fact
checks are diagnostic; independent precision and qualification review is required.
"""
import argparse
import hashlib
import json
from pathlib import Path
from evaluate_library_qa import load_sources
from score_library_qa import score_answer, score_selection
from offline_kit.answer_requirements import assemble as excerpts
from offline_kit.grounded_synthesis import assemble as grounded


def replay(case, row, sources):
    records = row['response'].get('requirement_records', [])
    results = {}
    for name, assemble in (('excerpts', excerpts), ('grounded_spans', grounded)):
        response = dict(row['response'])
        if records:
            text, outcome, unresolved = assemble(records)
            response.update(answer=text, outcome=outcome, unresolved_parts=unresolved)
        results[name] = {
            'response': response,
            'automatic_answer': score_answer(case, response, row['http_status']),
            'characters': len(response.get('answer', '')),
        }
    result = {'id': row['id'], 'repeat': row['repeat'], 'retrieval': row['retrieval'],
            'selection': score_selection(case, records, sources) if case['requirements'] else None,
            'assemblies': results}
    if row.get('oracle'):
        gold = row['oracle']
        gold_row = {'id': row['id'], 'repeat': row['repeat'], 'retrieval': None,
                    'http_status': 200, 'response': {'requirement_records': gold['records']}}
        gold_result = replay(case, gold_row, sources)
        result['gold_assemblies'] = gold_result['assemblies']
        result['gold_selection'] = gold_result['selection']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Preserve existing evidence')
    fixture = json.loads(args.fixture.read_text())
    sources = load_sources(fixture)
    cases = {case['id']: case for case in fixture['cases']}
    raw = json.loads(args.raw.read_text())
    rows = [replay(cases[row['id']], row, sources) for row in raw['records']]
    summary = {}
    for mode in ('excerpts', 'grounded_spans'):
        summary[mode] = {
            'automatic_answer_passes': sum(row['assemblies'][mode]['automatic_answer']['automatic_passed'] for row in rows),
            'runs': len(rows),
            'total_characters': sum(row['assemblies'][mode]['characters'] for row in rows),
        }
    summary['lost_automatic_passes'] = [
        {'id': row['id'], 'repeat': row['repeat']} for row in rows
        if row['assemblies']['excerpts']['automatic_answer']['automatic_passed']
        and not row['assemblies']['grounded_spans']['automatic_answer']['automatic_passed']]
    report = {'classification': 'Offline same-record extractive assembly comparison; not abstractive synthesis acceptance; manual precision review required',
              'model_calls': 0, 'model': raw['model'], 'summary': summary, 'records': rows,
              'raw_sha256': hashlib.sha256(args.raw.read_bytes()).hexdigest(),
              'fixture_sha256': hashlib.sha256(args.fixture.read_bytes()).hexdigest()}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Audit relationship-check coverage and provenance, separately from answer quality.

Bound denotes recognized local syntax, never semantic entailment. Missing audits
are counted explicitly: earlier rejection and instruction-text paths may skip it.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

STATUSES = ('bound', 'mismatch', 'uncertain', 'not_assessed')


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def score_records(records, passages):
    counts = Counter(); selected_counts = Counter(); rows = []; failures = []
    for ri, record in enumerate(records):
        for ci, check in enumerate(record.get('source_checks', [])):
            audit = check.get('subject_relationship')
            selected = check.get('status') == 'selected'
            status = audit.get('status') if isinstance(audit, dict) else 'missing'
            counts[status] += 1
            if selected: selected_counts[status] += 1
            errors = []
            if audit is not None:
                if not isinstance(audit, dict):
                    errors.append('invalid_audit')
                else:
                    if status not in STATUSES: errors.append('invalid_status')
                    if audit.get('basis') != 'source_local_structure_not_entailment': errors.append('invalid_basis')
                    matches = [p for p in passages if p.get('path') == check.get('path')
                               and sha(p.get('excerpt', '')) == check.get('excerpt_sha256')]
                    if len(matches) != 1:
                        errors.append('audit_without_unique_supplied_passage')
                    else:
                        text = matches[0]['excerpt']
                        for span in audit.get('context_spans', []):
                            start, end = span.get('start'), span.get('end')
                            if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
                                    or text[start:end] != span.get('text') or sha(text[start:end]) != span.get('sha256')):
                                errors.append('invalid_context_span')
                        for observation in audit.get('observations', []):
                            start, end = observation.get('start'), observation.get('end')
                            if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
                                    or not any(s.get('start', len(text)) <= start and end <= s.get('end', -1)
                                               for s in audit.get('context_spans', []))):
                                errors.append('observation_outside_context')
                    if status in ('bound', 'mismatch') and not audit.get('context_spans'):
                        errors.append('binding_without_context')
                    if status == 'bound':
                        required = {'actor', 'relation'} | ({'recipient'} if audit.get('request', {}).get('recipient') else set())
                        observations = audit.get('observations', [])
                        if not observations or any(not required.issubset(o.get('slots', {}))
                                or any(v != 'bound' for v in o.get('slots', {}).values()) for o in observations):
                            errors.append('bound_without_all_bound_slots')
                    if selected and status == 'mismatch': errors.append('selected_mismatch')
                    if selected and audit.get('selection_eligible') is False:
                        errors.append('selected_ineligible_binding')
            rows.append({'requirement_index': ri, 'check_index': ci, 'selected': selected,
                         'status': status, 'selection_eligible': audit.get('selection_eligible') if isinstance(audit, dict) else None,
                         'failures': sorted(set(errors))})
            failures.extend(errors)
    return {'passed': not failures, 'counts': dict(counts), 'selected_counts': dict(selected_counts),
            'ineligible_checks': sum(r['selection_eligible'] is False for r in rows), 'checks': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('raw', 'fixture', 'snapshot', 'output'): parser.add_argument('--'+name, required=True, type=Path)
    args = parser.parse_args()
    import sys
    sys.path[:0] = [str(args.snapshot.resolve()/'scripts'), str(args.snapshot.resolve()/'src'), str(args.snapshot.resolve())]
    from evaluate_library_qa import load_sources, gold_passages
    fixture = json.loads(args.fixture.read_text()); sources = load_sources(fixture)
    cases = {c['id']: c for c in fixture['cases']}; raw = json.loads(args.raw.read_text())
    rows = []
    for row in raw['records']:
        rows.append({'id': row['id'], 'repeat': row['repeat'],
                     'pipeline': score_records(row['response'].get('requirement_records', []), row['retrieved']),
                     'gold': score_records(row['oracle']['records'], gold_passages(cases[row['id']], fixture, sources))})
    summary = {}
    for lane in ('pipeline', 'gold'):
        counts = Counter(); selected = Counter()
        for row in rows:
            counts.update(row[lane]['counts']); selected.update(row[lane]['selected_counts'])
        summary[lane] = {'passed': sum(r[lane]['passed'] for r in rows), 'denominator': len(rows),
                         'counts': dict(counts), 'selected_counts': dict(selected),
                         'ineligible_checks': sum(r[lane]['ineligible_checks'] for r in rows)}
    result = {'classification': 'Structural audit integrity and coverage only; bound is not semantic entailment or answer-quality acceptance',
              'raw_sha256': hashlib.sha256(args.raw.read_bytes()).hexdigest(),
              'fixture_sha256': hashlib.sha256(args.fixture.read_bytes()).hexdigest(), 'summary': summary, 'records': rows}
    with args.output.open('x') as out: out.write(json.dumps(result, indent=2)+'\n')
    print(json.dumps(summary))


if __name__ == '__main__': main()

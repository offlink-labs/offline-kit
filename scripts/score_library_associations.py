#!/usr/bin/env python3
"""Read-only structural/source-association checks alongside layered QA scoring.

Optional requirement fields `expected_patterns_by_source` and
`context_patterns_by_source` map fixture aliases to regex lists. The former
checks selected support; the latter checks displayed evidence context. Patterns
are evaluated independently for each source and never pooled across editions.
This does not establish semantic correctness: independent review is required.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def matches(pattern, text):
    return bool(re.search(pattern, re.sub(r'\s+', ' ', text).strip(), re.I))


def score_associations(case, records, sources):
    checks = []
    for index, requirement in enumerate(case['requirements']):
        failures = []
        if index >= len(records):
            checks.append({'passed': False, 'failures': ['missing_requirement']})
            continue
        record = records[index]
        evidence = record.get('evidence', [])
        selected = [c for c in record.get('source_checks', []) if c.get('status') == 'selected']
        for item in evidence:
            text = item.get('text', '')
            matching = [c for c in selected if all(c.get(k) == item.get(k) for k in ('source_index', 'path', 'excerpt_sha256'))]
            if (not isinstance(text, str) or sha(text) != item.get('excerpt_sha256')
                    or item.get('excerpt_start') != 0 or item.get('excerpt_end') != len(text)):
                failures.append('invalid_evidence_identity')
                continue
            source = next((s for s in sources.values() if s['path'] == item.get('path')), None)
            if (source is None or source.get('file_sha256') != item.get('source_sha256')
                    or text not in source.get('text', '').replace('\r\n', '\n')):
                failures.append('evidence_not_bound_to_source')
            if len(matching) != 1:
                failures.append('ambiguous_or_missing_selected_check')
                continue
            span = matching[0].get('support_span', {})
            start, end = span.get('start'), span.get('end')
            if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
                    or text[start:end] != span.get('text') or sha(text[start:end]) != span.get('sha256')):
                failures.append('support_not_bound_to_excerpt_offsets')
        for check in selected:
            if sum(all(check.get(k) == item.get(k) for k in ('source_index', 'path', 'excerpt_sha256')) for item in evidence) != 1:
                failures.append('selected_check_without_unique_evidence')
        associations = []
        for field, lane in [('expected_patterns_by_source', 'selected_support'), ('context_patterns_by_source', 'evidence_context')]:
            for alias, patterns in requirement.get(field, {}).items():
                if alias not in sources or alias not in requirement['expected_sources']:
                    raise ValueError('Association must name an expected fixture source')
                path = sources[alias]['path']
                texts = ([c.get('support_span', {}).get('text', '') for c in selected if c.get('path') == path]
                         if lane == 'selected_support' else [e['text'] for e in evidence if e.get('path') == path])
                # Each pattern must hold within one source block. Joining unrelated
                # blocks could manufacture a row/column or version association.
                hits = [any(matches(pattern, text) for text in texts) for pattern in patterns]
                associations.append({'source': alias, 'lane': lane, 'hits': hits, 'passed': all(hits)})
        checks.append({'passed': not failures and all(c['passed'] for c in associations),
                       'failures': failures, 'associations': associations})
    return {'passed': len(records) == len(case['requirements']) and all(c['passed'] for c in checks),
            'requirements': checks, 'semantic_review_required': True}


def score_citations(response, retrieved, sources):
    """Verify citation order/source identity against actual supplied passages."""
    citations = response.get('citations', [])
    checks = []
    for citation, passage in zip(citations, retrieved):
        support = citation.get('support', {}) if isinstance(citation, dict) else {}
        path = passage['path'].split('::', 1)[0]
        source = next((s for s in sources.values() if s['path'] == path), None)
        text = passage['excerpt']
        checks.append(bool(source and isinstance(citation, dict) and citation.get('path', '').split('::', 1)[0] == path
                           and support.get('sha256') == source['file_sha256']
                           and support.get('excerpt') == text
                           and support.get('excerpt_sha256') == sha(text)
                           and text.replace('\r\n', '\n') in source['text'].replace('\r\n', '\n')))
    return {'passed': len(citations) == len(retrieved) and all(checks),
            'checks': checks, 'citations': len(citations), 'passages': len(retrieved)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--snapshot', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    import sys
    sys.path[:0] = [str(args.snapshot.resolve()/'scripts'), str(args.snapshot.resolve()/'src'), str(args.snapshot.resolve())]
    from evaluate_library_qa import load_sources
    fixture = json.loads(args.fixture.read_text()); sources = load_sources(fixture)
    cases = {c['id']: c for c in fixture['cases']}
    raw = json.loads(args.raw.read_text()); rows = []
    for row in raw['records']:
        case = cases[row['id']]
        rows.append({'id': row['id'], 'repeat': row['repeat'],
                     'pipeline': score_associations(case, row['response'].get('requirement_records', []), sources),
                     'gold': score_associations(case, row['oracle']['records'], sources),
                     'citations': score_citations(row['response'], row['retrieved'], sources)})
    result = {'classification': 'Structural and per-source association checks; not semantic or human acceptance',
              'raw_sha256': hashlib.sha256(args.raw.read_bytes()).hexdigest(),
              'fixture_sha256': hashlib.sha256(args.fixture.read_bytes()).hexdigest(),
              'summary': {lane: {'passed': sum(r[lane]['passed'] for r in rows), 'denominator': len(rows)}
                          for lane in ('pipeline', 'gold', 'citations')}, 'records': rows}
    with args.output.open('x') as handle:
        handle.write(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result['summary']))


if __name__ == '__main__':
    main()

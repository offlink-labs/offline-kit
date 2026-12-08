#!/usr/bin/env python3
"""Offline CONV foundation: frozen identities, resolver baseline and reviewed lanes.

Does not call inference, download assets, or award milestone acceptance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offline_kit.conversation import ConversationContext, resolve_question, next_context

FILES = ('tests/fixtures/conv-foundation.json', 'config/ai.json', 'tests/test_conv.py',
         'src/offline_kit/conversation.py', 'src/offline_kit/ui_memory.py',
         'src/offline_kit/web.py', 'src/offline_kit/content_evidence.py',
         'scripts/ai.py', 'scripts/evaluate_conv.py', 'frontend/src/Chat.tsx',
         'packages/contracts/src/contracts.ts', 'frontend/src/chat.css',
         'tests/ui/check_conv_browser.py')
LANES = ('retrieval', 'synthesis', 'end_to_end')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze():
    return {'schema_version': 1, 'classification': 'synthetic_development_only',
            'files': {name: digest(ROOT / name) for name in FILES},
            'baseline': 'stateless_current-question resolver (not historical model answers)',
            'model_calls': 0, 'acceptance_eligible': False}


def verify(manifest):
    expected = freeze()
    if manifest != expected:
        raise ValueError('Frozen manifest differs from current inputs; record a new development snapshot')


def run_fixture(manifest):
    verify(manifest)
    cases = json.loads((ROOT / FILES[0]).read_text())['cases']
    results = []
    for case in cases:
        context = ConversationContext()
        for question in case['questions']:
            resolved, _, clarification = resolve_question(question, context)
            context = next_context(context, question, resolved, clarification)
        expected = (case['expected_question'], case['expected_clarification'])
        results.append({'id': case['id'],
                        'baseline_pass': (question, False) == expected,
                        'candidate_pass': (resolved, clarification is not None) == expected})
    return {'classification': 'synthetic_development_only', 'acceptance_eligible': False,
            'model_calls': 0, 'cases': results, 'count': len(results),
            'baseline_correct': sum(r['baseline_pass'] for r in results),
            'candidate_correct': sum(r['candidate_pass'] for r in results),
            'quality_lanes': {lane: 'not_run' for lane in LANES},
            'target_m1': 'not_run'}


def score_review(manifest, review):
    """Score explicit human judgements separately; never infer support from keywords.

    Each lane has baseline/candidate booleans for the same frozen case IDs.
    Review files contain no source text. This development scorer is deliberately
    ineligible for milestone promotion; full CONV blind cases remain to be reviewed.
    """
    verify(manifest)
    if review.get('manifest_sha256') != hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest():
        raise ValueError('Review does not identify this frozen manifest')
    ids = {case['id'] for case in json.loads((ROOT / FILES[0]).read_text())['cases']}
    output = {}
    for lane in LANES:
        rows = review.get(lane, [])
        if len(rows) != len(ids) or {r.get('id') for r in rows} != ids:
            raise ValueError('Every lane must review each frozen case exactly once')
        fields = ('baseline_correct', 'candidate_correct', 'citations_supported', 'false_refusal')
        if any(type(row.get(key)) is not bool for row in rows for key in fields):
            raise ValueError('Review judgements must be explicit booleans')
        output[lane] = {'total': len(rows),
            **{key: sum(row[key] for row in rows) for key in fields},
            'regressions': [r['id'] for r in rows if r['baseline_correct'] and not r['candidate_correct']]}
    return {'classification': 'reviewed_development_only', 'acceptance_eligible': False,
            'lanes': output}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['freeze', 'fixture', 'score'])
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--review', type=Path)
    args = parser.parse_args()
    try:
        if args.action == 'freeze': result = freeze()
        else:
            if not args.manifest: raise ValueError('--manifest is required')
            manifest = json.loads(args.manifest.read_text())
            if args.action == 'fixture': result = run_fixture(manifest)
            else:
                if not args.review: raise ValueError('--review is required')
                result = score_review(manifest, json.loads(args.review.read_text()))
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Evaluate reviewed real-source cases locally; never treat a keyword hit as answer accuracy."""
import argparse
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai
from storage import WorkspaceGuard

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / 'docs/evidence/m8/cases.json'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def evaluate(workspace, cases, infer=False, model=None):
    workspace = Path(workspace)
    config = json.loads((workspace / 'config/ai.json').read_text())
    old_root, old_db = ai.ROOT, ai.DB
    ai.ROOT, ai.DB = workspace, workspace / 'index/catalog.sqlite'
    try:
        with contextlib.closing(sqlite3.connect(ai.DB.as_uri() + '?mode=ro', uri=True)) as con:
            sources = {row[0]: row[1] for row in con.execute('SELECT path,content_id FROM files')}
        results = []
        for case in cases:
            question = case['question']
            start = time.monotonic()
            rows = ai.fts_retrieve(question, config)
            contexts = [{**p, 'source_id': sources.get(p['path'])}
                        for p in ai.context_passages(rows, question, config['rag']['max_context_chars'])]
            # Exact supporting-text check is retrieval evidence only. Human review
            # must assess paraphrases, omissions, every factual claim and refusals.
            anchor = ' '.join(case['expected_passage'].casefold().split())
            context_ids = {c['source_id'] for c in contexts}
            supporting = bool(anchor) and all(s in context_ids for s in case['source_ids']) and any(
                anchor in ' '.join(c['excerpt'].casefold().split()) for c in contexts)
            page = case.get('expected_page')
            if page is not None:
                supporting = supporting and any(f'; page {page};' in c['citation'] for c in contexts)
            result = {'id': case['id'], 'category': case['category'], 'question': question,
                      'expect_refusal': case['expect_refusal'], 'contexts': contexts,
                      'supporting_context_check': supporting,
                      'retrieval_seconds': round(time.monotonic() - start, 4),
                      'answer_review': 'pending human review', 'inference': 'not run'}
            if infer:
                started = time.monotonic()
                generation = {}
                def observed_opener(req, timeout):
                    with ai._local_urlopen(req, timeout) as response:
                        raw = response.read()
                    data = json.loads(raw)
                    for key in ('done', 'done_reason', 'prompt_eval_count', 'eval_count', 'total_duration'):
                        if key in data:
                            generation[key] = data[key]
                    return io.BytesIO(raw)
                try:
                    answer, citations = ai.ask(question, model=model, config=config, opener=observed_opener)
                    result.update(inference='answered', answer=answer, citations=citations)
                except ai.NoMatchingContent as exc:
                    result.update(inference='retrieval_refusal', answer=str(exc), citations=[])
                except ai.IncompleteAnswer as exc:
                    result.update(inference='incomplete_generation', error=str(exc))
                except ai.AIError as exc:
                    result.update(inference='error', error=str(exc))
                result['generation'] = generation
                result['request_seconds'] = round(time.monotonic() - started, 4)
                print(case['id'], result['inference'], flush=True)
            results.append(result)
        answerable = [r for r in results if not r['expect_refusal']]
        return {'schema_version': 1, 'recorded_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                'model': model or config['rag']['default_model'],
                'model_override': model is not None,
                'config_sha256': digest(workspace / 'config/ai.json'),
                'catalog_sha256': digest(ai.DB), 'ai_source_sha256': digest(Path(ai.__file__)),
                'scope': 'Real selected source text; CLI adapter, not browser or M1 acceptance',
                'network_scope': 'Only the configured loopback inference endpoint is used; physical disconnection not verified',
                'answerable_cases': len(answerable),
                'supporting_context_checks_passed': sum(r['supporting_context_check'] for r in answerable),
                'answer_quality_status': 'unaccepted; human review required', 'results': results}
    finally:
        ai.ROOT, ai.DB = old_root, old_db


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--infer', action='store_true', help='Use existing configured local Ollama; no startup or settings changes')
    parser.add_argument('--model', help='Explicit evaluation-only local model override; does not change configuration or download a model')
    args = parser.parse_args()
    workspace = args.workspace.absolute()
    guard = WorkspaceGuard(workspace)
    # All inputs must be ordinary files under the selected mounted workspace.
    for relative in ('config/ai.json', 'index/catalog.sqlite'):
        p = workspace / relative
        if any(x.is_symlink() for x in (p, p.parent)) or not p.is_file():
            parser.error('Unsafe or missing evaluation input')
    runtime = workspace / 'runtime'
    if runtime.is_symlink():
        parser.error('Symlinked runtime directory refused')
    os.umask(0o077)
    runtime.mkdir(exist_ok=True)
    guard.check()
    destination = Path(tempfile.mkdtemp(prefix='m8-results-', dir=runtime))
    cases = json.loads(CASES.read_text())['cases']
    report = evaluate(workspace, cases, args.infer, args.model)
    guard.check()
    (destination / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Supporting context checks: {report['supporting_context_checks_passed']}/{report['answerable_cases']}")
    print('Human answer review: pending; this command does not mark M8 complete.')
    print('Private report:', destination / 'report.json')
    return int(any(r['inference'] in ('error', 'incomplete_generation') for r in report['results']))


if __name__ == '__main__':
    raise SystemExit(main())

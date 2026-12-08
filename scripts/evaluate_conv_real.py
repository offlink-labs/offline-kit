#!/usr/bin/env python3
"""Opt-in real-model CONV development evaluation using authored disposable sources.

No downloads or live catalog writes. Output records observations, never automatic
semantic passes. Transfer cases must stay unrun until the candidate is frozen.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
from scripts import ai

FIXTURE = ROOT / 'tests/fixtures/conv-broad-synthesis.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def populate(target, sources):
    for folder in ('scripts', 'config', 'index', 'knowledge'):
        (target / folder).mkdir()
    for name in ('scripts/ai.py', 'config/ai.json'):
        shutil.copy2(ROOT / name, target / name)
    with sqlite3.connect(target / 'index/catalog.sqlite') as con:
        con.executescript('''CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,body TEXT,
            kind TEXT,source_url TEXT,source_version TEXT,license TEXT,indexed_at REAL,
            parse_status TEXT,duplicate_of INTEGER,sha256 TEXT,source_id TEXT,
            source_verified_at REAL,last_verified REAL);
            CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);''')
        for i, text in enumerate(sources, 1):
            path = f'knowledge/source{i}.txt'
            (target / path).write_text(text)
            con.execute('INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (i, path, f'source{i}.txt', text, 'knowledge', None, 'fixture-1',
                         'authored fixture', time.time(), 'indexed', None,
                         hashlib.sha256(text.encode()).hexdigest(), None, None, None))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',
                        (i, f'source{i}.txt', path, text))


def run_case(case, lane, config):
    calls = []
    original = ai.request.build_opener(ai._NoRedirect()).open

    def capture(req, timeout=90):
        payload = json.loads(req.data)
        assert req.full_url == 'http://127.0.0.1:11435/api/generate'
        assert payload['options'] == {'num_predict': 256, 'num_ctx': 2048}
        with original(req, timeout=timeout) as response:
            raw = response.read()
        result = json.loads(raw)
        calls.append({'options': payload['options'], 'format': payload.get('format'),
                      'prompt_sha256': hashlib.sha256(req.data).hexdigest(),
                      **{k: result.get(k) for k in ('done', 'done_reason', 'prompt_eval_count', 'eval_count')}})
        return io.BytesIO(raw)

    start = time.monotonic()
    record = {'id': case['id'], 'lane': lane}
    try:
        if lane == 'synthesis':
            passages = [{'path': f'knowledge/source{i}.txt', 'citation': f'fixture-{i}', 'excerpt': text}
                        for i, text in enumerate(case['sources'], 1)]
            record['answer'] = ai.generate_answer(case['question'], passages, config['rag']['default_model'], config, capture)
        else:
            from fastapi.testclient import TestClient
            from offline_kit.web import create_app
            from offline_kit.ui_memory import UIMemory
            # Route only model requests through the instrumented loopback opener.
            with tempfile.TemporaryDirectory(prefix='conv-broad-') as tmp:
                target = Path(tmp)
                populate(target, case['sources'])
                # Evaluation-only settings live in the disposable workspace.
                (target/'config/ai.json').write_text(json.dumps(config))
                memory = UIMemory(target)
                memory.update_settings(auto_save=False)
                # Each dynamic ai adapter builds this opener; capture it without recursive wrapping.
                class Opener:
                    open = staticmethod(capture)
                with mock.patch('urllib.request.build_opener', return_value=Opener()):
                    # original() also uses build_opener, so bind the real opener first.
                    with TestClient(create_app(target, login_password='fixture-only', model_list_probe=lambda:[config['rag']['default_model']]),
                                    base_url='http://127.0.0.1', headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='}) as client:
                        token = client.get('/api/session').json()['csrf_token']
                        response = client.post('/api/chat', headers={'Origin':'http://127.0.0.1','X-CSRF-Token':token},
                                               json={'prompt':case['question'], 'model':config['rag']['default_model'],
                                                     'requirement_mode':bool(config['rag'].get('requirement_records')),
                                                     'scope':{'file_ids':list(range(1,len(case['sources'])+1))}})
                        record['http_status'] = response.status_code
                        record['response'] = response.json()
                        record['answer'] = response.json().get('answer')
                        record['saved_conversations'] = len(memory.list_conversations())
    except Exception as exc:
        record['error'] = f'{type(exc).__name__}: {exc}'
    record['seconds'] = round(time.monotonic() - start, 3)
    record['model_calls'] = calls
    record['review'] = 'pending'
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', choices=['development','transfer'], required=True)
    parser.add_argument('--lane', choices=['synthesis','end_to_end'], required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--repeat', type=int, choices=[1,2], default=1)
    args = parser.parse_args()
    if args.output.exists() or args.output.with_suffix('.partial.json').exists():
        parser.error('Output already exists; preserve previous results')
    config = ai.load_config()
    if config['rag']['default_model'] != 'gemma3:1b' or (config['rag']['max_num_ctx'],config['rag']['max_tokens']) != (2048,256):
        parser.error('Runtime differs from frozen baseline')
    plan = json.loads((ROOT/'docs/evidence/conv/broad-plan.json').read_text())
    if sha(FIXTURE) != plan['fixture_sha256'] or sha(ROOT/'config/ai.json') != plan['config_sha256']:
        parser.error('Fixture or runtime config differs from frozen plan')
    report = {'classification':'real_model_development_not_acceptance', 'split':args.split,
              'ai_sha256':sha(ROOT/'scripts/ai.py'), 'fixture_sha256':sha(FIXTURE),
              'config_sha256':sha(ROOT/'config/ai.json'), 'harness_sha256':sha(Path(__file__)), 'records':[]}
    for repeat in range(args.repeat):
        for case in json.loads(FIXTURE.read_text())['cases']:
            if case['split'] != args.split:
                continue
            row = run_case(case, args.lane, config)
            row['repeat'] = repeat + 1
            report['records'].append(row)
            args.output.with_suffix('.partial.json').write_text(json.dumps(report, indent=2)+'\n')
            print(json.dumps({'id':row['id'],'repeat':repeat+1,'calls':len(row['model_calls']),
                              'error':row.get('error'),'http_status':row.get('http_status')}), flush=True)
    args.output.with_suffix('.partial.json').rename(args.output)


if __name__ == '__main__':
    main()

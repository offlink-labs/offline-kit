"""Synthetic multi-document acceptance checks for local retrieval and citations."""
import importlib.util
import contextlib
import json
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('offline_kit_ai_acceptance', ROOT / 'scripts/ai.py')
ai = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ai)
FIXTURE = json.loads((ROOT / 'tests/fixtures/m5-multisource-evaluation.json').read_text())


class MultiSourceAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original_db = ai.DB
        ai.DB = Path(self.tmp.name) / 'catalog.sqlite'
        now = time.time()
        with contextlib.closing(sqlite3.connect(ai.DB)) as con:
            con.executescript('''
                CREATE TABLE files (id INTEGER PRIMARY KEY, path TEXT, body TEXT, source_url TEXT,
                    source_version TEXT, license TEXT, indexed_at REAL, source_verified_at REAL,
                    source_published_at TEXT, parse_status TEXT, duplicate_of INTEGER);
                CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);
            ''')
            for number, doc in enumerate(FIXTURE['documents'], 1):
                con.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                            (number, doc['path'], doc['body'], 'https://example.invalid/' + str(number),
                             doc['version'], FIXTURE['license'], now, now - doc['verified_days_ago'] * 86400,
                             None, 'indexed', None))
                con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',
                            (number, Path(doc['path']).name, doc['path'], doc['body']))
            con.commit()
        self.config = {'rag': {'max_source_age_days': 365, 'max_context_chunks': 8,
                               'max_context_chars': 3000, 'default_model': 'fixture',
                               'max_tokens': 32, 'max_num_ctx': 512,
                               'ollama_host': '127.0.0.1:11435'}}

    def tearDown(self):
        ai.DB = self.original_db
        self.tmp.cleanup()

    def test_retrieval_citation_and_refusal_cases(self):
        passed = 0
        for case in FIXTURE['cases']:
            with self.subTest(case=case['id']):
                rows = ai.fts_retrieve(case['query'], self.config)
                # File-only co-occurrence is now rejected during candidate
                # ranking, before the final context builder or model call.
                self.assertEqual({row[0] for row in rows}, set(case['paths']))
                calls = []
                def opener(request, timeout):
                    calls.append(json.loads(request.data)['prompt'])
                    return type('Response', (), {'read': lambda self: json.dumps({'response':json.dumps({key:'fixture answer' for key in json.loads(request.data)['format']['required']})}).encode()})()
                if not case['paths']:
                    with self.assertRaisesRegex(ai.AIError, 'cannot answer'):
                        ai.ask(case['query'], config=self.config, opener=opener)
                    self.assertFalse(calls, 'unsupported or stale query reached model')
                else:
                    _answer, citations = ai.ask(case['query'], config=self.config, opener=opener)
                    self.assertEqual(len(citations), len(case['paths']))
                    versions = {doc['path']: doc['version'] for doc in FIXTURE['documents']}
                    for path, page in zip(case['paths'], case['pages']):
                        self.assertTrue(any(path in citation and f'page {page}' in citation and
                                            f"version {versions[path]}" in citation
                                            for citation in citations))
                    self.assertTrue(all('source verified' in citation for citation in citations))
                    self.assertTrue(all(citation not in calls[0] for citation in citations))
                    self.assertIn('LOCAL EVIDENCE', calls[0])
                    for passage in ai.context_passages(rows, case['query'], self.config['rag']['max_context_chars']):
                        self.assertIn(passage['excerpt'], calls[0])
                    if case['id'] == 'conflicting-editions':
                        self.assertIn('Do not merge conflicting values', calls[0])
                        self.assertIn('Never choose one source over another', calls[0])
                        self.assertIn('orange', calls[0])
                        self.assertIn('blue', calls[0])
                passed += 1
        self.assertEqual(passed, len(FIXTURE['cases']))


if __name__ == '__main__':
    unittest.main()

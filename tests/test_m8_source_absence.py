"""Scoped fact lookup and source-bounded absence regressions."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai


HOLDOUT = Path(__file__).resolve().parents[1] / 'docs/evidence/m8/source-absence-holdout.json'


class SourceAbsenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original_db = ai.DB
        self.db = Path(self.tmp.name) / 'catalog.sqlite'
        ai.DB = self.db
        self.config = json.loads(ai.CONFIG.read_text())
        with sqlite3.connect(self.db) as con:
            con.executescript('''
                CREATE TABLE files(id INTEGER PRIMARY KEY,path,body,source_url,
                    source_version,license,indexed_at,parse_status,duplicate_of,
                    source_verified_at,source_published_at);
                CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);
            ''')

    def tearDown(self):
        ai.DB = self.original_db
        self.tmp.cleanup()

    def add(self, case, path=None, body=None):
        path = path or f"knowledge/{case['source_id']}.txt"
        body = body if body is not None else case['source_text']
        with sqlite3.connect(self.db) as con:
            cur = con.execute('''INSERT INTO files(path,body,source_url,source_version,
                license,indexed_at,parse_status) VALUES(?,?,?,?,?,?,?)''',
                (path, body, 'https://example.invalid/fixture', 'fixture-1',
                 'CC0', time.time(), 'indexed'))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',
                        (cur.lastrowid, path, path, body))

    def test_frozen_present_and_absent_cases_retrieve_one_complete_unit(self):
        cases = json.loads(HOLDOUT.read_text())['cases']
        for case in cases:
            with self.subTest(case=case['id']):
                with sqlite3.connect(self.db) as con:
                    con.execute('DELETE FROM files_fts')
                    con.execute('DELETE FROM files')
                self.add(case)
                rows = ai.fts_retrieve(case['question'], self.config)
                passages = ai.context_passages(rows, case['question'],
                                               self.config['rag']['max_context_chars'])
                self.assertEqual(len(passages), 1)
                self.assertTrue(passages[0].get('scope_complete'))
                self.assertIn(case['source_text'].splitlines()[0], passages[0]['excerpt'])
                self.assertIn(case['source_id'], passages[0]['citation'])

    def test_incomplete_unit_that_exceeds_context_budget_refuses_before_inference(self):
        case = json.loads(HOLDOUT.read_text())['cases'][0]
        long_body = case['source_text'] + '\n' + ('Additional documented detail. ' * 100)
        self.add(case, body=long_body)
        self.config['rag']['max_context_chars'] = 160
        rows = ai.fts_retrieve(case['question'], self.config)
        passages = ai.context_passages(rows, case['question'], 160)
        self.assertEqual(passages, [])

    def test_ambiguous_same_named_sections_fail_closed(self):
        case = json.loads(HOLDOUT.read_text())['cases'][2]
        self.add(case, path='knowledge/notice-a.txt')
        self.add(case, path='knowledge/notice-b.txt')
        self.assertEqual(ai.fts_retrieve(case['question'], self.config), [])

    def test_scoped_prompt_limits_absence_to_the_complete_unit(self):
        prompt = ai.synthesis_prompt('What is absent?', [{
            'citation': 'knowledge/header.txt',
            'excerpt': 'Complete header.',
            'scope_complete': True,
        }])
        self.assertIn('absence claims only about that section', prompt)
        self.assertIn('Do not generalize', prompt)
        self.assertIn('Citation metadata is provided separately', prompt)
        self.assertIn('include relevant instructions or qualifications', prompt)
        self.assertIn('LOCAL EVIDENCE 1', prompt)
        self.assertNotIn('fixture-7.4', prompt)

    def test_structured_header_field_is_answered_from_body_not_citation_metadata(self):
        cases = json.loads(HOLDOUT.read_text())['cases']
        for case in cases[4:6]:
            with self.subTest(case=case['id']):
                with sqlite3.connect(self.db) as con:
                    con.execute('DELETE FROM files_fts')
                    con.execute('DELETE FROM files')
                self.add(case)
                answer, citations = ai.ask(
                    case['question'], config=self.config,
                    opener=lambda *_a, **_k: self.fail('Structured field answer should not call the model'))
                if case['id'] == 'M8-SA05':
                    self.assertIn('does not contain a field labeled', answer)
                    self.assertNotIn('LR-208', answer)
                else:
                    self.assertIn('2.4.1', answer)
                self.assertEqual(len(citations), 1)

    def test_api_size_limit_uses_explicit_value_or_scoped_absence(self):
        cases = json.loads(HOLDOUT.read_text())['cases']
        for case in cases[:2]:
            with self.subTest(case=case['id']):
                with sqlite3.connect(self.db) as con:
                    con.execute('DELETE FROM files_fts')
                    con.execute('DELETE FROM files')
                self.add(case)
                answer, citations = ai.ask(
                    case['question'], config=self.config,
                    opener=lambda *_a, **_k: self.fail('Complete API field lookup should not call model'))
                if case['id'] == 'M8-SA01':
                    self.assertIn('does not state a maximum file-size limit', answer)
                else:
                    self.assertIn('4096 bytes', answer)
                self.assertEqual(len(citations), 1)
        self.assertEqual(ai.structured_size_limit_answer(
            'The minimum input size is 16 bytes.', 'minimum input size'),
            'The minimum input size is 16 bytes.')

    def test_matching_api_editions_may_answer_only_when_the_scoped_result_agrees(self):
        question = 'Does PacketReader.read_text specify the maximum file size it can decode?'
        base = 'PacketReader.read_text(path)\n\nReads the contents of a file as text.'
        self.add({'source_id':'api-a','source_text':base},path='knowledge/api-a.txt',body=base)
        with sqlite3.connect(self.db) as con:
            cur=con.execute('INSERT INTO files(path,body,source_url,source_version,license,indexed_at,parse_status) VALUES(?,?,?,?,?,?,?)',
                            ('knowledge/api-b.txt',base,'https://example.invalid/fixture','fixture-2','CC0',time.time(),'indexed'))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(cur.lastrowid,'api-b','knowledge/api-b.txt',base))
        rows=ai.fts_retrieve(question,self.config)
        self.assertEqual(len(rows),2)
        answer,citations=ai.ask(question,config=self.config,opener=lambda *_a,**_k:self.fail('Agreed complete absence should be deterministic'))
        self.assertIn('does not state a maximum file-size limit',answer)
        self.assertEqual(len(citations),2)

        with sqlite3.connect(self.db) as con:
            con.execute('UPDATE files SET body=? WHERE path=?',
                        (base+' The maximum input size is 4096 bytes.','knowledge/api-b.txt'))
            con.execute("UPDATE files_fts SET body=? WHERE path=?",
                        (base+' The maximum input size is 4096 bytes.','knowledge/api-b.txt'))
        self.assertEqual(ai.fts_retrieve(question,self.config),[])

    def test_gutenberg_frontmatter_is_a_complete_structured_header_scope(self):
        case = {
            'question': 'What semantic version number does Project Gutenberg assign to this novel edition?',
            'source_id': 'gutenberg-metadata',
            'source_text': ('The Project Gutenberg eBook of Larkspur\n\nTitle: Larkspur\n'
                            'Release date: May 4, 2024\nMost recently updated: June 2, 2025\n\n'
                            '*** START OF THE PROJECT GUTENBERG EBOOK LARKSPUR ***'),
        }
        self.add(case)
        rows = ai.fts_retrieve(case['question'], self.config)
        passages = ai.context_passages(rows, case['question'], self.config['rag']['max_context_chars'])
        self.assertEqual(len(passages), 1)
        self.assertTrue(passages[0].get('scope_complete'))
        self.assertIn('Release date: May 4, 2024', passages[0]['excerpt'])
        answer, _ = ai.ask(case['question'], config=self.config,
                           opener=lambda *_a, **_k: self.fail('Complete structured header should not call model'))
        self.assertIn('does not contain a field labeled', answer)

    def test_notice_paragraph_keeps_local_law_instruction_with_absence_scope(self):
        case = {
            'question': 'Which countries outside the United States does the stored reuse notice certify for identical reuse rights?',
            'source_id': 'reuse-notice-paragraph',
            'source_text': ('Reuse terms:\n\nReaders outside the United States should check the laws where they live before reuse.'),
        }
        self.add(case)
        rows = ai.fts_retrieve(case['question'], self.config)
        passages = ai.context_passages(rows, case['question'], self.config['rag']['max_context_chars'])
        self.assertEqual(len(passages), 1)
        self.assertTrue(passages[0].get('scope_complete'))
        self.assertIn('check the laws where they live', passages[0]['excerpt'])
        answer,_=ai.ask(case['question'],config=self.config,
                        opener=lambda *_a,**_k:self.fail('Scoped notice-list absence is deterministic'))
        self.assertIn('does not list countries',answer)
        self.assertIn('check the laws where they live',answer)
        self.assertIsNone(ai.scoped_notice_absence_answer(
            'Which countries does the stored reuse notice certify?',
            'Canada and Westmark have the same reuse rights.'))

    def test_ordinary_questions_keep_existing_strict_match_behavior(self):
        ordinary = {'question': 'cobalt beacon', 'source_id': 'strict',
                    'source_text': 'A cobalt beacon glows violet.'}
        self.add(ordinary)
        self.assertTrue(ai.fts_retrieve('cobalt beacon', self.config))
        self.assertEqual(ai.fts_retrieve('cobalt beacon quasar', self.config), [])


if __name__ == '__main__':
    unittest.main()

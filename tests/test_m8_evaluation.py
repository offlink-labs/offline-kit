import json
import io
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai
import evaluate_m8


class M8EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root/'config').mkdir(); (self.root/'index').mkdir()
        config = json.loads((evaluate_m8.ROOT/'config/ai.json').read_text())
        (self.root/'config/ai.json').write_text(json.dumps(config))
        with sqlite3.connect(self.root/'index/catalog.sqlite') as c:
            c.executescript('CREATE TABLE files(id INTEGER PRIMARY KEY,path,body,content_id,source_url,source_version,license,indexed_at,parse_status,duplicate_of,source_verified_at,source_published_at); CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);')
            for i, version in enumerate(['3.12.1','3.13.1','3.123.1'],1):
                body='Path.glob fixture method. The fixture lantern is amber.'
                c.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(i,f'knowledge/fixture{i}.txt',body,'fixture',None,version,'CC0',time.time(),'indexed',None,None,None))
                c.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(i,'fixture',f'knowledge/fixture{i}.txt',body))
        self.case={'id':'fixture','category':'direct','question':'fixture lantern','expected_passage':'lantern is amber','source_ids':['fixture'],'expect_refusal':False}

    def tearDown(self): self.tmp.cleanup()

    def test_retrieval_success_never_becomes_answer_acceptance(self):
        result=evaluate_m8.evaluate(self.root,[self.case])
        self.assertEqual(result['supporting_context_checks_passed'],1)
        self.assertEqual(result['results'][0]['inference'],'not run')
        self.assertIn('human review',result['answer_quality_status'])

    def test_model_failure_is_recorded_without_masking_as_refusal(self):
        with mock.patch.object(ai,'ask',side_effect=ai.AIError('synthetic service failure')):
            result=evaluate_m8.evaluate(self.root,[self.case],infer=True)
        self.assertEqual(result['results'][0]['inference'],'error')
        self.assertEqual(result['results'][0]['answer_review'],'pending human review')

    def test_explicit_model_comparison_does_not_rewrite_runtime_config(self):
        path=self.root/'config/ai.json'
        before=path.read_bytes()
        with mock.patch.object(ai,'ask',return_value=('amber',['fixture'])) as ask:
            result=evaluate_m8.evaluate(self.root,[self.case],infer=True,model='comparison:fixture')
        self.assertEqual(ask.call_args.kwargs['model'],'comparison:fixture')
        self.assertEqual(result['model'],'comparison:fixture')
        self.assertTrue(result['model_override'])
        self.assertEqual(path.read_bytes(),before)

    def test_incomplete_generations_are_not_returned_as_answers(self):
        old_db = ai.DB
        try:
            ai.DB = self.root/'index/catalog.sqlite'
            config = json.loads((self.root/'config/ai.json').read_text())
            for fields in ({'done':False}, {'done':True, 'done_reason':'length'}):
                with self.subTest(fields=fields), self.assertRaises(ai.IncompleteAnswer):
                    ai.ask('fixture lantern', config=config, opener=lambda *_a, **_k: io.BytesIO(json.dumps({'response':'partial unsupported text',**fields}).encode()))
            answer, _ = ai.ask('fixture lantern', config=config, opener=lambda req, **_k: io.BytesIO(json.dumps({'response':json.dumps({key:'amber' for key in json.loads(req.data)['format']['required']}),'done':True,'done_reason':'stop'}).encode()))
            self.assertIn('amber',answer)
        finally:
            ai.DB = old_db

    def test_version_filter_keeps_both_requested_editions_and_excludes_prefix_collision(self):
        previous=ai.DB
        try:
            ai.DB=self.root/'index/catalog.sqlite'
            rows=ai.fts_retrieve('How does Path.glob differ between Python 3.12 and 3.13?',json.loads((self.root/'config/ai.json').read_text()))
            self.assertEqual({r[3] for r in rows},{'3.12.1','3.13.1'})
        finally: ai.DB=previous


if __name__=='__main__': unittest.main()

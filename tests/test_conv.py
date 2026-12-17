"""CONV first delivery, using only disposable catalogs and synthetic source text."""
from datetime import timedelta
import hashlib
import io
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offline_kit.conversation import ConversationContext, SourceScope, resolve_question, next_context
from offline_kit.ui_memory import UIMemory
from scripts import ai
from fastapi.testclient import TestClient
from offline_kit import web


class IntentTests(unittest.TestCase):
    def test_bounded_chain_and_comparison(self):
        ctx = ConversationContext()
        for q in ['Explain alpha and beta', 'Compare those', 'Why?']:
            question, followup, clarification = resolve_question(q, ctx)
            self.assertIsNone(clarification)
            ctx = next_context(ctx, q, question, clarification)
        self.assertEqual(question, 'Compare alpha and beta')
        self.assertEqual(followup, 'Explain why')
        self.assertEqual(len(ctx.recent_questions), 3)
        for _ in range(20):
            ctx = next_context(ctx, 'Why?', question, None)
        self.assertEqual(len(ctx.recent_questions), 4)

    def test_ambiguity_and_new_topic(self):
        for q in ['Why?', 'Compare those', 'What does it mean?']:
            self.assertIsNotNone(resolve_question(q, ConversationContext())[2])
        ctx = ConversationContext(anchor='Explain alpha and beta and gamma')
        self.assertIsNotNone(resolve_question('Compare those', ctx)[2])
        self.assertEqual(resolve_question('Explain delta', ctx), ('Explain delta', None, None))

    def test_unambiguous_subject_reference(self):
        context=ConversationContext(anchor='What is alpha?')
        self.assertEqual(resolve_question('What are its limitations?',context),
                         ('What are the limitations of alpha?',None,None))
        self.assertEqual(resolve_question('How does it work?',context),
                         ('How does alpha work?',None,None))

    def test_bounds_and_scope_validation(self):
        for values in ({'file_ids':[0]}, {'file_ids':[1,1]}, {'file_ids':[True]},
                       {'file_ids':[1], 'repository_id':'repo'}, {'file_ids':[1,2,3,4,5]}):
            with self.assertRaises(ValueError): SourceScope(**values)
        with self.assertRaises(ValueError): ConversationContext(anchor='x'*1201)
        with self.assertRaises(ValueError): ConversationContext(version=2)


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for folder in ('scripts', 'config', 'index', 'knowledge'):
            (self.root / folder).mkdir()
        shutil.copy(ROOT / 'scripts/ai.py', self.root / 'scripts/ai.py')
        shutil.copy(ROOT / 'config/ai.json', self.root / 'config/ai.json')
        self.db = self.root / 'index/catalog.sqlite'
        with sqlite3.connect(self.db) as con:
            con.executescript('''CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,body TEXT,
                kind TEXT,source_url TEXT,source_version TEXT,license TEXT,indexed_at REAL,
                parse_status TEXT,duplicate_of INTEGER,sha256 TEXT,source_id TEXT,
                source_verified_at REAL,last_verified REAL);
                CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);''')
            for i, text in [(1, 'Alpha stores data locally. Alpha prevents remote access.'),
                            (2, 'Alpha sends data remotely. Beta uses an unrelated service.')]:
                path = f'knowledge/source{i}.txt'
                (self.root / path).write_text(text)
                con.execute('INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (i,path,f'source{i}.txt',text,'knowledge',None,'1','fixture',time.time(),
                     'indexed',None,hashlib.sha256(text.encode()).hexdigest(),None,None,None))
                con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)', (i,f'source{i}.txt',path,text))
        self.requests = []
        def infer(req, *args, **kwargs):
            self.requests.append(json.loads(req.data))
            return io.BytesIO(json.dumps({'response':json.dumps({key:([] if key == 'missing' else 'Alpha stores data locally.') for key in json.loads(req.data)['format']['required']}), 'done':True}).encode())
        self.addCleanup(mock.patch.stopall)
        mock.patch('urllib.request.urlopen', side_effect=infer).start()
        # ai uses a no-redirect opener, so patch the low-level injectable transport.
        mock.patch('urllib.request.OpenerDirector.open', side_effect=infer).start()
        self.client = TestClient(web.create_app(self.root, login_password='fixture-only', model_list_probe=lambda:['gemma3:1b']),
            base_url='http://127.0.0.1', headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        self.addCleanup(self.client.close)
        self.headers={'Origin':'http://127.0.0.1','X-CSRF-Token':self.client.get('/api/session').json()['csrf_token']}

    def send(self, **body):
        return self.client.post('/api/chat', headers=self.headers, json=body)

    def test_same_file_windows_keep_distinct_citation_excerpts(self):
        excerpts=['Alpha stores data locally.','Alpha prevents remote access.']
        digest=hashlib.sha256((self.root/'knowledge/source1.txt').read_bytes()).hexdigest()
        def answer(*args,**kwargs):
            kwargs['evidence_sink'].extend({'path':'knowledge/source1.txt','citation':'same source',
                'excerpt':text,'source_sha256':digest} for text in excerpts)
            return 'Source 1 and Source 2.',[{'kind':'local_file','path':'knowledge/source1.txt','label':'same source'} for _ in excerpts]
        with mock.patch('offline_kit.web.local_answer',side_effect=answer):
            response=self.send(prompt='Explain Alpha',scope={'file_ids':[1]}).json()
        supports=[c['support'] for c in response['citations']]
        self.assertEqual([s['excerpt'] for s in supports],excerpts)
        self.assertEqual([s['excerpt_sha256'] for s in supports],[hashlib.sha256(t.encode()).hexdigest() for t in excerpts])
        saved=self.client.get('/api/conversations/'+response['conversation_id']).json()
        self.assertEqual(saved['messages'][-1]['citations'],response['citations'])

    def test_partial_outcome_and_gap_survive_saved_text(self):
        from scripts.ai import GroundedAnswer
        answer = GroundedAnswer('Partial answer:\n\nSupported fact.\n\nNot established by the retrieved evidence: duration.', 'partial', ['duration'])
        with mock.patch('offline_kit.web.local_answer', return_value=(answer, [])):
            response = self.send(prompt='Explain alpha').json()
        self.assertEqual(response['outcome'], 'partial')
        self.assertEqual(response['unresolved_parts'], ['duration'])
        saved = self.client.get('/api/conversations/' + response['conversation_id']).json()
        self.assertIn('Not established', saved['messages'][-1]['text'])

    def test_scoped_followups_reopen_and_excerpt(self):
        result = self.send(prompt='Explain alpha', scope={'file_ids':[1]})
        self.assertEqual(result.status_code,200,result.text)
        first=result.json(); cid=first['conversation_id']
        self.assertNotIn('remotely', self.requests[-1]['prompt'])
        support=first['citations'][0]['support']
        self.assertIn('Alpha stores data locally.', support['excerpt'])
        self.assertEqual(self.client.get(f"/api/chat/evidence/1?sha256={support['sha256']}").status_code,200)
        reopened=self.client.get(f'/api/conversations/{cid}').json()
        self.assertEqual(reopened['context']['scope']['file_ids'],[1])
        result=self.send(prompt='Why?',conversation_id=cid)
        self.assertEqual(result.status_code,200,result.text)
        self.assertIn('What purpose does alpha serve, and why is it useful?', self.requests[-1]['prompt'])
        self.assertNotIn('remotely', self.requests[-1]['prompt'])
        self.assertEqual(result.json()['resolved_question'],'Explain alpha')
        self.assertEqual(self.requests[-1]['options'], {'num_predict':256,'num_ctx':2048})
        self.assertIn('Do not infer performance',self.requests[-1]['prompt'])
        self.assertIn('Never append sources',self.requests[-1]['prompt'])

    def test_no_scope_widening_or_catalog_bypass(self):
        self.assertEqual(self.send(prompt='Explain beta',scope={'file_ids':[1]}).status_code,503)
        self.assertEqual(self.send(prompt='catalog: music',scope={'file_ids':[1]}).status_code,503)
        self.assertEqual(self.requests,[])

    def test_deleted_conversation_checked_before_inference(self):
        first=self.send(prompt='Explain alpha').json()
        self.client.delete('/api/conversations/'+first['conversation_id'],headers=self.headers)
        count=len(self.requests)
        self.assertEqual(self.send(prompt='Why?',conversation_id=first['conversation_id']).status_code,400)
        self.assertEqual(len(self.requests),count)
        self.assertEqual(self.send(prompt='Why?').json()['outcome'],'needs_clarification')
        with sqlite3.connect(self.root/'runtime/ui/state.sqlite') as con:
            self.assertEqual(con.execute('SELECT count(*) FROM conversation_context WHERE conversation_id=?',
                (first['conversation_id'],)).fetchone()[0],0)

    def test_changed_source_and_symlink_rejected(self):
        first=self.send(prompt='Explain alpha',scope={'file_ids':[1]}).json()
        support=first['citations'][0]['support']
        source=self.root/'knowledge/source1.txt'
        source.write_text('Changed bytes')
        self.assertEqual(self.client.get(f"/api/chat/evidence/1?sha256={support['sha256']}").status_code,409)
        self.assertEqual(self.send(prompt='Why?',conversation_id=first['conversation_id']).status_code,409)
        source.unlink();source.symlink_to(self.root/'knowledge/source2.txt')
        self.assertEqual(self.send(prompt='Explain alpha',scope={'file_ids':[1]}).status_code,404)

    def test_session_only_and_context_isolation(self):
        memory=UIMemory(self.root);memory.update_settings(auto_save=False)
        first=self.send(prompt='Explain alpha',scope={'file_ids':[1]}).json()
        self.assertFalse(first['saved']); self.assertIsNone(first['conversation_id'])
        result=self.send(prompt='Why?',session_context=first['context'])
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()['resolved_question'],'Explain alpha')
        self.assertEqual(self.send(prompt='Why?').json()['outcome'],'needs_clarification')
        with sqlite3.connect(memory.db) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM messages').fetchone()[0],0)
            self.assertEqual(con.execute('SELECT count(*) FROM conversation_context').fetchone()[0],0)

    def test_legacy_migration_and_expiry(self):
        memory=UIMemory(self.root)
        cid=memory.save_exchange('Explain alpha','untrusted previous answer',[],'local')['conversation_id']
        result=self.send(prompt='Why?',conversation_id=cid)
        self.assertEqual(result.status_code,200,result.text)
        self.assertNotIn('untrusted previous answer',self.requests[-1]['prompt'])
        with sqlite3.connect(memory.db) as con:
            con.execute("UPDATE conversations SET expires_at='2000-01-01T00:00:00+00:00' WHERE id=?",(cid,))
        count=len(self.requests)
        self.assertEqual(self.send(prompt='Why?',conversation_id=cid).status_code,400)
        self.assertEqual(len(self.requests),count)

    def test_private_context_not_persisted_when_saving_is_enabled(self):
        memory=UIMemory(self.root);memory.update_settings(auto_save=False)
        private=self.send(prompt='Explain alpha').json()
        memory.update_settings(auto_save=True)
        reply=self.send(prompt='Why?',session_context=private['context']).json()
        self.assertEqual(reply['outcome'],'needs_clarification')
        self.assertEqual(reply['context']['anchor'],'')
        self.assertNotIn('Explain alpha',json.dumps(memory.get_conversation(reply['conversation_id'])))

    def test_reset_reselects_reindexed_source_and_clears_topic(self):
        first=self.send(prompt='Explain alpha',scope={'file_ids':[1]}).json()
        source=self.root/'knowledge/source1.txt';body='Alpha is a replacement local reference.'
        source.write_text(body)
        with sqlite3.connect(self.db) as con:
            con.execute('UPDATE files SET body=?,sha256=? WHERE id=1',(body,hashlib.sha256(body.encode()).hexdigest()))
            con.execute('UPDATE files_fts SET body=? WHERE rowid=1',(body,))
        self.assertEqual(self.send(prompt='Why?',conversation_id=first['conversation_id']).status_code,409)
        result=self.send(prompt='Explain alpha',conversation_id=first['conversation_id'],reset_context=True,scope={'file_ids':[1]})
        self.assertEqual(result.status_code,200,result.text)

    def test_repository_scope_persists_and_never_reads_other_sources(self):
        relative='repositories/alpha/README.md'
        target=self.root/relative;target.parent.mkdir(parents=True)
        (self.root/'knowledge/source1.txt').rename(target)
        with sqlite3.connect(self.db) as con:
            con.execute("UPDATE files SET path=?,kind='repositories',name='README.md' WHERE id=1",(relative,))
            con.execute("UPDATE files_fts SET path=?,name='README.md' WHERE rowid=1",(relative,))
        record={'path':'repositories/alpha','indexing_status':'indexed'}
        with mock.patch('offline_kit.repository_library.lookup_repository',return_value=record):
            first=self.send(prompt='Explain alpha',scope={'repository_id':'fixture-repo'}).json()
            self.assertEqual(first['context']['scope']['repository_id'],'fixture-repo')
            result=self.send(prompt='Why?',conversation_id=first['conversation_id'])
            self.assertEqual(result.status_code,200,result.text)
            self.assertNotIn('remotely',self.requests[-1]['prompt'])

    def test_source_changed_during_generation_is_not_saved(self):
        def changed(req,*args,**kwargs):
            (self.root/'knowledge/source1.txt').write_text('Replaced during generation')
            return io.BytesIO(json.dumps({'response':json.dumps({'answer':'old answer'}),'done':True}).encode())
        with mock.patch('urllib.request.OpenerDirector.open',side_effect=changed):
            result=self.send(prompt='Explain alpha',scope={'file_ids':[1]})
        self.assertEqual(result.status_code,409,result.text)
        self.assertEqual(UIMemory(self.root).list_conversations(),[])

    def test_context_migration_is_additive_and_repeatable(self):
        memory=UIMemory(self.root)
        cid=memory.save_exchange('What is alpha?','Original answer',[],'local')['conversation_id']
        with sqlite3.connect(memory.db) as con:
            con.execute('DROP TABLE conversation_context')
            con.execute('PRAGMA user_version=0')  # Simulate the unversioned pre-context store.
        for _ in range(2):
            reopened=UIMemory(self.root).get_conversation(cid)
            self.assertIsNone(reopened['context'])
            self.assertEqual(reopened['messages'][1]['text'],'Original answer')
        self.assertEqual(self.send(prompt='Why?',conversation_id=cid).status_code,200)

    def test_context_save_failure_rolls_back_exchange(self):
        memory=UIMemory(self.root)
        with self.assertRaises(TypeError):
            memory.save_exchange('question','answer',[],'local',context={'invalid':object()})
        self.assertEqual(memory.list_conversations(),[])
        with sqlite3.connect(memory.db) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM messages').fetchone()[0],0)
            self.assertEqual(con.execute('SELECT count(*) FROM conversation_context').fetchone()[0],0)

    def test_selection_and_invalid_ids(self):
        self.assertEqual(len(self.client.get('/api/chat/sources?q=source1').json()['items']),1)
        for scope,status in [({'file_ids':[999]},404),({'file_ids':['../private']},422),
                             ({'file_ids':[1],'repository_id':'x'},422)]:
            self.assertEqual(self.send(prompt='Explain alpha',scope=scope).status_code,status)
        cid=self.send(prompt='Explain alpha').json()['conversation_id']
        self.assertEqual(self.send(prompt='Why?',conversation_id=cid,session_context={}).status_code,400)

class SynthesisTests(unittest.TestCase):
    def test_provenance_is_never_synthesis_evidence(self):
        passages=[{'path':'knowledge/Invented-Team/guide.txt','citation':'Invented-Team publisher',
                   'excerpt':'Alpha is a local reference.'}]
        prompt=ai.synthesis_prompt('What is alpha?',passages)
        self.assertNotIn('Invented-Team',prompt)
        self.assertIn('LOCAL EVIDENCE 1',prompt)
        self.assertIn('Alpha is a local reference.',prompt)
        self.assertIn('at most 80 words',prompt)

    def test_decorative_images_are_not_model_evidence(self):
        text='# Delta\n\n![decorative](untrusted-image.jpg)\n\nDelta supports arithmetic.'
        self.assertNotIn('untrusted-image.jpg',ai.model_evidence_text(text))
        self.assertIn('Delta supports arithmetic.',ai.model_evidence_text(text))

    def test_definition_and_example_keep_complete_source_sections(self):
        intro='# Delta\n\nDelta is a small calculator for teaching arithmetic.\n\n'
        example='### Example\n\nThis example describes a classroom exercise in which students calculate the total cost of three items, compare the total against a fixed budget, and check their arithmetic by hand.'
        text=intro+'### Installation\n\nRun installer.\n\n'+example+'\n\n### Other\n\nUnrelated material.'
        p={'path':'knowledge/delta.md','citation':'metadata','excerpt':text,'source_sha256':'a'*64,
           'provenance':{'excerpt_sha256':'old'}}
        selected=ai.conversation_passages('What is Delta?',[p])[0]
        self.assertEqual(selected['excerpt'],intro.strip())
        chosen=ai.conversation_passages('What is Delta?',[p],'Give a source-supported example')[0]
        self.assertEqual(chosen['excerpt'],example)
        self.assertIn(chosen['excerpt'],text)
        self.assertEqual(chosen['source_sha256'],'a'*64)
        self.assertEqual(chosen['provenance']['excerpt_sha256'],hashlib.sha256(example.encode()).hexdigest())
        self.assertEqual(ai.conversation_passages('When does Delta stop?',[p]),[p])
        self.assertEqual(ai.conversation_passages('What is Other?',[p]),[p])

    def test_model_sentence_selection_is_validated_and_quoted(self):
        passage={'excerpt':'# Delta\n\nDelta is a calculator. Potentially useful for teaching.', 'answer_mode':'source_sentences'}
        config=ai.load_config()
        def response(selection):
            return lambda *a,**k: io.BytesIO(json.dumps({'response':json.dumps(selection),'done':True}).encode())
        answer=ai.generate_answer('What is Delta?',[passage],None,config,response({'sentences':[0]}),followup='Explain why')
        self.assertEqual(answer,'From the selected source:\n\n> Potentially useful for teaching.')
        answer=ai.generate_answer('What is Delta?',[passage],None,config,response({'sentences':[1]}))
        self.assertIn('> Delta is a calculator.',answer)
        self.assertIn('> Potentially useful for teaching.',answer)
        for invalid in ({'sentences':[99]}, {'sentences':[-1]}, {'sentences':[True]}, {'sentences':[]}, {'sentences':[0],'claim':'invented'}, {'sentences':'0'}):
            with self.subTest(invalid=invalid), self.assertRaises(ai.AIError):
                ai.generate_answer('What is Delta?',[passage],None,config,response(invalid))

    def test_followups_request_content_not_question_analysis(self):
        self.assertIn('purpose does alpha serve',ai.synthesis_request('What is alpha?','Explain why'))
        self.assertIn('three short',ai.synthesis_request('What is alpha?','Explain in more detail'))
        self.assertIn('appears in the evidence',ai.synthesis_request('What is alpha?','Give a source-supported example'))
        self.assertIn('evidence gives no reason',ai.synthesis_request('When does alpha stop?','Explain why'))
        with self.assertRaises(ai.AIError):ai.synthesis_request('alpha','Invent a story')


class EvaluationTests(unittest.TestCase):
    def test_frozen_foundation_and_distinct_lanes(self):
        from scripts.evaluate_conv import freeze, run_fixture, score_review, LANES
        manifest=freeze()
        report=run_fixture(manifest)
        self.assertEqual(report['candidate_correct'],report['count'])
        self.assertFalse(report['acceptance_eligible'])
        self.assertEqual(report['quality_lanes']['synthesis'],'not_run')
        altered=json.loads(json.dumps(manifest));altered['files']['config/ai.json']='wrong'
        with self.assertRaises(ValueError): run_fixture(altered)
        review={'manifest_sha256':hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()}
        for lane in LANES:
            review[lane]=[{'id':r['id'],'baseline_correct':True,'candidate_correct':False,
                          'citations_supported':False,'false_refusal':True} for r in report['cases']]
        scored=score_review(manifest,review)
        self.assertEqual(len(scored['lanes']['synthesis']['regressions']),report['count'])
        review['retrieval'].pop()
        with self.assertRaises(ValueError):score_review(manifest,review)

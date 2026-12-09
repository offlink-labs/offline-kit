"""Broader CONV regressions with authored sources and a fake model transport."""
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock
from scripts import ai
from scripts.evaluate_conv_real import populate
from offline_kit.conversation import ConversationContext, resolve_question


class BroadSynthesisTests(unittest.TestCase):
    def setUp(self):
        self.config = ai.load_config()

    def test_single_turn_json_and_fail_closed_envelope(self):
        seen = []
        def transport(req, **kwargs):
            seen.append(json.loads(req.data))
            return io.BytesIO(json.dumps({'response':json.dumps({'answer':'A supported answer.'}), 'done':True}).encode())
        answer = ai.generate_answer('How does a fixture work?', [{'excerpt':'A fixture runs locally.'}], None, self.config, transport)
        self.assertEqual(answer, 'A supported answer.')
        self.assertNotIn('system', seen[0])
        self.assertEqual(seen[0]['options'], {'num_predict':256,'num_ctx':2048})
        for value in ({'answer':''}, {'answer':1}, {'answer':'text','extra':'claim'}, [], 'plain answer'):
            with self.subTest(value=value), self.assertRaises(ai.AIError):
                ai.generate_answer('Question', [{'excerpt':'Text'}], None, self.config,
                    lambda *a,**k: io.BytesIO(json.dumps({'response':json.dumps(value),'done':True}).encode()))

    def test_multiple_source_fields_keep_attribution_and_require_coverage(self):
        passages=[{'excerpt':'Note one says six days.'},{'excerpt':'Note two says nine days.'}]
        def reply(data):
            return lambda *a,**k: io.BytesIO(json.dumps({'response':json.dumps(data),'done':True}).encode())
        answer=ai.generate_answer('What duration?',passages,None,self.config,
                                  reply({'source_1':'Six days.','source_2':'Nine days.'}))
        self.assertIn('Source 1: Six days.',answer)
        self.assertIn('Source 2: Nine days.',answer)
        with self.assertRaises(ai.AIError):
            ai.generate_answer('What duration?',passages,None,self.config,reply({'source_1':'Six days.'}))

    def test_embedded_pronouns_do_not_override_explicit_subject(self):
        for q in ('Describe the order for restoring a cobalt bundle and what to do if its checksum fails.',
                  'How is the copper sorter powered, and what is its maximum throughput?',
                  'Compare small and large indigo batches without mixing their units.'):
            self.assertEqual(resolve_question(q,ConversationContext()),(q,None,None))
        for q in ('How does it work?', 'What are its limitations?', 'Tell me about them', 'Tell me the difference between those'):
            self.assertIsNotNone(resolve_question(q,ConversationContext())[2])

    def test_selected_complete_documents_cover_comparison_without_scope_widening(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            populate(root,['The north cache retains pages for ten days. Pages work offline.',
                           'The south cache retains pages until deletion. Pages work offline.'])
            with mock.patch.object(ai,'DB',root/'index/catalog.sqlite'), mock.patch.object(ai,'ROOT',root):
                paths=['knowledge/source1.txt','knowledge/source2.txt']
                q='How do the north and south caches differ in retention and offline access?'
                rows=ai.fts_retrieve(q,self.config,file_paths=paths,_selected_complete=True)
                self.assertEqual({r[0] for r in rows},set(paths))
                self.assertEqual(len(ai.context_passages(rows,q,6000)),2)
                self.assertEqual(ai.fts_retrieve('What is the capital of France?',self.config,file_paths=paths,_selected_complete=True),[])
                self.assertEqual(ai.fts_retrieve(q,self.config,_selected_complete=True),[])
                only=ai.fts_retrieve(q,self.config,file_paths=paths[:1],_selected_complete=True)
                self.assertEqual([r[0] for r in only],paths[:1])
                self.assertEqual(ai.fts_retrieve('What is the current status of the north cache?',self.config,file_paths=paths[:1],_selected_complete=True),[])
                with sqlite3.connect(ai.DB) as con:
                    con.execute('UPDATE files SET source_verified_at=1 WHERE id=1')
                self.assertEqual(ai.fts_retrieve(q,self.config,file_paths=paths[:1],_selected_complete=True),[])

    def test_large_markdown_keeps_unique_relevant_section_complete(self):
        intro='# Delta\n\n'+('General introduction. '*100)
        support='## Validation\n\nDelta validation compares checksums. A failed checksum preserves the active file.'
        text=intro+'\n\n'+support+'\n\n## Other\n\nUnrelated.'
        row=('knowledge/delta.md',text,None,None,None,1,'indexed',None,None,{'complete_selected':True})
        found=ai.bounded_context(row,'How does Delta validation handle a failed checksum?',6000)
        self.assertEqual(found[0],support)
        self.assertIn('source verification date unknown',found[1])
        definition=ai.bounded_context(row,'What is Delta?',6000)
        self.assertEqual(definition[0],text)

    def test_complete_document_is_never_silently_truncated(self):
        row=('knowledge/large.txt','Large cache '+ 'details '*2000,None,None,None,1,'indexed',None,None,{'complete_selected':True})
        self.assertIsNone(ai.bounded_context(row,'large cache',6000))


if __name__=='__main__':
    unittest.main()

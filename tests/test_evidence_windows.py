import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.evidence_windows import ranked_windows, pack_passage, words
from offline_kit.answer_requirements import selection_request, collect_records, plan_question
from scripts import ai

class WindowTests(unittest.TestCase):
    def test_possessives_do_not_create_empty_or_article_anchors(self):
        self.assertEqual(words('as Captain Rowan’s business'), {'captain','rowan','business'})
    def test_long_document_keeps_complete_late_paragraph(self):
        target='The observatory stores its records in a locked cabinet. Access requires a permit.'
        body=('Unrelated landscape.\n\n'*10000)+target
        self.assertEqual(ranked_windows(body,'Where are observatory records stored?',500)[0],target)
    def test_oversized_sentence_is_not_clipped(self):
        self.assertIsNone(pack_passage('Cabinet '+('x'*3000),'Cabinet',500))
    def test_following_condition_stays_attached(self):
        body='Pressure is 8 bar. However, wet operation is limited to 2 bar. '+('Other material. '*200)
        result=pack_passage(body,'What pressure?',100)
        self.assertIn('wet operation',result)
        self.assertIn(result,body)
    def test_table_header_is_not_severed_to_fit(self):
        body='| Name | Input | Output |\n| --- | --- | --- |\n| Alder | 2 | 8 |'
        self.assertIsNone(pack_passage(body,'Alder output',40,'table.md'))
    def test_code_body_preserves_indentation(self):
        text='class A:\n    def irrelevant(self):\n        return 7\n\n    def clear(self):\n        self.value = 0\n'
        result=pack_passage(text,'What does clear do?',65,'code.py')
        self.assertEqual(result,'class A:\n    def clear(self):\n        self.value = 0')
    def test_identical_methods_keep_the_requested_class_owner(self):
        body='class North:\n    def limit(self):\n        return 4\n\nclass South:\n    def limit(self):\n        return 9\n'
        result=pack_passage(body,'What does South.limit return?',75,'api.py')
        self.assertIn('class South:',result);self.assertIn('return 9',result);self.assertNotIn('return 4',result)
    def test_quantity_cue_does_not_choose_nonnumeric_distractor(self):
        body='The ranger discussed how many cabins needed new windows.\n\nThe site has seven cabins for overnight visitors.'
        self.assertIn('seven cabins',ranked_windows(body,'How many cabins does the site have?',200)[0])
    def test_pronoun_context_is_original_contiguous_text(self):
        body=('Unrelated scenery.\n\n'*500)+'Captain Rowan inspected the station.\n\nHis crew consisted of eight sailors.'
        windows=ranked_windows(body,'How many sailors were in Captain Rowan’s crew?',200)
        self.assertTrue(any('Captain Rowan' in w and 'eight sailors' in w and w in body for w in windows))
    def test_pdf_heading_and_wrapped_condition_survive(self):
        text='[page 1]\nOptional items:\nBlanket for each person\nif the weather is cold.\nRadio\n'
        result=pack_passage(text,'What blanket?',75,'list.pdf')
        self.assertIn('Optional items:',result);self.assertIn('if the weather is cold.',result)
    def test_pdf_packing_skips_unrelated_items_but_retains_heading(self):
        body='Optional items:\n'+('Unrelated object\n'*100)+'Matches in a waterproof container\n'
        packed=pack_passage(body,'Where should matches be kept?',100,'list.pdf')
        self.assertEqual(packed,'Optional items:\nMatches in a waterproof container')
    def test_long_window_is_not_labeled_complete_source(self):
        text=('Unrelated material.\n\n'*1000)+'The observatory records require a permit.'
        row=('knowledge/long.txt',text,None,None,None,0,'indexed',None,None,{'complete_selected':True})
        passage=ai.context_passages([row],'What observatory records?',6000)[0]
        self.assertFalse(passage['scope_complete'])
    def test_payload_stays_in_existing_budget(self):
        text='Other material.\n\n'*200+'The cabinet is locked.\n\n'
        rag=ai.load_config()['rag'];payload=selection_request({'label':'What cabinet?'},[{'excerpt':text}],None,rag)
        self.assertLessEqual(len(payload['prompt'].encode())+rag['max_tokens']+256,rag['max_num_ctx'])
        self.assertEqual(payload['options'],{'num_predict':256,'num_ctx':2048})

if __name__=='__main__':unittest.main()

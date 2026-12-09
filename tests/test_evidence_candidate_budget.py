"""Retrieval and selection share the same conservative prompt-byte budget."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.evidence_catalog import candidate_budget,selection_request

class CandidateBudgetTests(unittest.TestCase):
    def test_full_causal_unit_uses_remaining_budget_without_changing_options(self):
        rag={'max_num_ctx':2048,'max_tokens':256,'default_model':'test'}
        label='Why does the director caution the apprentice against this purchase?'
        budget=candidate_budget(label,rag)
        text='Because '+('x'*(budget-9))+'.'
        request,catalog=selection_request({'label':label},{'path':'record.txt','excerpt':text},'test',rag)
        self.assertIn(text,catalog.values())
        self.assertLessEqual(len(request['prompt'].encode())+rag['max_tokens']+256,rag['max_num_ctx'])
        self.assertEqual(request['options'],{'num_predict':256,'num_ctx':2048})
    def test_unicode_question_consumes_actual_bytes(self):
        rag={'max_num_ctx':2048,'max_tokens':256}
        self.assertEqual(candidate_budget('Why é?',rag),candidate_budget('Why e?',rag)-1)
    def test_excessive_question_has_no_candidate_allowance(self):
        self.assertEqual(candidate_budget('Why '+('x'*3000),{'max_num_ctx':2048,'max_tokens':256}),0)

if __name__=='__main__':unittest.main()

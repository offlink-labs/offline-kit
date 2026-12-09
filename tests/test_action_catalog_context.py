import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from offline_kit.evidence_catalog import sentence_spans, selection_request

class ActionCatalogContextTests(unittest.TestCase):
    def test_quoted_denial_stays_with_its_explanation(self):
        text = '“I did not intend to visit. Do not suppose I came to ask for help.”'
        self.assertEqual(sentence_spans(text), [text])

    def test_question_stays_with_reported_answer(self):
        text = 'She asked whether the household was away? A reassuring negative followed.'
        self.assertIn(text, sentence_spans(text))
        self.assertNotIn(text.split("? ")[0]+"?", sentence_spans(text))

    def test_complete_causal_paragraph_fits_unchanged_context_limit(self):
        text = 'Mira delayed the visit because ' + ('the route was flooded; ' * 44) + 'there was no safe way through.'
        payload, catalog = selection_request({'label':'Why did Mira delay the visit?'}, {'excerpt':text,'path':'book.txt'}, 'test', {'max_num_ctx':2048,'max_tokens':256})
        self.assertIn(text, catalog.values())
        self.assertEqual(payload['options'], {'num_predict':256,'num_ctx':2048})
        self.assertLessEqual(len(payload['prompt'].encode())+256+256, 2048)

    def test_oversized_causal_paragraph_still_fails_closed(self):
        text = 'Mira delayed because ' + ('the road was flooded; ' * 100) + 'but that account was false.'
        payload, _ = selection_request({'label':'Why did Mira delay?'}, {'excerpt':text,'path':'book.txt'}, 'test', {'max_num_ctx':2048,'max_tokens':256})
        self.assertIsNone(payload)

    def test_linked_request_and_outcome_share_candidate(self):
        text = 'Rowan requested a seat, but in vain. Mira refused the request.'
        payload, catalog = selection_request({'label':'Did Rowan request a seat and did she accept?'}, {'excerpt':text,'path':'book.txt'}, 'test', {'max_num_ctx':2048,'max_tokens':256})
        self.assertIn(text, catalog.values())

    def test_normal_narrative_keeps_established_discrimination_prompt(self):
        payload, _ = selection_request({'label':'Why did Mira leave?'}, {'excerpt':'Mira left because the work was complete.','path':'book.txt'}, 'test', {'max_num_ctx':2048,'max_tokens':256})
        self.assertIn('Another person or event is not support.', payload['prompt'])
        self.assertIn('Match the actor, recipient, action and occasion asked about.', payload['prompt'])

    def test_only_oversized_causal_paragraph_uses_compact_fallback(self):
        text = 'Mira delayed the visit because ' + ('the route was flooded; ' * 44) + 'there was no safe way through.'
        payload, catalog = selection_request({'label':'Why did Mira delay the visit?'}, {'excerpt':text,'path':'book.txt'}, 'test', {'max_num_ctx':2048,'max_tokens':256})
        self.assertIn(text, catalog.values())
        self.assertIn('Stated unknowns can answer.', payload['prompt'])
        self.assertLessEqual(len(payload['prompt'].encode())+512,2048)

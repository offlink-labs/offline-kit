"""Independent adversarial checks for local structural relationship audits."""
import hashlib
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.evidence_relations import check_relation


class AdversarialRelationTests(unittest.TestCase):
    question = 'Why does Alice advise Bruno to wait?'

    def test_correct_frame_in_same_paragraph_cannot_bind_unrelated_selected_sentence(self):
        quote = 'The harbour charges were reduced.'
        passage = 'Alice advised Bruno to wait. '+quote
        self.assertNotEqual(check_relation(self.question, quote, passage)['status'], 'bound')

    def test_matching_name_elsewhere_does_not_rescue_wrong_selected_actor(self):
        quote = 'Clara advised Bruno to wait because of the storm.'
        passage = 'Alice advised Bruno to travel next week. '+quote
        self.assertEqual(check_relation(self.question, quote, passage)['status'], 'mismatch')

    def test_other_recipient_in_selected_statement_cannot_borrow_matching_recipient(self):
        quote = 'Alice advised Clara to wait because of the storm.'
        passage = 'Alice advised Bruno to leave early. '+quote
        self.assertEqual(check_relation(self.question, quote, passage)['status'], 'mismatch')

    def test_reason_clause_is_tethered_to_its_actual_sentence(self):
        quote = 'because the causeway was flooded'
        passage = 'Alice advised Bruno to leave. Clara advised Bruno to wait '+quote+'.'
        self.assertEqual(check_relation(self.question, quote, passage)['status'], 'mismatch')

    def test_honorific_period_does_not_sever_wrong_actor_from_selected_reason(self):
        quote = 'because the causeway was flooded'
        passage = 'Mr. Rowan refused the crossing '+quote+'.'
        audit = check_relation('Why does Mrs. Rowan refuse the crossing?', quote, passage)
        self.assertEqual(audit['status'], 'mismatch')

    def test_same_honorific_remains_bound_to_selected_reason(self):
        quote = 'because the causeway was flooded'
        passage = 'Mrs. Rowan refused the crossing '+quote+'.'
        audit = check_relation('Why does Mrs. Rowan refuse the crossing?', quote, passage)
        self.assertEqual(audit['status'], 'bound')

    def test_ambiguous_pronoun_cannot_be_promoted_to_named_actor(self):
        passage = 'Alice met Clara. She advised Bruno to wait because of the storm.'
        quote = 'She advised Bruno to wait because of the storm.'
        self.assertNotEqual(check_relation(self.question, quote, passage)['status'], 'bound')

    def test_same_role_with_unresolved_owner_is_not_bound(self):
        text = 'Her supervisor advised Bruno to wait because the road was closed.'
        self.assertNotEqual(check_relation("Why does Alice's supervisor advise Bruno to wait?", text, text)['status'], 'bound')

    def test_wrong_quote_speaker_cannot_borrow_prior_correct_frame(self):
        quote = 'I advise you to wait because of the storm.'
        passage = 'Alice advised Bruno to leave. Clara said, “'+quote+'”'
        self.assertEqual(check_relation(self.question, quote, passage)['status'], 'mismatch')

    def test_explicit_negative_action_has_negative_polarity(self):
        text = 'Alice never advised Bruno to wait.'
        audit = check_relation(self.question, text, text)
        self.assertEqual(audit['status'], 'bound')
        self.assertTrue(all(o['polarity'] == 'negative' for o in audit['observations']))

    def test_context_retains_condition_with_exact_offsets_and_hash(self):
        quote = 'Alice advised Bruno to wait unless the storm cleared.'
        passage = 'Previous section.\n\n'+quote+' Only the captain can waive this condition.\n\nLater section.'
        audit = check_relation(self.question, quote, passage)
        self.assertEqual(audit['status'], 'bound')
        self.assertTrue(any('Only the captain' in s['text'] for s in audit['context_spans']))
        for span in audit['context_spans']:
            self.assertEqual(passage[span['start']:span['end']], span['text'])
            self.assertEqual(hashlib.sha256(span['text'].encode()).hexdigest(), span['sha256'])

    def test_duplicate_text_with_different_owners_is_not_arbitrarily_bound(self):
        quote = 'I advise you to wait.'
        passage = 'Alice said, “'+quote+'”\n\nClara said, “'+quote+'”'
        self.assertEqual(check_relation(self.question, quote, passage)['status'], 'uncertain')


if __name__ == '__main__':
    unittest.main()

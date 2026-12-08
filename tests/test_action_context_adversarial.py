"""Independent adversarial action-slot checks, not semantic acceptance tests."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.evidence_relations import check_relation
from offline_kit.evidence_actions import check_action_context


def audit(question, text, quote=None):
    quote = text if quote is None else quote
    return check_action_context(question, quote, text, check_relation(question, quote, text))


class AdversarialActionContextTests(unittest.TestCase):
    def test_same_actor_wrong_destination(self):
        result = audit('Why did Alice return to Rome?', 'Alice returned to Paris because the roads were clear.')
        self.assertEqual(result['status'], 'mismatch')
        self.assertFalse(result['selection_eligible'])

    def test_same_actor_wrong_named_object(self):
        self.assertEqual(audit('Why did Alice visit Rome?', 'Alice visited Paris because her friend lived there.')['status'], 'mismatch')

    def test_opposed_order_same_event(self):
        self.assertEqual(audit('Why did Alice return to Rome before dinner?', 'Alice returned to Rome after dinner.')['status'], 'mismatch')

    def test_different_event_never_proves_order(self):
        self.assertEqual(audit('Why did Alice return to Rome before dinner?', 'Alice returned to Rome before sunrise.')['status'], 'uncertain')

    def test_missing_order_never_certifies_complete_request(self):
        self.assertEqual(audit('Why did Alice return to Rome before dinner?', 'Alice returned to Rome.')['status'], 'uncertain')

    def test_negation_does_not_become_positive_destination_mismatch(self):
        self.assertEqual(audit('Why did Alice return to Rome?', 'Alice did not return to Paris.')['status'], 'uncertain')

    def test_conditional_tail_remains_uncertain_and_retains_offsets(self):
        text = 'Alice returned to Rome unless the bridge was closed.'
        result = audit('Why did Alice return to Rome?', text)
        self.assertEqual(result['status'], 'uncertain')
        for qualifier in result['qualifiers']:
            self.assertEqual(text[qualifier['start']:qualifier['end']], qualifier['text'])

    def test_adjacent_correct_frame_cannot_rescue_wrong_sentence(self):
        text = 'Alice returned to Rome. Alice returned to Paris because she was tired.'
        result = audit('Why did Alice return to Rome?', text, 'Alice returned to Paris because she was tired.')
        self.assertEqual(result['status'], 'mismatch')

    def test_named_alias_overlap_is_not_contradiction(self):
        self.assertEqual(audit('Why did Alice visit York?', 'Alice visited New York.')['status'], 'uncertain')

    def test_compound_destination_remains_uncertain(self):
        self.assertEqual(audit('Why did Alice return to Rome?', 'Alice returned to Paris and then to Rome.')['status'], 'uncertain')

    def test_first_sentence_quote_cannot_borrow_later_time(self):
        text = 'Alice returned to Rome. Clara returned after dinner.'
        self.assertEqual(audit('Why did Alice return to Rome before dinner?', text, 'Alice returned to Rome.')['status'], 'uncertain')


if __name__ == '__main__': unittest.main()

import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.answer_requirements import plan_question,RequirementPlanError

class ActionQuestionPlanningTests(unittest.TestCase):
    def assertWhole(self,question):
        parts=plan_question(question)
        self.assertEqual(len(parts),1)
        self.assertEqual(parts[0]['label'],question.rstrip('?'))
        self.assertEqual(parts[0]['question'],question)
    def test_motion_alternatives_keep_subjects_destinations_and_occasion(self):
        for q in [
            'Did Lydia and her sisters plan to walk to Meryton or to Hunsford when Mr. Collins accompanied them?',
            'Did Rowan and his cousins intend to travel to York or to Bath when the coach arrived?',
            'Did Mira return to Paris or to London after the ceremony?',
            'Did the captain decide to sail to Boston or to Lisbon?',
        ]:self.assertWhole(q)
    def test_request_and_response_preserved_as_complete_event(self):
        for q in [
            'Did Darcy request Elizabeth’s hand for a dance when Sir William tried to persuade her, and did she accept?',
            'Did Rowan offer Mira a seat after the ceremony, and did she decline?',
            'Did the captain invite the pilots to dinner and did they accept the invitation?',
        ]:self.assertWhole(q)
    def test_extra_or_ambiguous_actions_still_clarify(self):
        for q in [
            'Did Mira walk to Paris or delete the records?',
            'Did Mira walk to Paris or to London and send a letter?',
            'Did Mira walk to Paris or to London when Rowan arrived and deleted the records?',
            'Did Rowan request a seat and send an invoice?',
            'Did Rowan request a seat and did she delete the records?',
            'Did Rowan request a seat and did she accept and pay?',
            'Did Rowan request a seat or a room and did she accept?',
        ]:
            with self.subTest(q=q),self.assertRaises(RequirementPlanError):plan_question(q)
    def test_independent_explicit_question_parts_still_split(self):
        self.assertEqual(len(plan_question('What did Rowan request and what did Mira accept?')),2)

if __name__=='__main__':unittest.main()

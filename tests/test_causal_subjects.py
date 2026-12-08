"""Advice reasons retain explicit queried speaker/recipient attribution."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.evidence_windows import advice_attribution, ranked_windows


class CausalSubjectTests(unittest.TestCase):
    def test_advice_relation_binds_both_actor_and_recipient(self):
        question = 'Why does Mrs. Rowan advise Felix not to cross the river?'
        self.assertTrue(advice_attribution(question, 'Mrs. Rowan’s caution to Felix was kindly given.'))
        self.assertTrue(advice_attribution(question, 'Mrs. Rowan had warned Felix before dinner.'))
        for text in [
            'Mr. Rowan’s caution to Felix was kindly given.',
            'Mrs. Rowan’s caution to Nora was kindly given.',
            'Felix had warned Mrs. Rowan before dinner.',
            'Mrs. Rowan mentioned Felix because the river had flooded.',
        ]:
            self.assertFalse(advice_attribution(question, text))

    def test_role_relation_stops_before_following_infinitive(self):
        question = 'Why did the captain warn the pilot to wait?'
        self.assertTrue(advice_attribution(question, 'The captain had warned the pilot about the tide.'))
        self.assertFalse(advice_attribution(question, 'The pilot had warned the captain about the tide.'))
        self.assertFalse(advice_attribution('Why did the pilot wait?', 'The captain had warned the pilot about the tide.'))

    def test_full_attributed_reason_beats_unrelated_named_because_clause(self):
        attribution = 'Mrs. Rowan’s caution to Felix was kindly given before the journey:'
        reason = ('“Do not cross the river because the bridge supports are damaged. '
                  'The boat is sound, but the landing stage is closed until repairs are complete.”')
        context = attribution + '\n\n' + reason
        distraction = 'Felix told Nora about Mr. Rowan because their ferry ticket had expired.'
        body = 'Distant scenery.\n\n' * 600 + distraction + '\n\n' + context
        result = ranked_windows(body, 'Why does Mrs. Rowan advise Felix not to cross the river?', len(context.encode()), 'story.txt', byte_limit=True)
        self.assertEqual(result[0], context)
        self.assertTrue(all(len(unit.encode()) <= len(context.encode()) for unit in result))
        self.assertIn('until repairs are complete', result[0])
        self.assertIn(result[0], body)

    def test_possessive_role_requires_its_own_direct_advice(self):
        question = "Why does Mira's supervisor advise her to reconsider the transfer?"
        self.assertTrue(advice_attribution(question, '“Mira,” said her supervisor, “Let me advise you to reconsider unless housing is secured.”'))
        self.assertTrue(advice_attribution(question, 'Mira’s supervisor replied, “I would advise you to wait until housing is secured.”'))
        for text in [
            '“Mira,” said her colleague, “Let me advise you to reconsider.”',
            'Her supervisor arrived. “Let me advise you to reconsider,” said the clerk.',
            '“Mira,” said her supervisor, “I will review the file.” “Let me advise you to wait,” said the clerk.',
            '“Mira,” said her supervisor, “Let me advise them to reconsider.”',
            '“Mira,” said her supervisor, “The application is complete.”\n\n“Let me advise you to reconsider.”',
        ]:
            self.assertFalse(advice_attribution(question, text))

    def test_possessive_role_reason_outranks_unrelated_names_and_because(self):
        question = "Why does Mira's supervisor advise her to reconsider joining Orion?"
        distraction = 'Mira considered joining Orion because the director knew her supervisor well.'
        reason = ('“Mira,” said her supervisor, “Let me advise you to reconsider. '
                  'You should not relocate unless housing is secure; otherwise the move risks hardship.”')
        body = 'Distant scenery.\n\n' * 600 + distraction + '\n\n' + ('Unrelated setting.\n\n' * 10) + reason
        result = ranked_windows(body, question, len(reason.encode()), 'story.txt', byte_limit=True)
        self.assertEqual(result[0], reason)
        self.assertIn('unless housing is secure', result[0])
        self.assertIn('otherwise', result[0])

    def test_insufficient_budget_cannot_clip_attribution_or_qualification(self):
        attribution = 'Dr. Vale’s advice to Morgan was clearly expressed:'
        reason = '“Wait because the pressure is too high. Resume only after the gauge returns below the limit.”'
        context = attribution + '\n\n' + reason
        body = 'Distant scenery.\n\n' * 600 + context
        result = ranked_windows(body, 'Why does Dr. Vale advise Morgan to wait?', len(context.encode()) - 1, 'story.txt', byte_limit=True)
        self.assertNotIn(context, result)
        self.assertFalse(any('pressure is too high' in unit and 'below the limit' not in unit for unit in result))


if __name__ == '__main__':
    unittest.main()

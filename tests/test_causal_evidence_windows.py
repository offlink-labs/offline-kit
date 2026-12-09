"""Causal retrieval hints retain exact bounded context; they do not prove answers."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.evidence_windows import causal_question, causal_terms, attributed_subject, ranked_windows


class CausalWindowTests(unittest.TestCase):
    def test_oversized_causal_paragraph_is_not_split_into_an_unqualified_reason(self):
        paragraph = ('The pilot delayed departure because of the maintenance schedule. '
                     + 'Routine checks were discussed. ' * 40
                     + 'However, the maintenance schedule was not the actual reason; poor visibility prevented departure.')
        self.assertGreater(len(paragraph.encode()), 1300)
        question = 'Why did the pilot delay departure?'
        for prefix in ('', 'Distant scenery.\n\n' * 600):
            for limit in (900, 1300):
                with self.subTest(long_document=bool(prefix), limit=limit):
                    self.assertEqual(ranked_windows(prefix+paragraph, question, limit, 'journal.md', byte_limit=True), [])

    def test_role_actors_prefer_their_account_to_advice_about_them(self):
        advice = 'The technician advised the harbor manager to close the gate because repairs could be cheaper.'
        account = 'The harbor manager explained, “I closed the gate because the tide threatened the workshop. Cost was not my reason.”'
        body = '# Maintenance\n\n' + advice + '\n\n' + 'Distant scenery.\n\n' * 600 + account
        result = ranked_windows(body, 'Why did the harbor manager close the gate?', 300, 'journal.md')
        self.assertEqual(result[0], account)

    def test_role_attribution_does_not_treat_other_speaker_advice_as_own(self):
        question = 'Why did the watch officer postpone departure?'
        self.assertTrue(attributed_subject(question, 'The watch officer explained the delay.'))
        self.assertTrue(attributed_subject(question, '“The tide is rising,” said the watch officer.'))
        self.assertFalse(attributed_subject(question, 'The captain advised the watch officer to postpone departure.'))
        self.assertFalse(attributed_subject(question, 'The watch officer assistant explained the delay.'))

    def test_three_turn_reply_keeps_both_named_participants(self):
        exchange = ('“We should leave,” said Mrs. Rowan.\n\n'
                    '“May I take the shortcut?” said Felix.\n\n'
                    '“Use the bridge because the ford is flooded; wait until the tide falls.”')
        body = 'Distant scenery.\n\n' * 600 + exchange
        result = ranked_windows(body, 'Why does Mrs. Rowan suggest that Felix use the bridge?', 300, 'story.txt', byte_limit=True)
        self.assertEqual(result[0], exchange)
        self.assertIn('wait until the tide falls', result[0])

    def test_own_attributed_explanation_precedes_another_speakers_advice(self):
        advice = '“Consider Felix and the position. He should accept the position,” said Nora.'
        explanation = '“I want steady work,” replied Felix. “Considering the hours, I accept this position.”'
        body = 'Distant scenery.\n\n' * 600 + advice + '\n\n' + ('Unrelated setting.\n\n' * 50) + explanation
        result = ranked_windows(body, 'Why does Felix consider the position acceptable?', 300, 'story.txt')
        self.assertIn(explanation, result[0]); self.assertNotIn(advice, result[0])

    def test_context_never_accumulates_more_than_four_paragraphs(self):
        body = 'Distant scenery.\n\n' * 600 + '\n\n'.join('Felix explains because the gate is shut.' for _ in range(8))
        result = ranked_windows(body, 'Why did Felix wait at the gate?', 1000, 'story.txt')
        self.assertTrue(all(len(value.split('\n\n')) <= 4 for value in result))

    def test_causal_inflection_and_speaker_cues_are_query_derived(self):
        self.assertEqual(causal_terms('considering'), causal_terms('consider'))
        self.assertTrue(attributed_subject('Why does Mrs. Rowan wait?', '“The tide is high,” said Mrs. Rowan.'))
        self.assertFalse(attributed_subject('Why does Felix wait?', '“Felix should wait,” said Nora.'))

    def test_reason_reply_keeps_following_attribution(self):
        scene = 'Nora asked Felix to take Mira across the river in his boat.'
        reason = '“The water is not deep enough to launch the boat,” he said to Mira.'
        attribution = 'Felix put down the oars. Nora and Mira returned to the road.'
        body = 'Distant scenery.\n\n' * 600 + scene + '\n\n' + reason + '\n\n' + attribution
        result = ranked_windows(body, 'Why did Felix refuse to take Mira when Nora asked?', 220, 'story.txt', byte_limit=True)
        self.assertIn(reason, result[0]); self.assertIn('Felix', result[0])
        self.assertTrue(any(reason in value and attribution in value for value in result))
        self.assertIn(result[0], body)
        self.assertTrue(all(len(value.encode()) <= 220 for value in result))

    def test_unrelated_causal_language_does_not_replace_named_evidence(self):
        scene = 'Nora asked Felix to open the hatch.'
        answer = 'Felix kept the hatch shut because the chamber was flooded.'
        distractor = 'Owen waited because the weather was cold. It was not warm enough to sail.'
        body = 'Distant scenery.\n\n' * 600 + distractor + '\n\n' + scene + '\n\n' + answer
        result = ranked_windows(body, 'Why did Felix keep the hatch shut when Nora asked?', 200, 'story.txt')
        self.assertIn(answer, result[0]); self.assertNotIn(distractor, result[0])

    def test_section_boundary_is_not_combined_for_reason_ranking(self):
        reason = 'The pilot waited because visibility was poor.'
        body = 'Distant scenery.\n\n' * 600 + reason + '\n\n# Another journey\n\nThe pilot arrived.'
        windows = ranked_windows(body, 'Why did the pilot wait?', 200, 'story.md')
        self.assertFalse(any(reason in w and '# Another journey' in w for w in windows))

    def test_noncause_query_does_not_get_adjacent_prose_candidates(self):
        first = 'Nora opened the station.'; second = 'Felix owned a red boat.'
        body = 'Distant scenery.\n\n' * 600 + first + '\n\n' + second
        windows = ranked_windows(body, 'What color boat did Felix own?', 200, 'story.txt')
        self.assertEqual(windows[0], second)
        self.assertNotIn(first + '\n\n' + second, windows)

    def test_short_sources_preserve_existing_candidate_boundaries(self):
        body = 'Nora asked Felix to launch.\n\nThe boat stayed ashore because its hull leaked.'
        windows = ranked_windows(body, 'Why did Nora and Felix stay ashore?', 200, 'story.txt')
        self.assertNotIn(body, windows)

    def test_reason_intent_is_explicit(self):
        for question in ('Why did it stop?', 'What reason is given?', 'What is the cause of the stoppage?', 'Which purpose is stated?'):
            self.assertTrue(causal_question(question))
        self.assertFalse(causal_question('What pressure is stated?'))


if __name__ == '__main__':
    unittest.main()

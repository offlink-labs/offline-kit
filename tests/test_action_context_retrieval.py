"""Generic exact-context retrieval regressions; invented sources, no inference."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.evidence_windows import ranked_windows

class ActionContextRetrievalTests(unittest.TestCase):
    def test_attribution_before_paragraph_quote_stays_with_answer(self):
        intro = 'The host offered Mira a place on the boat. She stepped back and said to the host,--'
        reply = '“Indeed, I have no intention of sailing today. Please do not suppose that I came here to find a boat.”'
        scene = intro + '\n\n' + reply
        body = 'Quiet scenery.\n\n' * 500 + scene
        q = 'What did Mira say her intention was when the host offered her a place on the boat?'
        windows = ranked_windows(body, q, 350, 'story.txt', byte_limit=True)
        self.assertEqual(windows[0], scene)
        self.assertTrue(all(w in body and len(w.encode()) <= 350 for w in windows))

    def test_no_speech_context_across_heading_or_over_budget(self):
        intro = 'Mira turned and replied:'
        reply = '“I have no intention of sailing today.”'
        padding = 'Quiet scenery.\n\n' * 500
        self.assertNotIn(intro + '\n\n' + reply,
                         ranked_windows(padding + intro + '\n\n' + reply, 'What did Mira say?', 40, 'story.txt'))
        separated = padding + intro + '\n\n# Next day\n\n' + reply
        self.assertFalse(any(intro in w and reply in w for w in ranked_windows(separated, 'What did Mira say?', 350, 'story.txt')))

    def test_quoted_dialogue_without_introduction_does_not_borrow_neighbor(self):
        first = 'Mira watched a boat near the gate.'
        reply = '“I have no intention of sailing today.”'
        body = 'Quiet scenery.\n\n' * 500 + first + '\n\n' + reply
        self.assertNotIn(first + '\n\n' + reply, ranked_windows(body, 'What did Mira say about the boat?', 350, 'story.txt'))

    def test_queried_speech_role_outranks_shared_place_and_character(self):
        unrelated = 'The story about Mira and the station family was exactly what the visitor told them.'
        target = ('Before the visit, Mira asked the station keeper whether the family had returned. '
                  'The answer was no, so she agreed to visit the station the next morning.')
        body = 'Quiet scenery.\n\n' * 500 + unrelated + '\n\n' + target
        q = 'What did the station keeper tell Mira about the family before she agreed to visit the station?'
        self.assertEqual(ranked_windows(body, q, 350, 'story.txt')[0], target)

    def test_same_people_and_place_because_cue_cannot_replace_requested_walk(self):
        q = 'Why did Mira ask Owen to accompany her students on their walk to Harbor?'
        target = ('The students planned a walk to Harbor. Owen was to attend them at Mira’s request, '
                  'so she could have the workshop to herself. Owen had followed her after breakfast '
                  'and talked continually about his possessions. The interruption disturbed her concentration. '
                  'She normally expected quiet in that room and had prepared several delicate instruments '
                  'for inspection before noon. Mira invited Owen to join her students on their walk; '
                  'he closed his book and gladly went.')
        decoy = 'Mira heard their news in Harbor with pleasure because the wedding delighted the neighborhood.'
        body = 'Distant scenery.\n\n' * 600 + decoy + '\n\n' + target
        result = ranked_windows(body, q, 550, 'story.txt')
        self.assertEqual(result[0], target)
        self.assertTrue(all(value in body for value in result))

    def test_negative_adequacy_refusal_cue_survives_pronominal_action(self):
        q='Why does Ronan refuse to dance with Mira when Owen suggests her?'
        target=('Owen pointed to Mira and urged Ronan to choose her. '
                '“She is tolerable; but not graceful enough to tempt me. '
                'I am in no humour to give consequence to young ladies who are slighted by other men.”')
        decoy=('Mira smiled when Ronan wondered whether she wished to dance. '
               'She would not gratify him because she enjoyed refusing requests. His manner suggests impatience.')
        body='Distant scenery.\n\n'*600+decoy+'\n\n'+target
        self.assertEqual(ranked_windows(body,q,250,'story.txt')[0],target)

    def test_named_activity_outranks_different_occasion_dialogue(self):
        question = 'Why did Mira decline to join the party at chess?'
        decoy = 'Mira replied that the party should succeed because the marriage plan was sensible.'
        target = 'The group was playing at chess. Mira declined to join the party, suspecting they played for high stakes, and sat by the window.'
        body = 'Distant scenery.\n\n' * 600 + decoy + '\n\n' + target
        self.assertEqual(ranked_windows(body, question, 180, 'story.txt')[0], target)

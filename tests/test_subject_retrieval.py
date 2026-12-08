"""Invented prose and user-only follow-ups; no model or library writes."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.evidence_windows import ranked_windows, retrieval_terms
from offline_kit.conversation import ConversationContext, resolve_question


class SubjectRetrievalTests(unittest.TestCase):
    def test_examined_event_precedes_another_action_for_same_people(self):
        other = 'The nurse advised Mira to move to another room after lunch.'
        target = 'The nurse examined Mira and advised her to rest in bed until morning.'
        body = 'Scenery.\n\n' * 800 + other + '\n\n' + target
        windows = ranked_windows(body, 'What did the nurse advise Mira to do after examining her?', 200, 'story.txt')
        self.assertEqual(windows[0], target)
        self.assertIn(windows[0], body)

    def test_recommendation_inflection_is_only_a_ranking_hint(self):
        self.assertEqual(retrieval_terms('recommend'), retrieval_terms('recommended'))
        self.assertEqual(retrieval_terms('examine'), retrieval_terms('examining examined'))
        self.assertEqual(retrieval_terms('advise'), retrieval_terms('advised advising'))

    def test_quoted_pronoun_reply_keeps_narrator_attribution(self):
        narrator = 'Mira celebrated while Nora remained near the door, complaining about her exclusion.'
        reply = '“I should have been asked as well as Mira,” said she, “although I am not a close friend.”'
        body = 'Scenery.\n\n' * 800 + narrator + '\n\n' + reply
        windows = ranked_windows(body, 'What did Nora say about not being asked?', 300, 'story.txt')
        self.assertIn(narrator + '\n\n' + reply, windows)
        self.assertTrue(all(w in body and len(w) <= 300 for w in windows))
        self.assertNotIn(narrator + '\n\n' + reply,
                         ranked_windows(body, 'What did Nora say?', 100, 'story.txt'))

    def test_quoted_reply_cannot_borrow_a_section_heading_as_speaker(self):
        body = 'Scenery.\n\n' * 800 + '# Nora\n\n“Please ask me,” said she.'
        self.assertFalse(any('# Nora\n\n' in w for w in ranked_windows(body, 'What did Nora say?', 300, 'story.md')))

    def test_bare_what_does_anchor_replaces_only_subject_and_new_condition(self):
        context = ConversationContext(anchor='What does a Filter return when there is only one result?')
        self.assertEqual(resolve_question('What does it return when there are multiple results?', context),
                         ('What does a Filter return when there are multiple results?', None, None))
        ambiguous = ConversationContext(anchor='What does Alpha and Beta return?')
        self.assertIsNotNone(resolve_question('What does it return?', ambiguous)[2])

    def test_pdf_inflected_purpose_precedes_long_generic_introduction(self):
        from offline_kit.evidence_catalog import selection_request
        intro = ('The emergency checklist describes preparation for emergencies. '
                 'Households should think carefully about supplies and preparedness. ') * 5
        target = 'Adhesive tape and protective panels for shelter-in-place.'
        text = '[page 1]\n' + intro + '\n\n' + target + '\n'
        question = 'What does this emergency checklist recommend for sheltering in place?'
        rag = {'max_num_ctx': 2048, 'max_tokens': 256, 'default_model': 'fixture'}
        request, catalog = selection_request({'label': question}, {'excerpt': text, 'path': 'guide.pdf'}, None, rag)
        self.assertEqual(catalog['s1'], target)
        self.assertLessEqual(len(request['prompt'].encode()) + 256 + rag['max_tokens'], rag['max_num_ctx'])
        self.assertTrue(all(value in text for value in catalog.values()))

    def test_markdown_training_example_precedes_unrelated_trains_example(self):
        target = ('The notebook provides a full demo of training a two-layer neural network classifier. '
                  'This is achieved by initializing a neural net, implementing a classification loss '
                  'and using Momentum for optimization.')
        other = ('For a more advanced example, another package trains and samples from a transformer. '
                 'It builds on a better engine and is the complete algorithm in one file.')
        question = 'Which learning algorithm updates weights in the example neural-net training?'
        self.assertEqual(ranked_windows(target + '\n\n' + other, question, 1000, 'readme.md')[0], target)

"""PDF headings are context, not substitute factual support. No model calls."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.evidence_catalog import selection_request

RAG = {'max_num_ctx':2048, 'max_tokens':256, 'default_model':'fixture'}

class PdfHeadingCandidateTests(unittest.TestCase):
    def catalog(self, text, question, path='guide.pdf'):
        return selection_request({'label':question}, {'path':path,'excerpt':text}, None, RAG)[1]

    def test_wrapped_heading_cannot_replace_requested_supplies(self):
        heading = 'Recommended supplies to include\nin a travel kit:'
        text = heading + '\nPet food and drinking water.\nWarm clothing.\n'
        values = list(self.catalog(text, 'What supplies are recommended for a pet?').values())
        self.assertNotIn(heading, values)
        self.assertTrue(any('Pet food and drinking water.' in v for v in values))

    def test_short_source_fallback_cannot_reintroduce_only_heading(self):
        text = 'Recommended pet supplies:'
        self.assertEqual(self.catalog(text, 'What pet supplies are recommended?'), {})

    def test_explicit_heading_and_title_questions_remain_supported(self):
        heading = 'Recommended pet supplies:'
        for question in ['What is the heading?', 'Which heading introduces pet supplies?',
                         'What does the heading say?', 'What is the section title?']:
            with self.subTest(question=question):
                self.assertIn(heading, self.catalog(heading, question).values())

    def test_heading_attached_to_item_and_condition_is_retained(self):
        text = 'Optional equipment:\nWarm cover for each traveler\nif the weather is cold.\n'
        values = list(self.catalog(text, 'What warm cover is recommended and under what condition?').values())
        self.assertTrue(any('Warm cover' in v and 'if the weather is cold.' in v for v in values))
        self.assertTrue(any('Optional equipment:' in v and 'Warm cover' in v for v in values))

    def test_non_pdf_colon_source_is_unchanged(self):
        text = 'Recommended pet supplies:'
        self.assertIn(text, self.catalog(text, 'What pet supplies?', 'notes.txt').values())

    def test_complete_table_page_is_not_mistaken_for_heading(self):
        text = '[page 1]\nTable 1\nName | Rate\nNorth | 4\nNotes:'
        self.assertIn(text, self.catalog(text, 'What rate applies to North?').values())

    def test_sentence_context_ending_in_a_heading_remains_eligible(self):
        text = 'Use two bolts.\nSafety:'
        self.assertIn(text, self.catalog(text, 'How many bolts should be used?').values())

    def test_qualified_context_ending_in_colon_is_not_only_a_heading(self):
        text = 'Use two bolts; tighten each before the safety check:'
        self.assertIn(text, self.catalog(text, 'How many bolts should be used?').values())

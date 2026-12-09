import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.pdf_list_evidence import complete_list_candidates


class PDFListEvidenceTests(unittest.TestCase):
    section = 'Additional Items for an Emergency Kit:\nSealed ration packs\nSpare thermal wraps\nSmall cups\nNote: optional additions only.'

    def test_unmatched_paraphrase_offers_complete_qualified_list(self):
        text = '[page 1]\nChecklist\n'+self.section+'\n\n[page 2]\nOther material.'
        self.assertEqual(complete_list_candidates(text, 'Which supplies does the emergency checklist list for a visitor?', 1000, 'check.pdf'), [self.section])

    def test_discriminating_item_match_preserves_existing_ranking(self):
        self.assertEqual(complete_list_candidates(self.section, 'What does the checklist recommend for thermal protection?', 1000, 'check.pdf'), [])

    def test_cannot_trim_qualification_to_fit(self):
        self.assertEqual(complete_list_candidates(self.section, 'What does the checklist list for visitors?', len(self.section)-1, 'check.pdf'), [])

    def test_note_after_blank_line_remains_attached(self):
        text = self.section.replace('\nNote:', '\n\nNote:')
        self.assertEqual(complete_list_candidates(text, 'What does the checklist list for visitors?', 1000, 'check.pdf'), [text])

    def test_later_same_page_section_is_not_silently_dropped(self):
        text = self.section+'\n\nImportant limitation:\nDo not use in wet conditions.'
        self.assertEqual(complete_list_candidates(text, 'What does the checklist list for visitors?', 1000, 'check.pdf'), [text])

    def test_wrapped_heading_keeps_original_context(self):
        text = 'Recommended Items to Include in\na Portable Kit:\nSpare clips\nDry wraps'
        self.assertEqual(complete_list_candidates(text, 'What does the checklist list for travellers?', 1000, 'check.pdf'), [text])

    def test_no_trigger_for_general_question_or_nonpdf(self):
        self.assertEqual(complete_list_candidates(self.section, 'What equipment helps a visitor?', 1000, 'check.pdf'), [])
        self.assertEqual(complete_list_candidates(self.section, 'What does the checklist list for visitors?', 1000, 'check.txt'), [])

    def test_utf8_budget_counts_bytes(self):
        text = 'Additional items:\nCafé wraps\nSpare seals'
        self.assertEqual(complete_list_candidates(text, 'What does the checklist list for visitors?', len(text), 'check.pdf'), [])

    def test_match_in_another_list_suppresses_fallback(self):
        text = self.section+'\n\n[page 2]\nRequired supplies:\nWater bottles\nTorch for visitors'
        self.assertEqual(complete_list_candidates(text, 'What does the checklist list for visitors?', 1000, 'check.pdf'), [])

    def test_generic_heading_only_query_does_not_trigger(self):
        self.assertEqual(complete_list_candidates(self.section, 'What items does the emergency kit checklist list?', 1000, 'check.pdf'), [])


if __name__ == '__main__':
    unittest.main()

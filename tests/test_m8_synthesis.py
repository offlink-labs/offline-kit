import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai


def source(body, path='knowledge/checklist.pdf'):
    return (path,body,None,None,'CC0',0,'indexed',None,None)


class SynthesisEvidenceTests(unittest.TestCase):
    def test_pdf_continuation_after_noun_keeps_complete_item(self):
        row=source('[page 2]\nMasks to filter dusty air and plastic\nsheets to cover equipment\nRadio and batteries\n')
        text,citation=ai.matching_excerpt(row,'masks',1000)
        self.assertEqual(text,'Masks to filter dusty air and plastic\nsheets to cover equipment')
        self.assertIn('page 2',citation)

    def test_pdf_query_on_continuation_includes_item_start(self):
        row=source('[page 2]\nMasks to filter dusty air and plastic\nsheets to cover equipment\nRadio and batteries\n')
        text,_=ai.matching_excerpt(row,'sheets equipment',1000)
        self.assertTrue(text.startswith('Masks'))
        self.assertNotIn('Radio',text)

    def test_pdf_continuations_do_not_cross_blank_lines_pages_or_bullets(self):
        for ending in ['\n\nnew separate item','\n[page 3]\nnew separate item','\n• new separate item']:
            with self.subTest(ending=ending):
                text,_=ai.matching_excerpt(source('[page 2]\nMask supplies'+ending),'mask supplies',1000)
                self.assertEqual(text,'Mask supplies')

    def test_pdf_oversized_item_is_refused_instead_of_cut_mid_instruction(self):
        row=source('[page 2]\nMasks to filter dusty air and plastic\nsheets ' + 'continuation '*20)
        self.assertIsNone(ai.matching_excerpt(row,'masks',80))

    def test_pdf_exact_budget_does_not_lose_last_character_to_newline(self):
        text='Masks and spare filters'
        excerpt,_=ai.matching_excerpt(source('[page 2]\n'+text+'\n'),'masks',len(text))
        self.assertEqual(excerpt,text)

    def test_pdf_preserves_optional_heading_without_other_items(self):
        row=source('[page 2]\nAdditional items to consider:\nRadios and blankets\nMasks to filter dusty air and plastic\nsheets to cover equipment\n')
        text,_=ai.matching_excerpt(row,'masks',1000)
        self.assertTrue(text.startswith('Additional items to consider:\n\nMasks'))
        self.assertNotIn('Radios',text)
        self.assertIsNone(ai.matching_excerpt(row,'masks',75))

    def test_pdf_heading_does_not_leak_from_previous_page(self):
        row=source('[page 1]\nRequired items:\nRadios\n[page 2]\nMasks and filters\n')
        text,_=ai.matching_excerpt(row,'masks',1000)
        self.assertEqual(text,'Masks and filters')

    def test_dialogue_retains_preceding_turns_without_invented_speaker_labels(self):
        body='“The beacon is green,” said Orin.\n\nMira shook her head.\n\n“The beacon is violet,” Mira replied.\n\nThe clock rang.'
        text,_=ai.matching_excerpt(source(body,'knowledge/story.txt'),'What does Mira say about the beacon?',1000)
        self.assertIn('said Orin',text)
        self.assertIn('Mira replied',text)
        self.assertNotIn('Speaker:',text)


if __name__ == '__main__':unittest.main()

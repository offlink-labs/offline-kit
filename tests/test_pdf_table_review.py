"""Independent regression checks for bounded named-table PDF preservation."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.evidence_windows import blocks, ranked_windows
from offline_kit.evidence_catalog import selection_request


class PDFTableReviewTests(unittest.TestCase):
    def test_oversized_selector_cannot_drop_final_qualification(self):
        table = '[page 2]\nTable 4B: Annual rates\n2023 | 2025\nNorth | 2 | 8\n' + 'Context detail. '*180 + '\nNote: excludes closed sites.'
        request, catalog = selection_request({'label': 'What rates apply at North?'},
            {'path': 'study.pdf', 'excerpt': table}, 'test', {'max_num_ctx': 2048, 'max_tokens': 256, 'default_model': 'test'})
        self.assertIsNone(request)
        self.assertEqual(catalog, {})

    def test_utf8_budget_applies_to_complete_table(self):
        table = '[page 1]\nTable 3\nYear\nAnnual rate\n' + 'é'*50
        self.assertEqual(ranked_windows(table, 'Annual rate', len(table), 'study.pdf', byte_limit=True), [])
        self.assertEqual(ranked_windows(table, 'Annual rate', len(table.encode()), 'study.pdf', byte_limit=True), [table])

    def test_inline_reference_does_not_capture_unrelated_page(self):
        page = '[page 1]\nSee Table 2 for details.\n\nSeparate instructions:\nCheck seal\nReplace washer'
        units = blocks(page, 'study.pdf')
        self.assertNotEqual(units, [page])
        self.assertIn('Separate instructions:\nCheck seal', units)

    def test_adjacent_table_pages_keep_distinct_headers(self):
        first = '[page 1]\nTable 1\n2020 rate\nNorth 2%\nNote: annual.'
        second = '[page 2]\nTable 2A\n2025 count\nNorth 7\nNote: monthly.'
        self.assertEqual(blocks(first+'\n\n'+second, 'study.pdf'), [first, second])


if __name__ == '__main__':
    unittest.main()

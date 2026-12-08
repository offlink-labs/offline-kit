"""PDF evidence preserves row/column identity and qualifications within budgets."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.evidence_windows import blocks,ranked_windows
from offline_kit.evidence_catalog import selection_request

class PDFTableEvidenceTests(unittest.TestCase):
    table='[page 4]\nTable 7\nRecorded failure rates\n2021 rate\n2025 rate\nChange (percentage points)\nNorth site\n2% 5% +3 pp\nSouth site\n6% 7% +1 pp\nNote: sampled equipment only.'
    def test_table_page_keeps_headers_rows_and_note(self):
        text='[page 3]\nOrdinary introduction.\n\n'+self.table+'\n\n[page 5]\nNext chapter.'
        result=ranked_windows(text,'North failure rates',900,'report.pdf')[0]
        self.assertEqual(result,self.table)
        self.assertNotIn('Next chapter',result)
    def test_oversized_table_never_offers_bare_row(self):
        self.assertEqual(ranked_windows(self.table,'North rate',70,'report.pdf'),[])
    def test_supplied_gold_table_is_also_indivisible(self):
        text=self.table.split('\n',1)[1]
        self.assertEqual(blocks(text,'report.pdf'),[text])
    def test_span_selector_keeps_whole_table(self):
        rag={'max_num_ctx':2048,'max_tokens':256,'default_model':'test'}
        _,catalog=selection_request({'label':'What rates apply at North site?'},{'excerpt':self.table,'path':'report.pdf'},'test',rag)
        self.assertEqual(list(catalog.values()),[self.table])
    def test_caption_with_title_keeps_qualifications(self):
        text='Table 8: Service levels\nTier\nLimit\nBasic\n4\nNote: dry operation only.'
        self.assertEqual(blocks(text,'report.pdf'),[text])
    def test_ordinary_pdf_list_stays_separate(self):
        text='[page 1]\nOptional supplies:\nWarm clothing\nfor cold weather\nWater bottles\n[page 2]\nMaintenance supplies:\nSpare washers'
        result=blocks(text,'report.pdf')
        self.assertIn('Optional supplies:\nWarm clothing\nfor cold weather',result)
        self.assertIn('Maintenance supplies:\nSpare washers',result)
        self.assertTrue(all('Warm clothing' not in x or 'Spare washers' not in x for x in result))

if __name__=='__main__':unittest.main()

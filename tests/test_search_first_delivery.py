"""First search delivery: ranking, scope, bounded escaped highlight segments."""
import json
from pathlib import Path
import sys
import unittest
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/'src')]
from scripts.benchmark_search import catalog
from offline_kit.search_results import search_results, highlighted_preview


class SearchDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.con,self.cases=catalog()
        self.addCleanup(self.con.close)

    def search(self,q,**kwargs):
        options=dict(q=q,category='',source='',kind='',readiness='',sort='relevance',offset=0,limit=100,
                     enrich=lambda x:{**x,'readiness':'Ready offline'},registered=[],music=None,fields=[],select='*')
        options.update(kwargs)
        return search_results(self.con,**options)

    def test_development_ranking_controls_and_scopes(self):
        for c in self.cases:
            if c['split']!='development':continue
            with self.subTest(case=c['id']):
                rows=self.search(c['q'],source=c.get('source',''))['items']
                if c['target'] is None:self.assertEqual(rows,[])
                else:self.assertEqual(rows[0]['id'],c['target'])

    def test_paging_equals_full_order_and_title_sort_stays_explicit(self):
        all_rows=self.search('amber procedure')['items'];paged=[];offset=0
        for _ in range(100):
            result=self.search('amber procedure',offset=offset,limit=2);paged.extend(result['items'])
            if result['next_offset'] is None:break
            self.assertGreater(result['next_offset'],offset);offset=result['next_offset']
        self.assertEqual([x['id'] for x in all_rows],[x['id'] for x in paged])
        titles=[x['name'] for x in self.search('amber procedure',sort='title')['items']]
        self.assertEqual(titles,sorted(titles,key=str.lower))

    def test_fts_marks_unicode_text_without_interpreting_html(self):
        body='Café lantern <img src=x onerror=alert(1)> & <mark>literal</mark>. Do not replace the old copy.'
        self.con.execute("INSERT INTO files VALUES(999,'knowledge/safe.txt','Safe',?,'knowledge','local','indexed',NULL)",(body,))
        self.con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(999,'Safe','knowledge/safe.txt',?)",(body,))
        result=highlighted_preview(self.con,'"cafe" OR "lantern"',999)
        self.assertEqual(result['excerpt'],body)
        self.assertEqual(''.join(x['text'] for x in result['excerpt_parts']),body)
        self.assertEqual([x['text'] for x in result['excerpt_parts'] if x['match']],['Café','lantern'])
        self.assertIn('Do not replace', ''.join(x['text'] for x in result['passage_parts']))

    def test_long_single_token_and_metadata_only_are_bounded(self):
        body='needle '+ 'z'*10000
        self.con.execute("INSERT INTO files VALUES(999,'knowledge/large.txt','Large',?,'knowledge','local','indexed',NULL)",(body,))
        self.con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(999,'Large','knowledge/large.txt',?)",(body,))
        item=self.search('needle')['items'][0]
        self.assertLessEqual(len(item['excerpt']),503)
        self.assertLessEqual(sum(len(x['text']) for x in item['passage_parts']),1603)
        self.con.execute("UPDATE files SET parse_status='metadata_only' WHERE id=999")
        item=self.search('needle')['items'][0]
        self.assertEqual(item['excerpt'],'')
        self.assertNotIn('passage_parts',item)

    def test_uninstalled_app_matches_remain_metadata(self):
        app={'id':'app:lantern','name':'Lantern','path':None,'categories':['Tools'],'source_id':'local','readiness':'App needed'}
        result=self.search('Lantern',registered=[app])
        self.assertEqual(result['items'][0]['id'],'app:lantern')
        self.assertNotIn('passage_parts',result['items'][0])
        self.assertFalse(any(x['id']=='app:lantern' for x in self.search('Lantern',registered=[app],source='other')['items']))

    def test_quoted_phrase_preview_prefers_phrase_over_scattered_terms(self):
        body = ('good ' * 40) + ('fortune ' * 40) + ('context ' * 80) + 'A good fortune arrived today.'
        self.con.execute("INSERT INTO files VALUES(999,'knowledge/phrase.txt','Phrase',?,'knowledge','local','indexed',NULL)",(body,))
        self.con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(999,'Phrase','knowledge/phrase.txt',?)",(body,))
        item = self.search('"good fortune"')['items'][0]
        self.assertIn('good fortune', item['excerpt'])
        self.assertIn('good fortune', [p['text'] for p in item['passage_parts'] if p['match']])
        # Phrase absence keeps the existing permissive word-match behavior.
        item = self.search('"fortune good"')['items'][0]
        self.assertTrue(any(p['match'] for p in item['excerpt_parts']))


if __name__=='__main__':unittest.main()

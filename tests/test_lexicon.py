import hashlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import ai
import lexicon


def fixture(directory):
    records=[(['widget','gadget'],[('@',1)],'a small tool'),
             (['tool'],[('~',0),('~',2),('~',3)],'an implement'),
             (['spanner'],[('@',1)],'a gadget that grips objects'),
             (['hammer'],[('@',1)],'a device for pounding')]
    def line(i, offsets):
        words,links,gloss=records[i]
        return (f'{offsets[i]:08d} 06 n {len(words):02x} '+ ' '.join(w+' 0' for w in words)+f' {len(links):03d} '+ ' '.join(f'{s} {offsets[t]:08d} n 0000' for s,t in links)+' | '+gloss+'\n').encode()
    offsets=[];pos=0
    for i in range(len(records)):
        offsets.append(pos);pos+=len(line(i,[0]*len(records)))
    (directory/'data.noun').write_bytes(b''.join(line(i,offsets) for i in range(len(records))))
    (directory/'index.noun').write_text(''.join(f'{word} n 1 0 1 1 {offsets[i]:08d}\n' for word,i in sorted((word,i) for i,r in enumerate(records) for word in r[0])))
    return {name:(hashlib.sha256((directory/name).read_bytes()).hexdigest(),(directory/name).stat().st_size) for name in ['index.noun','data.noun']}


class LexiconTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name).resolve()
        self.directory=self.root/'models/lexical/wordnet-3.0';self.directory.mkdir(parents=True)
        self.pins=mock.patch.object(lexicon,'FILES',fixture(self.directory));self.pins.start()
        self.state=(ai.ROOT,ai.DB,ai._LEXICON_MODULE)
        ai.ROOT=self.root;ai.DB=self.root/'catalog.sqlite';ai._LEXICON_MODULE=lexicon
        self.config={'rag':{'max_source_age_days':365,'max_context_chars':1000,'max_context_chunks':4}}
        with sqlite3.connect(ai.DB) as c:
            c.executescript('CREATE TABLE files(id INTEGER PRIMARY KEY,path,body,source_url,source_version,license,indexed_at,parse_status,duplicate_of,source_verified_at,source_published_at); CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);')

    def tearDown(self):
        ai.ROOT,ai.DB,ai._LEXICON_MODULE=self.state;self.pins.stop();self.tmp.cleanup()

    def add(self,body,path='knowledge/example.html',age=0):
        with sqlite3.connect(ai.DB) as c:
            cur=c.execute('INSERT INTO files(path,body,indexed_at,parse_status) VALUES(?,?,?,?)',(path,body,time.time()-age,'indexed'))
            c.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(cur.lastrowid,'fixture',path,body))

    def test_synonyms_and_defined_siblings_but_not_all_siblings(self):
        related=lexicon.alternatives(self.directory,['widget'])['widget']
        self.assertEqual(set(related),{'gadget','spanner'})
        self.assertEqual(related['spanner']['relation'],'defined-related-term')

    def test_unknown_lemma_never_gets_arbitrary_alternatives(self):
        self.assertEqual(lexicon.alternatives(self.directory,['quasar']),{'quasar':{}})

    def test_missing_corrupt_and_symlinked_dictionary_fail_closed(self):
        p=self.directory/'data.noun';original=p.read_bytes()
        p.write_bytes(original.replace(b'gadget',b'qadget'))
        self.assertEqual(lexicon.alternatives(self.directory,['widget']),{})
        p.unlink();self.assertEqual(lexicon.alternatives(self.directory,['widget']),{})
        outside=self.root/'outside';outside.write_bytes(original);p.symlink_to(outside)
        self.assertEqual(lexicon.alternatives(self.directory,['widget']),{})

    def test_bounded_parser_rejects_bad_counts_and_offsets(self):
        with self.assertRaises((ValueError,IndexError)):lexicon.parse_synset(b'00000000 06 n ff broken | gloss')
        with lexicon.NounLexicon(self.directory) as reader:
            with self.assertRaises(ValueError):reader.synset(999999)
            self.assertEqual(reader.offsets('word OR injection'),())

    def test_fallback_preserves_literal_anchor_and_auditable_match(self):
        self.add('Spanners for apprentices.','knowledge/manual.pdf')
        rows=ai.fts_retrieve('widget apprentices',self.config)
        p=ai.context_passages(rows,'widget apprentices',1000)[0]
        self.assertEqual(p['excerpt'],'Spanners for apprentices.')
        self.assertEqual(p['lexical_match']['term'],'widget')
        self.assertFalse(ai.fts_retrieve('widget astronauts',self.config))
        self.assertFalse(ai.fts_retrieve('widget apprentices quasar',self.config))

    def test_negative_current_and_identifier_queries_do_not_expand(self):
        self.add('Spanners for apprentices without defects today v2.')
        for question in ['widget apprentices without defects','widget apprentices today','widget apprentices v2','widget.apprentices']:
            with self.subTest(question=question):self.assertFalse(ai.fts_retrieve(question,self.config))

    def test_paragraph_and_page_constraints_survive_fallback(self):
        self.add('Spanners are durable.\n\nApprentices need rest.')
        self.add('[page 1] Spanners\n[page 2] Apprentices','knowledge/manual.pdf')
        self.assertFalse(ai.fts_retrieve('widget apprentices',self.config))

    def test_pdf_fallback_keeps_wrapped_item_with_literal_anchor(self):
        self.add('[page 2]\nSpanners and spare parts for\napprentices\nRadios and batteries\n','knowledge/manual.pdf')
        rows=ai.fts_retrieve('widget apprentices',self.config)
        passage=ai.context_passages(rows,'widget apprentices',1000)[0]
        self.assertEqual(passage['excerpt'],'Spanners and spare parts for\napprentices')
        self.assertIn('page 2',passage['citation'])

    def test_stale_sources_and_literal_success_do_not_broaden(self):
        self.add('Spanners for apprentices.',age=400*86400)
        self.assertFalse(ai.fts_retrieve('widget apprentices',self.config))
        self.add('Widgets for apprentices.','knowledge/literal.html')
        rows=ai.fts_retrieve('widget apprentices',self.config)
        self.assertIn('source_sha256', rows[0][9])
        self.assertEqual(rows[0][0],'knowledge/literal.html')


if __name__=='__main__':unittest.main()

"""Paraphrase retrieval controls use invented sources, never acceptance answers."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai


class ParaphraseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = ai.DB
        ai.DB = Path(self.tmp.name) / 'catalog.sqlite'
        self.config = json.loads(ai.CONFIG.read_text())
        with sqlite3.connect(ai.DB) as con:
            con.executescript('CREATE TABLE files(id INTEGER PRIMARY KEY,path,body,source_url,source_version,license,indexed_at,parse_status,duplicate_of,source_verified_at,source_published_at); CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);')

    def tearDown(self):
        ai.DB = self.old_db
        self.tmp.cleanup()

    def add(self, body, path='knowledge/fixture.txt'):
        with sqlite3.connect(ai.DB) as con:
            cur = con.execute('INSERT INTO files(path,body,license,indexed_at,parse_status) VALUES(?,?,?,?,?)', (path,body,'CC0',time.time(),'indexed'))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(cur.lastrowid,'fixture',path,body))

    def contexts(self, question):
        return ai.context_passages(ai.fts_retrieve(question,self.config),question,self.config['rag']['max_context_chars'])

    def test_identity_question_and_irregular_verb(self):
        self.add('The young musician has taken Willow Cottage.\n\nHer name is Mira Vale.')
        results=self.contexts('What is the name of the young musician who takes Willow Cottage?')
        self.assertTrue(results)
        self.assertIn('Mira Vale',results[0]['excerpt'])

    def test_metadata_lookup_preserves_named_work_constraints(self):
        self.add('Title: Orchard Almanac\nAuthor: Mira Vale\nPublisher: North House')
        self.add('Orin is the principal author of the software.', 'knowledge/license.html')
        self.assertEqual([p['path'] for p in self.contexts('Where can I read the name of the author of this book?')], ['knowledge/fixture.txt'])
        self.assertFalse(self.contexts('Where can I read the name of the author of the quasar manual?'))

    def test_storage_question_requires_location_and_preserves_qualifiers(self):
        self.add('[page 2]\nCandles in a sealed tin\n', 'knowledge/guide.pdf')
        self.assertTrue(self.contexts('How should candles be stored according to the checklist?'))
        self.assertFalse(self.contexts('How should lithium candles be stored according to the checklist?'))
        self.assertFalse(self.contexts('How should candles not be stored according to the checklist?'))

    def test_metadata_field_does_not_include_trailing_license_or_narrative(self):
        self.add('The author thanks her readers.\n\nAuthor: Mira Vale\n\nLicense terms: ' + 'unrelated '*500)
        result=self.contexts('Where can I find the author of this book?')
        self.assertEqual(result[0]['excerpt'],'Author: Mira Vale')

    def test_storage_inventory_alone_is_not_a_storage_instruction(self):
        self.add('[page 2]\nCandles and batteries\n', 'knowledge/guide.pdf')
        self.assertFalse(self.contexts('How should candles be stored according to the checklist?'))

    def test_storage_mention_in_a_document_is_not_a_storage_location(self):
        for sentence in ['Candles are listed in the guide.', 'Candles in this checklist are optional.']:
            with self.subTest(sentence=sentence):
                self.assertFalse(ai.storage_statement(sentence,['candles']))
        self.assertTrue(ai.storage_statement('Candles should be kept inside a tin.',['candles']))

    def test_plural_matching_preserves_negation_and_unknown_terms(self):
        self.add('A dust mask helps filter contaminated air.', 'knowledge/guide.html')
        self.assertTrue(self.contexts('What does this checklist say about dust masks?'))
        self.assertFalse(self.contexts('dust masks without filters'))
        self.assertFalse(self.contexts('dust masks quasar'))

    def test_passage_candidates_survive_irrelevant_file_ranking(self):
        for i in range(6):
            self.add('Create a directory.\n\nAn empty reply.\n\nSet a flag.',f'knowledge/noise{i}.html')
        self.add('To create an empty set, use factory().', 'knowledge/answer.html')
        results=self.contexts('How can I create an empty set?')
        self.assertEqual([p['path'] for p in results],['knowledge/answer.html'])

    def test_compact_passage_ranks_before_scattered_terms(self):
        self.add('cobalt ' + 'padding '*70 + 'beacon', 'knowledge/scattered.txt')
        self.add('The cobalt beacon shines violet.', 'knowledge/compact.txt')
        results=self.contexts('cobalt beacon')
        self.assertEqual(results[0]['path'],'knowledge/compact.txt')

    def test_cannot_drop_overflowing_constraints_during_rewrite(self):
        self.add('Author: Mira Vale')
        self.assertFalse(self.contexts('Where can I read the name of the author of this book? '+' '.join(f'constraint{i}' for i in range(40))))


if __name__ == '__main__': unittest.main()

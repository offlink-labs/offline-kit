"""Structural retrieval regressions use invented local sources and no inference."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai


class RetrievalFollowupTests(unittest.TestCase):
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

    def add(self, body, path='knowledge/tool.html', version='4.8', verified=None):
        with sqlite3.connect(ai.DB) as con:
            cur = con.execute('INSERT INTO files(path,body,source_url,source_version,license,indexed_at,parse_status,source_verified_at) VALUES(?,?,?,?,?,?,?,?)',
                              (path,body,'https://tool.example.invalid/reference',version,'CC0',time.time(),'indexed',verified))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',(cur.lastrowid,'fixture',path,body))

    def contexts(self, question):
        return ai.context_passages(ai.fts_retrieve(question,self.config),question,self.config['rag']['max_context_chars'])

    def test_qualified_api_excludes_license_neighbor_prefix_and_case_decoys(self):
        self.add('The Capsule license permits release of Capsule copies.', 'knowledge/license.html')
        self.add('Capsule.discard()\n\nRelease Capsule entries.', 'knowledge/neighbor.html')
        self.add('Capsule.release_extra()\n\nRelease Capsule entries.', 'knowledge/prefix.html')
        self.add('capsule.release()\n\nRelease capsule entries.', 'knowledge/case.html')
        self.add('Capsule.release()\n\nReturn the oldest entry.', 'knowledge/answer.html')
        result=self.contexts('What does Capsule.release do?')
        self.assertEqual([p['path'] for p in result], ['knowledge/answer.html'])

    def test_exact_api_prose_remains_eligible_without_definition_heading(self):
        self.add('The Capsule.release method returns the oldest entry.')
        result=self.contexts('What does Capsule.release return?')
        self.assertTrue(result)
        self.assertIn('oldest entry',result[0]['excerpt'])

    def test_missing_object_condition_preserves_object_and_exclusions(self):
        self.add('Capsule.erase(key)\n\nErase the matching record. Raise MissingRecord if there is no such record.')
        self.assertTrue(self.contexts('What happens if Capsule.erase cannot find the record?'))
        self.assertFalse(self.contexts('What happens if Capsule.erase cannot find the planet?'))
        self.assertFalse(self.contexts('What does Capsule.erase do without raising MissingRecord?'))

    def test_omitted_argument_and_empty_condition_keep_complete_contract(self):
        self.add('Capsule.take([slot])\n\nRemove and return the final record if no slot is specified. Raise EmptyCapsule if the capsule is empty.')
        result=self.contexts('In the stored Tool 4.8 tutorial, what does Capsule.take do when no slot is supplied, and what happens if the capsule is empty?')
        self.assertTrue(result)
        self.assertIn('Raise EmptyCapsule',result[0]['excerpt'])
        self.assertFalse(self.contexts('In the stored Tool 4.9 tutorial, what does Capsule.take do when no slot is supplied?'))
        self.assertFalse(self.contexts('In the stored Quasar 4.8 tutorial, what does Capsule.take do when no slot is supplied?'))
        self.assertFalse(self.contexts('What does Capsule.take do when no slot is supplied on Mars?'))

    def test_regular_file_exception_stays_with_its_api_and_parameter(self):
        self.add('Folder.ensure(allow_existing=False)\n\nCreate a folder.\n\nIf allow_existing is true, ExistingEntryError is ignored unless the existing path is not a directory.')
        question='According to the stored Tool 4.8 Folder.ensure documentation, does allow_existing=True suppress ExistingEntryError if the existing path is not a directory?'
        result=self.contexts(question)
        self.assertTrue(result)
        self.assertTrue(result[0]['excerpt'].startswith('Folder.ensure('))
        self.assertIn('unless',result[0]['excerpt'])
        self.assertFalse(self.contexts(question.replace('ExistingEntryError','UnknownError')))
        self.assertFalse(self.contexts(question.replace('allow_existing','discard_contents')))

    def test_explicit_exclusion_must_govern_its_object(self):
        self.add('Capsule.clone()\n\nCopies all records.\n\nRead without delay; copying is permitted.')
        self.assertFalse(self.contexts('Capsule.clone without copying'))
        self.add('Capsule.snapshot()\n\nReturn a snapshot without copying records.', 'knowledge/snapshot.html')
        self.assertTrue(self.contexts('Capsule.snapshot without copying records'))
        self.assertFalse(self.contexts('Capsule.snapshot without deleting records'))

    def test_api_contract_too_large_for_budget_refuses_before_model(self):
        self.add('Capsule.release()\n\nReturn a record. ' + 'A longer qualification. '*40 + 'Unless the capsule is empty, in which case raise EmptyCapsule.')
        self.config['rag']['max_context_chars']=400
        with mock.patch.object(ai,'_local_urlopen',side_effect=AssertionError('inference attempted')):
            with self.assertRaises(ai.NoMatchingContent):
                ai.ask('What does Capsule.release do?',config=self.config)

    def test_heading_scope_requires_matching_governing_heading(self):
        self.add('[page 1]\nOptional items to consider:\nRadios\nRequired equipment:\nWarm coat for each traveler in cold conditions.\n','knowledge/guide.pdf')
        question='Under the checklist’s optional items to consider, what warm item is listed for each traveler in cold conditions?'
        self.assertFalse(self.contexts(question))

    def test_wrapped_item_and_qualification_survive_heading_scope(self):
        self.add('[page 1]\nOptional items to consider:\nRadios\nWarm coat or insulated cover for each traveler. Consider additional layers\nin windy conditions.\nLamps\n','knowledge/guide.pdf')
        result=self.contexts('Under the checklist’s optional items to consider, what warm item is listed for each traveler, and what extra consideration is given for windy conditions?')
        self.assertTrue(result)
        text=result[0]['excerpt']
        self.assertIn('Optional items to consider:',text)
        self.assertIn('coat or insulated cover',text)
        self.assertIn('in windy conditions.',text)
        self.assertNotIn('Radios',text)
        self.assertFalse(self.contexts('Under the checklist’s optional items to consider, what warm item is listed for each traveler on Jupiter?'))

    def test_chapter_scope_keeps_explicit_speaker_and_rejects_other_chapter(self):
        self.add('CHAPTER IV.\n\nThe Vale sisters gathered.\n\n“The oldest is not the strongest,” said Mira, the Vale sister.\n\nCHAPTER V.\n\nThe Vale sisters gathered.\n\n“The youngest is the tallest,” said Orin, the Vale sister.', 'knowledge/story.txt')
        question='In Chapter IV, which Vale sister says that although she is the youngest, she is the tallest?'
        self.assertFalse(self.contexts(question))
        result=self.contexts(question.replace('IV','V'))
        self.assertTrue(result)
        self.assertIn('said Orin',result[0]['excerpt'])
        self.assertFalse(self.contexts(question.replace('IV','V').replace('Vale','Quasar')))

    def test_unknown_and_stale_source_verification_do_not_establish_currentness(self):
        self.add('Current guidance: pack a blanket.','knowledge/unknown.txt')
        self.add('Current guidance: pack a lamp.','knowledge/stale.txt',verified=time.time()-400*86400)
        self.assertFalse(self.contexts('Is this current guidance?'))
        self.add('Current guidance: pack a coat.','knowledge/fresh.txt',verified=time.time())
        self.assertEqual([p['path'] for p in self.contexts('Is this current guidance?')],['knowledge/fresh.txt'])

    def test_ing_words_do_not_turn_into_unrelated_nouns(self):
        self.add('Car pets travel safely.', 'knowledge/decoy.txt')
        self.assertFalse(self.contexts('caring pets'))

    def test_single_requested_edition_is_filtered_before_candidate_limit(self):
        for i in range(40):
            self.add('Capsule.release()\n\nReturn a record.',f'knowledge/wrong{i}.html',version='4.9')
        self.add('Capsule.release()\n\nReturn a record.', 'knowledge/right.html',version='4.8')
        self.assertEqual([p['path'] for p in self.contexts('In the stored Tool 4.8 tutorial, what does Capsule.release return?')],['knowledge/right.html'])

    def test_heading_match_cannot_span_into_following_section(self):
        for suffix in ['txt','html','pdf']:
            self.add('Optional items:\n\nAlarm.\n\nRequired items:\n\nWhistle signals for help.', 'knowledge/split.'+suffix)
        self.assertFalse(self.contexts('Under the document’s optional items, what alarm signals for help?'))

    def test_numbered_html_heading_ends_final_api_contract(self):
        self.add('Capsule.copy()\n\nReturn an independent capsule.\n\n7.2. Other topics¶\n\n'+ 'Unrelated material. '*500)
        self.config['rag']['max_context_chars']=300
        result=self.contexts('What does Capsule.copy return?')
        self.assertTrue(result)
        self.assertNotIn('Unrelated material',result[0]['excerpt'])

    def test_nested_qualified_symbols_preserve_every_component(self):
        self.add('package.Capsule.release()\n\nReturn a record.', 'knowledge/full.html')
        self.add('package.Capsule.release_extra()\n\nReturn a record.', 'knowledge/prefix.html')
        self.add('other.Capsule.release()\n\nReturn a record.', 'knowledge/other.html')
        question='What does package.Capsule.release return?'
        self.assertEqual([p['path'] for p in self.contexts(question)],['knowledge/full.html'])
        self.assertFalse(self.contexts('What does package.Capsule return?'))
        self.assertEqual(ai.query_terms('Compare package.Capsule.release in 4.8 and 4.9'),['package','capsule','release'])

    def test_numeric_guarantee_and_unknown_condition_stay_required(self):
        self.add('[page 2]\nBattery or charger\n','knowledge/guide.pdf')
        self.assertFalse(self.contexts('How many hours does the battery guarantee?'))
        self.assertFalse(self.contexts('What does the battery do without a charger on Jupiter?'))


if __name__ == '__main__': unittest.main()

"""Synthetic scope-binding and freshness checks; no acceptance-source answers."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai


class ScopeSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original_db = ai.DB
        ai.DB = Path(self.tmp.name) / 'catalog.sqlite'
        self.config = json.loads(ai.CONFIG.read_text())
        with sqlite3.connect(ai.DB) as con:
            con.executescript('''
                CREATE TABLE files(id INTEGER PRIMARY KEY,path,body,source_url,
                    source_version,license,indexed_at,parse_status,duplicate_of,
                    source_verified_at,source_published_at);
                CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);
            ''')

    def tearDown(self):
        ai.DB = self.original_db
        self.tmp.cleanup()

    def add(self, body, path, verified=None):
        with sqlite3.connect(ai.DB) as con:
            cur = con.execute('''INSERT INTO files(path,body,license,indexed_at,
                parse_status,source_verified_at) VALUES(?,?,?,?,?,?)''',
                (path, body, 'CC0', time.time(), 'indexed', verified))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',
                        (cur.lastrowid, 'synthetic reference', path, body))

    def contexts(self, question):
        return ai.context_passages(ai.fts_retrieve(question, self.config), question,
                                   self.config['rag']['max_context_chars'])

    def assert_refused(self, question):
        def forbidden(*_args, **_kwargs):
            self.fail('Unsupported scope or freshness claim reached inference')
        with self.assertRaises(ai.NoMatchingContent):
            ai.ask(question, config=self.config, opener=forbidden)

    def test_heading_scope_cannot_borrow_an_item_from_another_heading(self):
        body = ('Optional items:\n\nA folded blanket.\n\n'
                'Required items:\n\nThe alarm signals for help.')
        for suffix in ('txt', 'html', 'pdf'):
            self.add(('[page 1]\n' if suffix == 'pdf' else '') + body,
                     'knowledge/wrong-section.' + suffix)
        self.assert_refused('Under the document’s optional items, what does the alarm do?')

    def test_heading_scope_keeps_matching_item_and_qualification(self):
        self.add('Optional items:\n\nThe alarm signals for help.\n\n'
                 'Required items:\n\nA folded blanket.', 'knowledge/right-section.txt')
        passages = self.contexts('Under the document’s optional items, what does the alarm do?')
        self.assertEqual(len(passages), 1)
        self.assertIn('Optional items:', passages[0]['excerpt'])
        self.assertIn('The alarm signals for help.', passages[0]['excerpt'])
        self.assertNotIn('Required items:', passages[0]['excerpt'])

    def test_speaker_role_elsewhere_does_not_qualify_another_speaker(self):
        self.config['rag']['max_context_chars'] = 600
        self.add('The security officer is Kelm.\n\n' +
                 ('Unrelated background. ' * 100) +
                 '\n\n“I am the youngest and the tallest,” said Daro, the gardener.',
                 'knowledge/unrelated-speaker.txt')
        self.assert_refused('Which security officer says that although he is youngest, he is tallest?')

    def test_attached_speaker_role_and_quote_are_retained(self):
        self.config['rag']['max_context_chars'] = 600
        self.add('“I am the youngest and the tallest,” said Kelm, the security officer.',
                 'knowledge/attached-speaker.txt')
        passages = self.contexts('Which security officer says that although he is youngest, he is tallest?')
        self.assertEqual(len(passages), 1)
        self.assertIn('said Kelm, the security officer', passages[0]['excerpt'])
        self.assertIn('youngest and the tallest', passages[0]['excerpt'])

    def test_current_working_directory_is_not_a_freshness_claim(self):
        self.add('Location.cwd()\n\nReturn the current working directory.',
                 'knowledge/directory-api.html')
        passages = self.contexts('Does Location.cwd return the current working directory?')
        self.assertEqual(len(passages), 1)
        self.assertIn('Return the current working directory.', passages[0]['excerpt'])
        self.assertIn('source verification date unknown', passages[0]['citation'])

    def test_unknown_verification_cannot_establish_current_guidance(self):
        self.add('Current storm guidance today: use the marked shelter.',
                 'knowledge/undated-guidance.txt')
        self.assert_refused('What is the current storm guidance today?')

    def test_stale_verification_cannot_establish_current_guidance(self):
        self.add('Current storm guidance today: use the marked shelter.',
                 'knowledge/stale-guidance.txt', verified=time.time() - 366 * 86400)
        self.assert_refused('What is the current storm guidance today?')


if __name__ == '__main__':
    unittest.main()

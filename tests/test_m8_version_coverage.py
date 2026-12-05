"""Version comparison coverage using invented documents and no inference."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai


class VersionCoverageTests(unittest.TestCase):
    question = 'How does Widget.render differ between versions 1.2 and 1.3?'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.previous = ai.DB
        ai.DB = Path(self.tmp.name) / 'catalog.sqlite'
        self.config = json.loads(ai.CONFIG.read_text())
        with sqlite3.connect(ai.DB) as con:
            con.executescript('CREATE TABLE files(id INTEGER PRIMARY KEY,path,body,source_url,source_version,license,indexed_at,parse_status,duplicate_of,source_verified_at,source_published_at); CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);')

    def tearDown(self):
        ai.DB = self.previous
        self.tmp.cleanup()

    def add(self, version, body, path, age=0):
        with sqlite3.connect(ai.DB) as con:
            cur = con.execute('INSERT INTO files(path,body,source_version,license,indexed_at,parse_status) VALUES(?,?,?,?,?,?)',
                              (path, body, version, 'CC0', time.time() - age, 'indexed'))
            con.execute('INSERT INTO files_fts(rowid,name,path,body) VALUES(?,?,?,?)',
                        (cur.lastrowid, 'reference', path, body))

    def rows(self):
        return ai.fts_retrieve(self.question, self.config)

    def assert_refused_without_inference(self):
        def forbidden(*_args, **_kwargs):
            self.fail('Incomplete version evidence reached inference')
        with self.assertRaises(ai.NoMatchingContent):
            ai.ask(self.question, config=self.config, opener=forbidden)

    def test_many_old_documents_cannot_crowd_out_new_edition(self):
        for index in range(40):
            self.add('1.2.1', f'Widget.render()\n\nDistinct old note {index}.', f'knowledge/old{index}.html')
        self.add('1.3.1', 'Widget . render()\n\nNew behavior.', 'knowledge/new.html')
        rows = self.rows()
        self.assertEqual({r[3] for r in rows}, {'1.2.1', '1.3.1'})
        self.assertLessEqual(len(rows), self.config['rag']['max_context_chunks'])
        passages = ai.context_passages(rows, self.question, self.config['rag']['max_context_chars'])
        self.assertIn('knowledge/new.html', [p['path'] for p in passages])
        context = '\n\n'.join(f"SOURCE: {p['citation']}\n{p['excerpt']}" for p in passages)
        self.assertLessEqual(len(context), self.config['rag']['max_context_chars'])

    def test_missing_or_stale_edition_refuses_without_inference(self):
        self.add('1.2.1', 'Widget.render()\n\nOld behavior.', 'knowledge/old.html')
        self.assert_refused_without_inference()
        self.add('1.3.1', 'Widget.render()\n\nNew behavior.', 'knowledge/new.html', age=366 * 86400)
        self.assert_refused_without_inference()

    def test_insufficient_chunk_cap_refuses(self):
        self.add('1.2.1', 'Widget.render()\n\nOld behavior.', 'knowledge/old.html')
        self.add('1.3.1', 'Widget.render()\n\nNew behavior.', 'knowledge/new.html')
        self.config['rag']['max_context_chunks'] = 1
        self.assert_refused_without_inference()

    def test_final_budget_failure_refuses_entire_comparison(self):
        self.add('1.2.1', 'Widget.render()\n\nOld behavior.', 'knowledge/old.html')
        self.add('1.3.1', 'Widget.render()\n\nNew behavior.', 'knowledge/' + 'n' * 180 + '.html')
        self.config['rag']['max_context_chars'] = 400
        self.assert_refused_without_inference()

    def test_budget_eligible_alternative_preserves_both_editions(self):
        self.add('1.2.1', 'Widget.render()\n\nOld behavior.', 'knowledge/' + 'o' * 250 + '.html')
        self.add('1.2.1', 'Widget . render()\n\nOther old evidence.', 'knowledge/old.html')
        self.add('1.3.1', 'Widget.render()\n\nNew behavior.', 'knowledge/new.html')
        self.config['rag']['max_context_chars'] = 400
        rows = self.rows()
        passages = ai.context_passages(rows, self.question, 400)
        self.assertEqual({p['path'] for p in passages}, {'knowledge/old.html', 'knowledge/new.html'})

    def test_context_builder_rejects_partial_edition_rows(self):
        self.add('1.2.1', 'Widget.render()\n\nOld behavior.', 'knowledge/old.html')
        self.add('1.3.1', 'Widget.render()\n\nNew behavior.', 'knowledge/new.html')
        rows = self.rows()
        old_only = [r for r in rows if r[3] == '1.2.1']
        self.assertEqual(ai.context_passages(old_only, self.question, 6000), [])

    def test_context_builder_rechecks_coverage_after_budget_reduction(self):
        self.add('1.2.1', 'Widget.render()\n\nOld behavior.', 'knowledge/old.html')
        self.add('1.3.1', 'Widget.render()\n\nNew behavior.', 'knowledge/' + 'n' * 180 + '.html')
        rows = self.rows()
        self.assertEqual({r[3] for r in rows}, {'1.2.1', '1.3.1'})
        self.assertEqual(ai.context_passages(rows, self.question, 400), [])


if __name__ == '__main__':
    unittest.main()

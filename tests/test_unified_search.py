"""Unified search regressions using original generated audio on a temporary SSD."""
import base64
from contextlib import closing
from pathlib import Path
import sys
import tempfile
import unittest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / 'src')]
from fastapi.testclient import TestClient
from offline_kit.web import create_app
from music_fixture import populate
from scripts.index import db_connect


class UnifiedSearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='unified-search-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        populate(self.root)
        self.app = create_app(self.root, app_paths={}, login_password='fixture')
        self.client = TestClient(self.app, base_url='http://127.0.0.1', headers={'authorization': 'Basic ' + base64.b64encode(b'kit:fixture').decode()})
        self.addCleanup(self.client.close)
        self.app.state.music.lock.acquire()
        self.app.state.music.scan()
        self.assertEqual(self.app.state.music.job['state'], 'completed')

    def search(self, **params):
        response = self.client.get('/api/catalog', params={'unified': 'true', **params})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_scanned_music_and_files_share_pagination(self):
        all_items = self.search()['items']
        self.assertTrue(any('track' in row for row in all_items))
        self.assertTrue(any(row['name'] == 'guide.txt' for row in all_items))
        paged, offset = [], 0
        for _ in range(100):
            page = self.search(limit=1, offset=offset)
            paged.extend(page['items'])
            if page['next_offset'] is None:
                break
            self.assertGreater(page['next_offset'], offset)
            offset = page['next_offset']
        else:
            self.fail('Pagination did not terminate')
        self.assertEqual([r['id'] for r in all_items], [r['id'] for r in paged])
        self.assertEqual(len(paged), len({r['id'] for r in paged}))

    def test_tags_source_readiness_and_category(self):
        with closing(self.app.state.music.connect()) as con, con:
            con.execute("UPDATE music_tracks SET title='Sunrise',artist='Fixture Artist'")
            con.execute("UPDATE music_fts SET title='Sunrise',artist='Fixture Artist'")
        self.assertEqual(self.search(q='Fixture Artist')['items'][0]['name'], 'Sunrise')
        self.assertEqual(len(self.search(category='Music', readiness='Ready offline', source='local')['items']), 1)
        self.assertFalse(self.search(category='Music', source='other')['items'])
        self.assertFalse(any('track' in r for r in self.search(category='Read')['items']))
        self.assertFalse(self.search(q='!!!')['items'])
        self.assertEqual(self.client.get('/api/catalog?unified=true&sort=invalid').status_code, 400)

    def test_indexed_audio_has_one_result_and_file_provenance(self):
        path = 'knowledge/music/Field Notes/Morning Light.wav'
        st = (self.root / path).stat()
        with closing(db_connect(self.root)) as con, con:
            con.execute('INSERT INTO files(path,name,size,modified_ns,kind,source_id) VALUES(?,?,?,?,?,?)', (path, 'Morning Light.wav', st.st_size, st.st_mtime_ns, 'knowledge', 'owned-music'))
        rows = self.search(category='Music', source='owned-music')['items']
        self.assertEqual(len(rows), 1)
        self.assertIn('track', rows[0])
        self.assertIsNotNone(rows[0]['track']['catalog_id'])
        self.assertEqual(rows[0]['source_id'], 'owned-music')
        (self.root / path).unlink()
        rows = self.search(category='Music', readiness='Unavailable')['items']
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]['track']['available'])

    def test_title_relevance_and_body_matches_share_order(self):
        with closing(db_connect(self.root)) as con, con:
            con.execute("UPDATE files SET name='Reference',body='Morning Light',parse_status='indexed' WHERE path='knowledge/guide.txt'")
        rows = self.search(q='Morning Light')['items']
        self.assertEqual([r['name'] for r in rows], ['Morning Light', 'Reference'])
        self.assertEqual(rows[1]['excerpt'], 'Morning Light')
        page = self.search(q='Morning Light', limit=1)
        self.assertEqual(page['items'][0]['name'], 'Morning Light')
        self.assertEqual(self.search(q='Morning Light', offset=page['next_offset'], limit=1)['items'][0]['name'], 'Reference')

    def test_catalog_without_music_schema_still_searches(self):
        with closing(self.app.state.music.connect()) as con, con:
            con.execute('DROP TABLE music_tracks')
        self.assertTrue(any(r['name'] == 'guide.txt' for r in self.search()['items']))


if __name__ == '__main__':
    unittest.main()

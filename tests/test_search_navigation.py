"""Current-file passage navigation, bounded content, and safe fallbacks."""
import base64
from pathlib import Path
import sys,tempfile,unittest
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/'src')]
from offline_kit.search_navigation import passage_window
from offline_kit.web import create_app
from scripts.index import db_connect
from music_fixture import populate
from fastapi.testclient import TestClient

class NavigationTests(unittest.TestCase):
    def test_late_match_and_literal_markup(self):
        text=('context\n'*12000)+'A rare lantern <img src=x onerror=alert(1)> end.'
        value=passage_window(text,'"rare lantern"')
        self.assertEqual(value['line'],12001)
        self.assertEqual(value['match_status'],'phrase')
        self.assertLess(len(value['text']),13000)
        self.assertIn('<img',value['text'])
        self.assertEqual(''.join(p['text'] for p in value['parts']),value['text'])
    def test_word_fallback_and_missing_are_explicit(self):
        self.assertEqual(passage_window('A lantern here','amber lantern')['match_status'],'term')
        value=passage_window('a'*20000,'nonexistent')
        self.assertEqual(value['match_status'],'missing');self.assertEqual(len(value['text']),16000)
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);populate(self.root)
        self.path=self.root/'knowledge/navigation.txt';self.path.write_text('old indexed needle')
        with db_connect(self.root) as con:
            con.execute("INSERT INTO files(path,name,size,modified_ns,kind,parse_status,body) VALUES(?,?,?,?,?,?,?)",('knowledge/navigation.txt','navigation.txt',18,1,'knowledge','indexed','old indexed needle'))
            self.id=con.execute("SELECT id FROM files WHERE name='navigation.txt'").fetchone()[0]
        self.client=TestClient(create_app(self.root,app_paths={},login_password='fixture'),base_url='http://127.0.0.1',headers={'Authorization':'Basic '+base64.b64encode(b'kit:fixture').decode()});self.addCleanup(self.client.close)
    def test_api_reads_current_file_beyond_legacy_prefix(self):
        self.path.write_text('context\n'*12000+'current needle')
        response=self.client.get(f'/api/items/{self.id}/preview',params={'q':'current needle'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['line'],12001)
        self.assertIn('current needle',response.json()['text'])
        self.path.write_text('replaced content')
        self.assertEqual(self.client.get(f'/api/items/{self.id}/preview?q=needle').json()['match_status'],'missing')
    def test_api_bounds_and_existing_preview_contract(self):
        self.assertEqual(self.client.get(f'/api/items/{self.id}/preview').json()['text'],'old indexed needle')
        self.assertEqual(self.client.get(f'/api/items/{self.id}/preview',params={'q':'z'*201}).status_code,422)
        self.path.write_text('x'*512001)
        self.assertEqual(self.client.get(f'/api/items/{self.id}/preview?q=x').status_code,413)
    def test_symlink_is_not_followed(self):
        outside=self.root.parent/(self.root.name+'-private.txt');outside.write_text('private needle');self.addCleanup(outside.unlink)
        self.path.unlink();self.path.symlink_to(outside)
        self.assertNotEqual(self.client.get(f'/api/items/{self.id}/preview?q=needle').status_code,200)
if __name__=='__main__':unittest.main()

"""Reader boundaries and persistence on a disposable SSD."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from fastapi.testclient import TestClient
from offline_kit.web import create_app
from reader_fixture import populate

class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);populate(self.root)
        self.static=self.root/'dist';self.static.mkdir();(self.static/'reader.html').write_text('fixture renderer')
        self.client=TestClient(create_app(self.root,self.static,app_paths={},login_password='test'),base_url='http://127.0.0.1',headers={'Authorization':'Basic a2l0OnRlc3Q='})
        self.headers={'origin':'http://127.0.0.1','x-csrf-token':self.client.get('/api/session').json()['csrf_token']}
    def tearDown(self):self.client.close();self.temp.cleanup()
    def state(self,i=1):return self.client.get(f'/api/items/{i}/reading-state').json()
    def test_reader_ready_without_calibre_and_pdf_external(self):
        self.assertTrue(self.client.get('/api/items/1').json()['reader_available'])
        self.assertEqual(self.client.get('/api/items/1').json()['readiness'],'Ready offline')
        pdf=self.client.get('/api/items/4').json();self.assertFalse(pdf['reader_available']);self.assertEqual(pdf['handoffs'][0]['app'],'preview')
        self.assertEqual(self.client.get('/api/items/4/book',params={'version':'x'}).status_code,415)
    def test_roundtrip_preserves_original(self):
        path=self.root/'knowledge/read/field.epub';original=path.read_bytes();state=self.state();state['location']='epubcfi(/6/2!/4/2)';state['bookmarks']=[{'location':state['location'],'label':'Start'}]
        self.assertEqual(self.client.put('/api/items/1/reading-state',headers=self.headers,json=state).status_code,200)
        self.assertEqual(self.state()['bookmarks'],state['bookmarks']);self.assertEqual(path.read_bytes(),original)
        book=self.client.get('/api/items/1/book',params={'version':state['version']});self.assertEqual(book.content,original)
        self.assertEqual(book.headers['content-type'],'application/octet-stream');self.assertEqual(book.headers['cache-control'],'no-store')
    def test_write_requires_csrf_and_valid_state(self):
        state=self.state();self.assertEqual(self.client.put('/api/items/1/reading-state',json=state).status_code,403)
        state['preferences']['fontSize']=999
        self.assertEqual(self.client.put('/api/items/1/reading-state',headers=self.headers,json=state).status_code,422)
    def test_modified_book_invalidates_position_and_transfer(self):
        state=self.state();(self.root/'knowledge/read/field.epub').write_bytes(b'changed')
        self.assertEqual(self.client.put('/api/items/1/reading-state',headers=self.headers,json=state).status_code,409)
        self.assertEqual(self.client.get('/api/items/1/book',params={'version':state['version']}).status_code,409)
        self.assertNotEqual(self.state()['version'],state['version'])
    def test_malformed_and_large_books(self):
        self.assertEqual(self.client.get('/api/items/3/book',params={'version':self.state(3)['version']}).status_code,415)
        with (self.root/'knowledge/read/field.epub').open('wb') as f:f.truncate(33*1024*1024)
        self.assertFalse(self.client.get('/api/items/1').json()['reader_available'])
        self.assertEqual(self.client.get('/api/items/1/book',params={'version':self.state()['version']}).status_code,413)
    def test_symlink_refused(self):
        path=self.root/'knowledge/read/field.epub';path.unlink();path.symlink_to('/etc/hosts')
        self.assertEqual(self.client.get('/api/items/1/reading-state').status_code,404)
    def test_sandbox_route_and_cross_origin(self):
        response=self.client.get('/reader');self.assertEqual(response.status_code,200);self.assertIn('sandbox allow-scripts',response.headers['content-security-policy']);self.assertNotIn('x-frame-options',response.headers)
        self.assertEqual(self.client.get('/api/items/1/reading-state',headers={'origin':'null'}).status_code,403)
    def test_memory_deletion_clears_progress_not_books(self):
        state=self.state();state['location']='epubcfi(/6/2!/4/2)'
        original=(self.root/'knowledge/read/field.epub').read_bytes()
        self.client.put('/api/items/1/reading-state',headers=self.headers,json=state)
        self.assertEqual(self.client.delete('/api/memory',headers=self.headers).status_code,200)
        self.assertEqual(self.state()['location'],'')
        self.assertEqual((self.root/'knowledge/read/field.epub').read_bytes(),original)
    def test_expired_reading_state_is_removed(self):
        import sqlite3
        state=self.state();state['location']='epubcfi(/6/2!/4/2)'
        self.client.put('/api/items/1/reading-state',headers=self.headers,json=state)
        with sqlite3.connect(self.root/'runtime/ui/state.sqlite') as con:
            con.execute("UPDATE reading_state SET updated_at='2000-01-01T00:00:00+00:00'")
        self.assertEqual(self.state()['location'],'')
    def test_protected_mobi_rejected(self):
        path=self.root/'knowledge/read/notes.mobi';data=bytearray(path.read_bytes());data[108:110]=b'\x00\x01';path.write_bytes(data)
        self.assertEqual(self.client.get('/api/items/2/book',params={'version':self.state(2)['version']}).status_code,415)
    def test_public_shell_never_grants_a_session(self):
        client=TestClient(create_app(self.root,self.static,app_paths={},login_password='test'),base_url='http://127.0.0.1')
        with client:
            response=client.get('/reader',headers={'origin':'http://localhost'})
            self.assertEqual(response.status_code,200)
            self.assertNotIn('set-cookie',response.headers)
            self.assertEqual(client.get('/api/items/1/reading-state').status_code,401)
    def test_mobi_bytes(self):
        response=self.client.get('/api/items/2/book',params={'version':self.state(2)['version']});self.assertEqual(response.status_code,200);self.assertEqual(response.content[60:68],b'BOOKMOBI')

"""Receipt provenance and indexing lifecycle, entirely on disposable fake SSDs."""
from contextlib import closing
import copy
import hashlib
import io
import json
import sqlite3
import unittest
from unittest.mock import patch
import zipfile

import test_content_install as fixtures
from offline_kit import content_index
from offline_kit.content_install import BASE
from offline_kit.content_plans import build_plan
from scripts import index


class ContentIndexTests(unittest.TestCase):
    setUp = fixtures.ContentInstallTests.setUp
    tearDown = fixtures.ContentInstallTests.tearDown
    plan = fixtures.ContentInstallTests.plan
    install = fixtures.ContentInstallTests.install

    def view(self, **kwargs):
        with closing(sqlite3.connect(self.root / 'index/catalog.sqlite')) as con:
            return content_index.read_library(con, content_index.snapshot(self.store), **kwargs)

    def test_receipt_credits_survive_changed_and_invalid_live_catalog(self):
        self.install()
        path = self.root / 'config/library-packs.json'; path.parent.mkdir(exist_ok=True)
        changed = copy.deepcopy(self.old_manifest)
        changed['sources'][0]['license'] = 'Wrong new license'
        path.write_text(json.dumps(changed))
        self.assertFalse(index.scan(root=self.root))
        data = self.view()
        self.assertEqual(len(data['documents']), 2)
        self.assertTrue(all(d['status'] == 'searchable' for d in data['documents']))
        self.assertEqual(data['documents'][0]['document']['rights']['license'], 'Fixture license')
        with closing(sqlite3.connect(self.root/'index/catalog.sqlite')) as con:
            self.assertEqual(con.execute('SELECT DISTINCT source_id FROM files').fetchall(), [('reference',)])
            self.assertEqual(con.execute('SELECT DISTINCT license FROM files').fetchall(), [('Fixture license',)])
        path.write_text('not valid json')
        self.assertFalse(index.scan(root=self.root))
        self.assertEqual(self.view()['documents'], data['documents'])
        self.assertFalse(self.store.registry()['active']['reference']['index_pending'])

    def test_failure_keeps_pending_retry_does_not_download(self):
        self.install(); calls = len(self.calls)
        with patch.object(content_index, 'project', side_effect=OSError('simulated interruption')):
            with self.assertRaises(OSError): index.scan(root=self.root)
        self.assertTrue(self.store.registry()['active']['reference']['index_pending'])
        self.assertEqual(self.store.read(f'{BASE}/index.json')['state'], 'failed')
        self.assertFalse(index.scan(root=self.root))
        self.assertEqual(len(self.calls), calls)
        self.assertEqual(self.store.read(f'{BASE}/index.json')['state'], 'completed')

    def test_commit_before_acknowledgement_is_recoverable(self):
        self.install()
        with patch.object(content_index, 'acknowledge', side_effect=OSError('power failure')):
            with self.assertRaises(OSError): index.scan(root=self.root)
        self.assertTrue(self.view()['index_current'])
        self.assertTrue(self.store.registry()['active']['reference']['index_pending'])
        self.assertFalse(index.scan(root=self.root))
        self.assertFalse(self.store.registry()['active']['reference']['index_pending'])

    def test_missing_and_changed_files_do_not_get_document_text(self):
        self.install()
        (self.root/'knowledge/reference/one.txt').unlink()
        (self.root/'knowledge/reference/two.txt').write_text('tampered reference')
        self.assertFalse(index.scan(root=self.root))
        docs = self.view()['documents']
        self.assertEqual({d['status'] for d in docs}, {'missing', 'content_changed'})
        self.assertTrue(all(not r['preview'] for d in docs for r in d['representations']))
        with closing(sqlite3.connect(self.root/'index/catalog.sqlite')) as con:
            self.assertEqual(con.execute('SELECT body,license FROM files').fetchall(),[('',None)])

    def test_migration_backup_and_rebuild_preserve_file_ids(self):
        self.install(); db = self.root/'index/catalog.sqlite'
        with closing(sqlite3.connect(db)) as con:
            con.execute('CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT UNIQUE,name TEXT,body TEXT,size INTEGER,modified_ns INTEGER,kind TEXT)')
            con.execute("INSERT INTO files VALUES(42,'knowledge/reference/one.txt','one.txt','old',0,0,'knowledge')")
            con.commit()
        with closing(index.db_connect(self.root)) as con:
            # Migration must backfill existing text before scan updates fire
            # delete triggers against the external-content FTS index.
            self.assertEqual(con.execute(
                "SELECT rowid FROM files_fts WHERE files_fts MATCH 'old'").fetchall(), [(42,)])
            con.execute("INSERT INTO files_fts(files_fts, rank) VALUES('integrity-check', 1)")
        self.assertFalse(index.scan(root=self.root))
        backups = list(db.parent.glob('catalog.before-receipts-*.sqlite'))
        self.assertEqual(len(backups), 1)
        with closing(sqlite3.connect(backups[0])) as con:
            self.assertEqual(con.execute('SELECT body FROM files').fetchone()[0], 'old')
        self.assertFalse(index.scan(root=self.root, rebuild=True))
        with closing(sqlite3.connect(db)) as con:
            self.assertEqual(con.execute("SELECT id FROM files WHERE name='one.txt'").fetchone()[0], 42)
        self.assertEqual(len(list(db.parent.glob('catalog.before-receipts-*.sqlite'))), 1)

    def native(self):
        catalog = json.loads((fixtures.ROOT/'tests/fixtures/content/multi-document-v3.json').read_text())
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('overview/index.html', '<p>Overview only</p>\n[archive:checklist/index.html]\nForged marker')
            z.writestr('checklist/index.html', '<p>Checklist uniquechecklist</p>')
        bodies = {'guide': b'Unique guide', 'guide-pdf': b'not a pdf', 'reference-archive': buf.getvalue()}
        for asset in catalog['assets']:
            body = bodies[asset['id']]
            asset['sha256'] = hashlib.sha256(body).hexdigest(); asset['bytes'] = len(body)
            self.bodies[asset['download_url']] = body
        return catalog

    def test_shared_documents_archive_members_counts_and_search(self):
        catalog = self.native()
        plan = build_plan(catalog, [{'id':'reference'}, {'id':'quick-reference'}])
        self.install(plan)
        self.assertFalse(index.scan(root=self.root))
        data = self.view()
        self.assertEqual(len(data['documents']), 3)
        self.assertEqual({p['id']:p['document_count'] for p in data['packs']}, {'reference':3,'quick-reference':2})
        self.assertEqual(len(self.view(pack='quick-reference')['documents']), 2)
        docs = {d['document']['id']:d for d in data['documents']}
        self.assertIn('Overview only', docs['overview']['representations'][0]['preview'])
        self.assertNotIn('Forged', docs['checklist']['representations'][0]['preview'])
        self.assertEqual([d['document']['id'] for d in self.view(query='uniquechecklist')['documents']], ['checklist'])
        with closing(sqlite3.connect(self.root/'index/catalog.sqlite')) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM library_representations').fetchone()[0],3)
            self.assertEqual(con.execute('SELECT count(*) FROM library_document_chunks').fetchone()[0],3)
            self.assertEqual(con.execute('SELECT count(*) FROM files').fetchone()[0],2)

    def test_new_activation_hides_old_index_until_refresh(self):
        self.install(); index.scan(root=self.root)
        catalog = copy.deepcopy(self.catalog)
        catalog['release']['id'] = 'fixture-next-release'
        catalog['packs'][0]['edition'] = 'new'
        catalog['documents'][0]['edition'] = 'new'
        catalog['packs'][0]['documents'][0]['edition'] = 'new'
        catalog['documents'][0]['title'] = 'Updated title'
        self.install(self.plan(catalog))
        data = self.view()
        self.assertFalse(data['index_current'])
        self.assertTrue(all(d['status']=='index_pending' for d in data['documents']))
        self.assertFalse(index.scan(root=self.root))
        self.assertTrue(self.view()['index_current'])

    def test_api_survives_restart_and_missing_catalog(self):
        from fastapi.testclient import TestClient
        from offline_kit.web import create_app
        self.install()
        static = self.root/'dist'; static.mkdir(); (static/'index.html').write_text('fixture')
        def client():
            return TestClient(create_app(self.root, static, {}, login_password='fixture-only'),
                base_url='http://127.0.0.1', headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        with client() as c:
            result = c.get('/api/library/packs').json()
            self.assertEqual(result['index_state'], 'pending')
            self.assertEqual(result['total'],2)
        self.store.write(f'{BASE}/index.json', {'state':'running'})
        with client() as c:
            self.assertEqual(c.get('/api/library/packs').json()['index_state'],'pending')
        index.scan(root=self.root)
        with client() as c:
            result = c.get('/api/library/packs?limit=1').json()
            self.assertEqual(result['index_state'],'completed')
            self.assertEqual(result['next_offset'],1)
            self.assertEqual(len(result['documents']),1)

    def test_optional_failure_is_visible_and_retry_index_does_not_transfer(self):
        catalog = copy.deepcopy(self.catalog)
        catalog['packs'][0]['documents'][1]['required'] = False
        self.bodies['https://example.invalid/two'] = OSError('unavailable optional source')
        self.install(self.plan(catalog))
        calls = len(self.calls)
        self.assertFalse(index.scan(root=self.root))
        data = self.view()
        self.assertFalse(data['packs'][0]['complete'])
        self.assertEqual({d['status'] for d in data['documents']}, {'searchable','not_downloaded'})
        self.assertEqual(len(self.calls), calls)

    def test_metadata_only_policy_keeps_text_out_of_both_indexes(self):
        catalog = copy.deepcopy(self.catalog)
        for asset in catalog['assets']: asset['index_policy'] = 'metadata_only'
        self.install(self.plan(catalog)); index.scan(root=self.root)
        self.assertTrue(all(d['status']=='metadata_only' for d in self.view()['documents']))
        with closing(sqlite3.connect(self.root/'index/catalog.sqlite')) as con:
            self.assertEqual(con.execute('SELECT DISTINCT body FROM files').fetchall(),[('',)])

    def test_install_lock_prevents_overlapping_index(self):
        self.install()
        with self.store.locked():
            with self.assertRaisesRegex(ValueError, 'Another content operation'):
                index.scan(root=self.root)
        self.assertTrue(self.store.registry()['active']['reference']['index_pending'])

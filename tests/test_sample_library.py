"""MAC-01.4 sample installation uses disposable workspaces and local resources only."""
import contextlib
import copy
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from offline_kit.sample_library import SampleLibrary, SampleError, load_bundle, PACK_ID, PREFIX
from offline_kit.content_catalog import validate_catalog, CatalogError
from offline_kit.workspace_setup import WorkspaceSetup
from scripts import index


class SampleLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name).resolve();self.root=self.base/'workspace';self.root.mkdir()
        self.resources=self.base/'Resources/backend';self.resources.mkdir(parents=True)
        shutil.copytree(ROOT/'resources/sample-library',self.resources.parent/'samples')
        self.engine=SampleLibrary(self.resources,self.root)

    def connection(self):return sqlite3.connect(self.root/'index/catalog.sqlite')

    def test_verified_bundle_real_search_receipt_and_idempotent_retry(self):
        with patch('urllib.request.urlopen',side_effect=AssertionError('Network is forbidden')):
            initial=self.engine.status();self.assertFalse(initial['installed']);self.assertEqual(list(self.root.iterdir()),[])
            status=self.engine.install()
            self.assertTrue(all(status[k] for k in ('installed','files_verified','reading_available','search_checked')))
            receipt=self.engine.store.receipt(status['receipt_id'])
            self.assertEqual(receipt['catalog_release'],'offline-kit-samples-1')
            self.assertTrue(all(not v['result']['publisher_sha256_verified'] for v in receipt['assets'].values()))
            before={p.relative_to(self.root):p.read_bytes() for p in (self.root/'knowledge').rglob('*') if p.is_file()}
            again=self.engine.install();self.assertEqual(again,status)
            self.assertEqual(before,{p.relative_to(self.root):p.read_bytes() for p in (self.root/'knowledge').rglob('*') if p.is_file()})
            with contextlib.closing(self.connection()) as con:
                self.assertEqual(con.execute('SELECT COUNT(*) FROM files').fetchone()[0],3)
                self.assertEqual(con.execute("SELECT rowid FROM files_fts WHERE files_fts MATCH ?",('"blue travel pouch"',)).fetchall(),[(status['packing_id'],)])
                self.assertEqual(con.execute('SELECT COUNT(*) FROM library_documents').fetchone()[0],3)

    def test_status_is_read_only(self):
        self.engine.install()
        before={p.relative_to(self.root):(p.read_bytes(),p.stat().st_mtime_ns) for p in self.root.rglob('*') if p.is_file()}
        self.assertTrue(self.engine.status()['search_checked'])
        after={p.relative_to(self.root):(p.read_bytes(),p.stat().st_mtime_ns) for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(before,after)

    def test_changed_destination_is_preserved_before_any_install_write(self):
        path=self.root/PREFIX/'welcome.md';path.parent.mkdir(parents=True);path.write_text('My own version')
        with self.assertRaises(SampleError) as raised:self.engine.install()
        self.assertEqual(raised.exception.code,'sample_conflict');self.assertEqual(path.read_text(),'My own version')
        self.assertFalse((self.root/'runtime').exists())

    def test_tampered_bundle_and_symlinks_are_rejected(self):
        bundle=self.resources.parent/'samples';(bundle/'packing-list.md').write_text('modified')
        with self.assertRaises(SampleError):load_bundle(bundle)
        shutil.rmtree(bundle);shutil.copytree(ROOT/'resources/sample-library',bundle)
        (bundle/'welcome.md').unlink();(bundle/'welcome.md').symlink_to(ROOT/'resources/sample-library/welcome.md')
        with self.assertRaises(SampleError):load_bundle(bundle)
        (bundle/'welcome.md').unlink();shutil.copyfile(ROOT/'resources/sample-library/welcome.md',bundle/'welcome.md')
        outside=self.base/'outside';outside.mkdir();(self.root/'knowledge').symlink_to(outside)
        with self.assertRaises((SampleError,OSError,ValueError)):self.engine.install()
        self.assertEqual(list(outside.iterdir()),[])

    def test_resume_interrupted_activation_and_indexing(self):
        for checkpoint in ('after_activation','before_index','after_index'):
            with self.subTest(checkpoint=checkpoint):
                def stop(name):
                    if name==checkpoint:raise InterruptedError('fixture interruption')
                if checkpoint=='after_activation':
                    with self.assertRaises(InterruptedError):self.engine.install(checkpoint=stop)
                    self.assertFalse(self.engine.status()['search_checked'])
                else:
                    with self.assertRaises(InterruptedError):self.engine.install(checkpoint=stop)
                status=self.engine.install();self.assertTrue(status['search_checked'])
                self.assertEqual(len(self.engine.store.registry()['history']),1)

    def test_changed_or_missing_samples_fail_readiness_without_overwriting(self):
        self.engine.install();path=self.root/PREFIX/'packing-list.md';path.write_text('Personal edits')
        status=self.engine.status();self.assertFalse(status['files_verified']);self.assertFalse(status['reading_available']);self.assertFalse(status['search_checked'])
        with self.assertRaises(SampleError):self.engine.install()
        self.assertEqual(path.read_text(),'Personal edits')
        path.unlink();self.assertTrue(self.engine.install()['search_checked'])

    def test_scoped_index_preserves_unrelated_files_and_catalog_rows(self):
        con=index.db_connect(self.root)
        con.execute("INSERT INTO files(path,name,body,size,modified_ns,kind) VALUES('knowledge/private.txt','private.txt','secret untouched',16,1,'knowledge')")
        con.execute("INSERT INTO library_documents VALUES('other-doc','other@1','{}')")
        con.execute("INSERT INTO library_packs VALUES('other','1','other-receipt','{}')")
        con.execute("INSERT INTO library_memberships VALUES('other','other-doc',1)")
        con.execute("INSERT INTO library_representations VALUES('other-doc','other-receipt',0,1,'knowledge/private.txt',NULL,'txt',NULL,'indexed','secret untouched',NULL)")
        con.commit();before=con.execute("SELECT * FROM files WHERE path='knowledge/private.txt'").fetchone();con.close()
        unrelated=self.root/'knowledge/private.txt';unrelated.parent.mkdir(exist_ok=True);unrelated.write_text('secret untouched')
        with patch.object(index.os,'walk',side_effect=AssertionError('Sample installation must not walk the library')):
            self.engine.install()
        with contextlib.closing(self.connection()) as con:
            self.assertEqual(con.execute("SELECT * FROM files WHERE path='knowledge/private.txt'").fetchone(),before)
            self.assertEqual(con.execute("SELECT body FROM library_representations WHERE document_id='other-doc'").fetchone(),('secret untouched',))
        self.assertEqual(unrelated.read_text(),'secret untouched')

    def test_scoped_index_rollback_preserves_old_catalog(self):
        self.engine.install()
        with contextlib.closing(self.connection()) as con:before=con.execute('SELECT id,path,body FROM files').fetchall()
        with patch('offline_kit.content_index.project',side_effect=OSError('fixture projection failure')):
            with self.assertRaises(OSError):self.engine.install()
        with contextlib.closing(self.connection()) as con:self.assertEqual(con.execute('SELECT id,path,body FROM files').fetchall(),before)
        self.assertTrue(self.engine.install()['search_checked'])

    def test_catalog_bundled_connector_cannot_trigger_network_or_escape(self):
        catalog=copy.deepcopy(self.engine.plan['catalog']);catalog['assets'][0]['download_url']='https://example.invalid/file'
        with self.assertRaises(CatalogError):validate_catalog(catalog)
        catalog=copy.deepcopy(self.engine.plan['catalog']);catalog['assets'][0]['bundled_destination']='knowledge/private.txt'
        with self.assertRaises(CatalogError):validate_catalog(catalog)

    def test_native_new_kit_installs_samples_but_open_does_not_install(self):
        volume={'filesystem':'apfs','external':True,'volume_uuid':'FIXTURE','mount':str(self.base)}
        setup=WorkspaceSetup(self.resources,volume_inspector=lambda _:volume,require_mount=False)
        inspected=setup.inspect({'path':str(self.root)})
        self.assertEqual(inspected['sample_count'],3);self.assertGreater(inspected['sample_bytes'],0)
        created=setup.create({'parent':str(self.root),'name':'New Kit','expected_parent_identity':inspected['parent_identity']})
        self.assertTrue(created['sample_library_installed']);self.assertEqual(created['state'],'ready')
        metadata=json.loads((Path(created['workspace'])/'kit.json').read_text());self.assertEqual(metadata['sample_pack_version'],'1')
        opened=setup.open({'path':created['workspace']});self.assertTrue(opened['sample_library_installed'])


if __name__=='__main__':unittest.main()

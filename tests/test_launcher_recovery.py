"""Native recovery mutates only explicitly selected disposable sample workspaces."""
import fcntl
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.runtime_context import RuntimeContext
from offline_kit.workspace_setup import WorkspaceSetup, SetupError
from scripts.storage import StorageError


def inventory(root):
    return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob('*') if p.is_file()}


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(); self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve(); self.parent = self.base / 'SSD'; self.parent.mkdir()
        self.resources = Path(__file__).resolve().parents[1]
        self.volume = {'filesystem':'apfs','external':True,'volume_uuid':'FIXTURE-VOLUME','mount':str(self.parent)}
        self.engine = WorkspaceSetup(self.resources, volume_inspector=lambda _:dict(self.volume), require_mount=False)
        plan = self.engine.inspect({'path':str(self.parent)})
        self.kit = self.engine.create({'parent':str(self.parent),'name':'Recovery Kit','expected_parent_identity':plan['parent_identity']})
        self.workspace = Path(self.kit['workspace'])
        self.request = {'path':str(self.workspace),'expected_workspace_identity':self.kit['workspace_identity'],
                        'expected_kit_id':self.kit['kit_id'],'expected_volume_uuid':self.kit['volume_uuid']}

    def test_reconnect_checks_saved_ids_and_returns_current_pin_readonly(self):
        before = inventory(self.workspace)
        request = {k:v for k,v in self.request.items() if k != 'expected_workspace_identity'}
        result = self.engine.open(request)
        self.assertEqual(result['recovery_status'], 'ready')
        self.assertFalse(result['sample_repair_needed'])
        self.assertEqual(result['workspace_identity'], self.kit['workspace_identity'])
        self.assertEqual(inventory(self.workspace), before)
        for key in ('expected_kit_id','expected_volume_uuid'):
            with self.subTest(key=key), self.assertRaises(SetupError):
                self.engine.open({**request,key:'different'})
        self.assertEqual(inventory(self.workspace), before)

    def test_missing_sample_repair_keeps_progress_and_unrelated_files(self):
        sample = self.workspace/'knowledge/docs/offline-kit-sample/packing-list.md'; original = sample.read_bytes();sample.unlink()
        unrelated = self.workspace/'knowledge/keep.txt';unrelated.write_text('Unrelated personal content')
        progress = self.workspace/'runtime/onboarding/progress.json';progress.parent.mkdir();progress.write_text('Preserved progress fixture')
        result = self.engine.open(self.request)
        self.assertTrue(result['sample_repair_needed']); self.assertEqual(result['recovery_status'],'samples_need_repair')
        before = inventory(self.workspace)
        self.assertEqual(before, inventory(self.workspace))
        result = self.engine.dispatch({'action':'repair_samples',**self.request})
        self.assertFalse(result['sample_repair_needed']);self.assertTrue(result['sample_library_installed'])
        self.assertEqual(sample.read_bytes(), original)
        self.assertEqual(progress.read_text(), 'Preserved progress fixture')
        self.assertEqual(unrelated.read_text(), 'Unrelated personal content')

    def test_interrupted_sample_index_is_explicitly_repaired(self):
        registry = self.workspace/'runtime/content/registry.json'
        data = json.loads(registry.read_text());data['active']['offline-kit-samples']['index_pending'] = True;registry.write_text(json.dumps(data))
        self.assertTrue(self.engine.open(self.request)['sample_repair_needed'])
        result = self.engine.repair_samples(self.request)
        self.assertTrue(result['sample_library_installed'])
        self.assertFalse(json.loads(registry.read_text())['active']['offline-kit-samples']['index_pending'])

    def test_edited_samples_conflict_without_overwrite(self):
        sample = self.workspace/'knowledge/docs/offline-kit-sample/welcome.md';sample.write_text('User edits retained')
        self.assertTrue(self.engine.open(self.request)['sample_repair_needed'])
        before = inventory(self.workspace)
        with self.assertRaises(SetupError) as caught:self.engine.repair_samples(self.request)
        self.assertEqual(caught.exception.code,'sample_conflict')
        self.assertEqual(inventory(self.workspace),before)

    def test_repair_low_space_lock_and_stale_identity_preserve_every_file(self):
        before = inventory(self.workspace)
        with mock.patch('offline_kit.workspace_setup.os.fstatvfs',return_value=mock.Mock(f_bavail=0,f_frsize=1)):
            with self.assertRaises(SetupError) as caught:self.engine.repair_samples(self.request)
            self.assertEqual(caught.exception.code,'insufficient_space')
        with (self.workspace/'.setup.lock').open('r+') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with self.assertRaises(SetupError) as caught:self.engine.repair_samples(self.request)
            self.assertEqual(caught.exception.code,'workspace_busy')
        for key in ('expected_workspace_identity','expected_kit_id','expected_volume_uuid'):
            with self.subTest(key=key),self.assertRaises(SetupError):self.engine.repair_samples({**self.request,key:'different'})
            incomplete=dict(self.request);del incomplete[key]
            with self.assertRaises(SetupError):self.engine.repair_samples(incomplete)
        self.assertEqual(inventory(self.workspace),before)

    def test_corrupt_catalog_is_not_reset_or_called_incomplete_setup(self):
        (self.workspace/'index/catalog.sqlite').write_bytes(b'Corrupt derived catalog preserved')
        before = inventory(self.workspace)
        for operation in (self.engine.open,self.engine.repair_samples):
            with self.assertRaises(SetupError) as caught:operation(self.request)
            self.assertEqual(caught.exception.code,'catalog_needs_repair')
        self.assertEqual(inventory(self.workspace),before)

    def test_http_detected_disconnect_cancels_jobs_and_revokes_sessions_before_reconnect(self):
        from fastapi.testclient import TestClient
        from offline_kit.launcher_sessions import LauncherSessions
        from offline_kit.web import create_app
        static=self.base/'ui';static.mkdir();(static/'index.html').write_text('fixture')
        context=RuntimeContext(self.resources,self.workspace,self.base/'host',static,require_mount=False)
        started,finished=threading.Event(),threading.Event()
        def runner(kind,args,cancel,progress):
            started.set();cancelled=cancel.wait(3);finished.set();return not cancelled
        sessions=LauncherSessions(43123)
        app=create_app(runtime_context=context,launcher_sessions=sessions,job_runner=runner)
        with TestClient(app,base_url=sessions.origin) as client:
            token=sessions.handoff().split('#')[1]
            response=client.post('/launcher/exchange',json={'token':token},headers={'origin':sessions.origin})
            self.assertEqual(response.status_code,200)
            client.headers['Authorization'] = 'Bearer ' + response.json()['session_token']
            csrf=client.get('/api/session').json()['csrf_token']
            response=client.post('/api/jobs/index',json={'confirm':True},headers={'origin':sessions.origin,'x-csrf-token':csrf})
            self.assertEqual(response.status_code,202);self.assertTrue(started.wait(1))
            detached=self.parent/'Detached';self.workspace.rename(detached);self.workspace.mkdir()
            self.assertEqual(client.get('/api/health').status_code,503)
            self.assertTrue(finished.wait(1));self.assertTrue(sessions.closed)
            self.assertEqual(list(self.workspace.iterdir()),[])
            self.workspace.rmdir();detached.rename(self.workspace)
            self.assertEqual(client.get('/api/health').status_code,503)
            with self.assertRaises(RuntimeError):sessions.handoff()

    def test_unknown_database_journal_is_preserved_for_explicit_recovery(self):
        journal = self.workspace/'index/catalog.sqlite-journal'
        journal.write_bytes(b'Unknown interrupted database journal fixture')
        before = inventory(self.workspace)
        opened=self.engine.open(self.request)
        self.assertEqual(opened['recovery_status'],'catalog_recovery_required')
        self.assertEqual(opened['state'],'incomplete')
        with self.assertRaises(SetupError) as caught:self.engine.repair_samples(self.request)
        self.assertEqual(caught.exception.code,'catalog_needs_repair')
        self.assertEqual(inventory(self.workspace),before)

    def test_real_abrupt_transaction_recovery_preserves_committed_rows(self):
        database=self.workspace/'index/catalog.sqlite'
        with sqlite3.connect(database) as con:
            con.execute('CREATE TABLE retained_user_rows(id INTEGER PRIMARY KEY, value TEXT)')
            con.executemany('INSERT INTO retained_user_rows VALUES(?,?)',((i,'original'*512) for i in range(150)))
        program = """
import os,sqlite3,sys
con=sqlite3.connect(sys.argv[1]);con.execute('PRAGMA cache_size=3');con.execute('PRAGMA cache_spill=1');con.execute('PRAGMA synchronous=FULL')
con.execute('BEGIN IMMEDIATE');con.execute("UPDATE retained_user_rows SET value=?",('uncommitted'*512,));os._exit(0)
"""
        subprocess.run([sys.executable,'-c',program,str(database)],check=True,timeout=10)
        self.assertTrue((database.parent/'catalog.sqlite-journal').is_file())
        before=inventory(self.workspace)
        opened=self.engine.open(self.request)
        self.assertEqual(opened['recovery_status'],'catalog_recovery_required')
        self.assertEqual(inventory(self.workspace),before)
        with self.assertRaises(SetupError):self.engine.repair_samples({**self.request,'expected_volume_uuid':'wrong'})
        self.assertEqual(inventory(self.workspace),before)
        recovered=self.engine.repair_samples(self.request)
        self.assertEqual(recovered['state'],'ready')
        self.assertFalse(recovered['sample_repair_needed'])
        with sqlite3.connect(database) as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM retained_user_rows WHERE value=?',('original'*512,)).fetchone(),(150,))
        self.assertFalse((database.parent/'catalog.sqlite-journal').exists())

    def test_real_cold_journal_recovery_preserves_rows_and_user_version(self):
        database=self.workspace/'index/catalog.sqlite'
        with sqlite3.connect(database) as con:
            con.execute('CREATE TABLE retained_cold_rows(value TEXT)')
            con.executemany('INSERT INTO retained_cold_rows VALUES(?)', [('original'*512,)]*150)
            con.execute('PRAGMA user_version=27')
        original_database=database.read_bytes()
        program = """
import os,sqlite3,sys
con=sqlite3.connect(sys.argv[1]);con.execute('PRAGMA cache_spill=OFF')
con.execute('BEGIN IMMEDIATE');con.execute("UPDATE retained_cold_rows SET value=?",('uncommitted'*512,));os._exit(0)
"""
        subprocess.run([sys.executable,'-c',program,str(database)],check=True,timeout=10)
        journal=database.parent/'catalog.sqlite-journal'
        self.assertEqual(journal.read_bytes()[:12],b'\0'*12)
        self.assertEqual(database.read_bytes(),original_database)
        before=inventory(self.workspace)
        self.assertEqual(self.engine.open(self.request)['recovery_status'],'catalog_recovery_required')
        self.assertEqual(inventory(self.workspace),before)
        self.assertEqual(self.engine.repair_samples(self.request)['state'],'ready')
        self.assertFalse(journal.exists())
        with sqlite3.connect(database) as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM retained_cold_rows WHERE value=?',('original'*512,)).fetchone(),(150,))
            self.assertEqual(con.execute('PRAGMA user_version').fetchone(),(27,))

    def test_malformed_zero_header_is_preserved(self):
        journal=self.workspace/'index/catalog.sqlite-journal';journal.write_bytes(b'\0'*512)
        before=inventory(self.workspace)
        with self.assertRaises(SetupError) as caught:self.engine.repair_samples(self.request)
        self.assertEqual(caught.exception.code,'catalog_needs_repair')
        self.assertEqual(inventory(self.workspace),before)

    def test_recovery_rechecks_selection_after_progress_before_sqlite_open(self):
        # A known hot journal marker is enough to reach progress; the callback
        # simulates disappearance at that boundary and must prevent SQLite open.
        journal=self.workspace/'index/catalog.sqlite-journal'
        journal.write_bytes(bytes.fromhex('d9d505f920a163d7') + b'fixture')
        detached=self.parent/'Detached'
        def disconnect(phase,message):
            if phase == 'recover_catalog':
                self.workspace.rename(detached);self.workspace.mkdir()
        self.engine.progress=disconnect
        with mock.patch('offline_kit.workspace_setup.sqlite3.connect',side_effect=AssertionError('Must not reopen replacement')):
            with self.assertRaises(StorageError):self.engine.repair_samples(self.request)
        self.assertEqual(list(self.workspace.iterdir()),[])

    def test_real_wal_checkpoint_keeps_committed_rows(self):
        database=self.workspace/'index/catalog.sqlite'
        program = """
import os,sqlite3,sys
con=sqlite3.connect(sys.argv[1]);con.execute('PRAGMA journal_mode=WAL')
con.execute('CREATE TABLE retained_wal_rows(value TEXT)');con.execute("INSERT INTO retained_wal_rows VALUES('committed')");con.commit();os._exit(0)
"""
        subprocess.run([sys.executable,'-c',program,str(database)],check=True,timeout=10)
        before=inventory(self.workspace)
        self.assertEqual(self.engine.open(self.request)['recovery_status'],'catalog_recovery_required')
        self.assertEqual(inventory(self.workspace),before)
        self.assertEqual(self.engine.repair_samples(self.request)['state'],'ready')
        with sqlite3.connect(database) as con:
            self.assertEqual(con.execute('SELECT value FROM retained_wal_rows').fetchone(),('committed',))
            self.assertEqual(con.execute('PRAGMA journal_mode').fetchone(),('delete',))

    def test_running_selection_invalidation_is_permanent_after_restore(self):
        static=self.base/'ui';static.mkdir()
        context=RuntimeContext(self.resources,self.workspace,self.base/'host',static,require_mount=False)
        detached=self.parent/'Detached';self.workspace.rename(detached);self.workspace.mkdir()
        with self.assertRaises(StorageError):context.check_workspace()
        self.workspace.rmdir();detached.rename(self.workspace)
        with self.assertRaises(StorageError):context.check_workspace()
        with self.assertRaises(StorageError):context._guard.check()
        fresh=RuntimeContext(self.resources,self.workspace,self.base/'host',static,require_mount=False)
        fresh.check_workspace()


if __name__ == '__main__':unittest.main()

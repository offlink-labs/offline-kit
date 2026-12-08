"""Owned backend identity and writer-lock safeguards on disposable directories."""
import json
from pathlib import Path
import sys
import tempfile
import shutil
import threading
import unittest
import uuid
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.launcher_server import valid_request_id, workspace_lock
from offline_kit.runtime_context import RuntimeContext
from offline_kit.workspace_setup import WorkspaceSetup


class LauncherServerTests(unittest.TestCase):
    def test_native_uppercase_and_lowercase_request_ids(self):
        value = str(uuid.uuid4())
        self.assertTrue(valid_request_id(value))
        self.assertTrue(valid_request_id(value.upper()))
        for invalid in (None, [], {}, '', 'wrong', value.replace('-',''), '{'+value+'}'):
            self.assertFalse(valid_request_id(invalid))

    def test_exclusive_lock_and_changed_kit_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            resources = base/'resources'; resources.mkdir()
            static = resources/'ui';static.mkdir()
            parent = base/'ssd';parent.mkdir()
            setup = WorkspaceSetup(resources, require_mount=False,
                volume_inspector=lambda _: {'filesystem':'apfs','external':True,'volume_uuid':'FIXTURE','mount':str(parent)})
            plan = setup.inspect({'path':str(parent)})
            result = setup.create({'parent':str(parent),'name':'Kit','expected_parent_identity':plan['parent_identity']})
            context = RuntimeContext(resources,Path(result['workspace']),base/'host',static,require_mount=False)
            with workspace_lock(context,result['kit_id']):
                with self.assertRaises(BlockingIOError):
                    with workspace_lock(context,result['kit_id']):pass
                with self.assertRaises(Exception):setup.open({'path':result['workspace']})
            with workspace_lock(context,result['kit_id']):pass
            kit = Path(result['workspace'])/'kit.json';data=json.loads(kit.read_text());data['state']='incomplete';kit.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                with workspace_lock(context,result['kit_id']):pass
            data['state']='ready';data['kit_id']=str(uuid.uuid4());kit.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                with workspace_lock(context,result['kit_id']):pass

    def test_launcher_shutdown_cancels_owned_job_and_revokes_session(self):
        from fastapi.testclient import TestClient
        from offline_kit.web import create_app
        from offline_kit.launcher_sessions import LauncherSessions
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary).resolve()
            resources = base/'resources'; (resources/'config').mkdir(parents=True)
            repo = Path(__file__).resolve().parents[1]
            for name in ('app-metadata.json','library-packs.json'):
                shutil.copyfile(repo/'config'/name,resources/'config'/name)
            static=resources/'ui';static.mkdir();(static/'index.html').write_text('fixture')
            workspace=base/'workspace';workspace.mkdir();(workspace/'knowledge').mkdir()
            context=RuntimeContext(resources,workspace,base/'host',static,require_mount=False)
            started,finished=threading.Event(),threading.Event()
            def runner(kind,args,cancel,progress):
                started.set()
                cancelled=cancel.wait(3)
                finished.set()
                return not cancelled
            sessions=LauncherSessions(43123, reader_port=43124)
            app=create_app(runtime_context=context,launcher_sessions=sessions,job_runner=runner)
            with TestClient(app,base_url=sessions.origin) as client:
                token=sessions.handoff().split('#')[1]
                response = client.post('/launcher/exchange',json={'token':token},headers={'origin':sessions.origin})
                self.assertEqual(response.status_code,200)
                client.headers['Authorization'] = 'Bearer ' + response.json()['session_token']
                session = client.get('/api/session').json()
                csrf = session['csrf_token']
                self.assertEqual(session['reader_origin'], 'http://127.0.0.1:43124')
                self.assertEqual(client.post('/api/jobs/index',json={'confirm':True}).status_code,403)
                result=client.post('/api/jobs/index',json={'confirm':True},headers={'origin':sessions.origin,'x-csrf-token':csrf})
                self.assertEqual(result.status_code,202)
                self.assertTrue(started.wait(1))
                app.state.stop_launcher_jobs()
                self.assertEqual(client.get('/api/session').status_code,503)
            self.assertTrue(finished.is_set())
            self.assertTrue(sessions.closed)
            self.assertFalse((workspace/'runtime/ui/session.key').exists())


if __name__ == '__main__':unittest.main()

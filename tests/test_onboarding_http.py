"""Real sample catalog/preview responses drive the packaged walkthrough."""
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from fastapi.testclient import TestClient
from offline_kit.runtime_context import RuntimeContext
from offline_kit.web import create_app
from offline_kit.sample_library import SampleLibrary


class OnboardingHTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name).resolve();self.workspace=self.base/'workspace';self.workspace.mkdir()
        self.repo=Path(__file__).resolve().parents[1];self.static=self.base/'ui';self.static.mkdir()
        (self.static/'index.html').write_text('fixture')
        (self.workspace/'kit.json').write_text(json.dumps({'kit_id':str(uuid.uuid4()),'format_version':1,'state':'ready'}))
        self.context=RuntimeContext(self.repo,self.workspace,self.base/'host',self.static,require_mount=False)
        self.samples=SampleLibrary(self.repo,self.workspace,guard=self.context._guard,expected_identity=self.context._identity)
        self.samples.install()
        self.app=create_app(runtime_context=self.context,login_password='fixture')
        self.client=TestClient(self.app,base_url='http://127.0.0.1')
        self.client.headers['Authorization']='Basic '+base64.b64encode(b'kit:fixture').decode()
        self.client.__enter__();self.addCleanup(self.client.__exit__,None,None,None)
        self.csrf=self.client.get('/api/session').json()['csrf_token']
    def post(self,path,body):
        return self.client.post(path,json=body,headers={'origin':'http://127.0.0.1','x-csrf-token':self.csrf})
    def test_real_preview_unified_search_and_source_ack_persist(self):
        before=list(self.workspace.rglob('progress.json'))
        status=self.client.get('/api/onboarding').json()
        self.assertEqual(list(self.workspace.rglob('progress.json')),before)
        self.assertEqual(status['completed'],[])
        self.assertTrue(all(status['sample']['readiness'].values()))
        welcome=status['sample']['welcome_item_id'];packing=status['sample']['packing_item_id']
        self.assertEqual(self.client.post('/api/onboarding/events',json={'action':'skip'}).status_code,403)
        self.assertEqual(self.post('/api/onboarding/events',{'action':'read','proof':'invented'}).status_code,409)
        preview=self.client.get(f'/api/items/{welcome}/preview').json()
        self.assertIn('Welcome',preview['text'])
        self.assertEqual(self.post('/api/onboarding/events',{'action':'read','proof':preview['onboarding_evidence']['read']}).json()['completed'],['read'])
        results=self.client.get('/api/catalog',params={'q':'blue travel pouch','unified':'true'}).json()
        self.assertIn(packing,[x['id'] for x in results['items']])
        self.assertEqual(self.post('/api/onboarding/events',{'action':'search','proof':results['onboarding_evidence']['search']}).status_code,200)
        source=self.client.get(f'/api/items/{packing}').json()
        self.assertTrue(source['source_url'].startswith('bundled://'))
        self.assertEqual(source['license'],'AGPL-3.0-only')
        preview=self.client.get(f'/api/items/{packing}/preview').json()
        self.assertIn('blue travel pouch',preview['text'])
        self.assertEqual(self.post('/api/onboarding/events',{'action':'source','proof':preview['onboarding_evidence']['source']}).status_code,200)
        self.assertTrue(self.post('/api/onboarding/events',{'action':'finish'}).json()['finished'])
        from offline_kit.onboarding import Onboarding
        self.assertEqual(Onboarding(self.context).status()['completed'],['read','search','source'])
        self.assertTrue(self.post('/api/onboarding/events',{'action':'skip'}).json()['skipped'])
        self.assertEqual(self.post('/api/onboarding/events',{'action':'replay'}).json()['completed'],[])
    def test_changed_sample_does_not_mint_evidence_or_overwrite(self):
        state=self.client.get('/api/onboarding').json();welcome=state['sample']['welcome_item_id']
        path=next(d['path'] for d in state['sample']['documents'] if d['item_id']==welcome)
        file=self.workspace/path;file.write_text('Personal edits preserved')
        response=self.client.get(f'/api/items/{welcome}/preview')
        self.assertEqual(response.status_code,200);self.assertNotIn('onboarding_evidence',response.json())
        self.assertEqual(self.post('/api/onboarding/install',{}).status_code,409)
        self.assertEqual(file.read_text(),'Personal edits preserved')

    def test_catalog_limit_has_safe_message_preserves_progress(self):
        self.post('/api/onboarding/events', {'action':'skip'})
        before = {str(p.relative_to(self.workspace)):p.read_bytes() for p in self.workspace.rglob('*') if p.is_file()}
        with patch('offline_kit.sqlite_snapshot.MAX_SNAPSHOT_BYTES', 1):
            response = self.client.get('/api/onboarding')
        self.assertEqual(response.status_code, 409)
        detail = response.json()['detail']
        self.assertEqual(detail['code'], 'catalog_too_large')
        self.assertIn('64 MiB', detail['message'])
        self.assertNotIn(str(self.workspace), detail['message'])
        self.assertEqual(before, {str(p.relative_to(self.workspace)):p.read_bytes() for p in self.workspace.rglob('*') if p.is_file()})

"""Walkthrough evidence and durable progress use only isolated workspace fixtures."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.onboarding import Onboarding, OnboardingError, STATE_PATH
from offline_kit.runtime_context import RuntimeContext


class Samples:
    def __init__(self, *args, **kwargs):
        self.value = {'version':'1', 'installed':True, 'files_verified':True,
                      'reading_available':True, 'search_checked':True, 'receipt_id':'fixture-receipt',
                      'welcome_id':1, 'packing_id':2, 'query':'blue travel pouch', 'documents':[
            {'id':'welcome','item_id':1,'path':'knowledge/docs/welcome.md','source_reference':'bundled:welcome',
             'license':'AGPL-3.0-only','sha256':hashlib.sha256(b'Welcome').hexdigest()},
            {'id':'packing','item_id':2,'path':'knowledge/docs/packing.md','source_reference':'bundled:packing',
             'license':'AGPL-3.0-only','sha256':hashlib.sha256(b'blue travel pouch').hexdigest()}]}
    def status(self):return copy.deepcopy(self.value)
    def install(self,checkpoint=None):
        if checkpoint:checkpoint("fixture")
        return self.status()


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        base=Path(self.tmp.name).resolve();self.workspace=base/'ssd';self.workspace.mkdir()
        resources=base/'resources';resources.mkdir();static=base/'ui';static.mkdir()
        self.kit_id=str(uuid.uuid4())
        (self.workspace/'kit.json').write_text(json.dumps({'kit_id':self.kit_id,'state':'ready','format_version':1}))
        self.context=RuntimeContext(resources,self.workspace,base/'host',static,require_mount=False)
        self.now=100
        self.service=self.new_service()
        self.welcome={'id':1,'path':'knowledge/docs/welcome.md','source_url':'bundled:welcome','source_version':'1','license':'AGPL-3.0-only'}
        self.packing={'id':2,'path':'knowledge/docs/packing.md','source_url':'bundled:packing','source_version':'1','license':'AGPL-3.0-only'}
    def new_service(self):
        return Onboarding(self.context,sample_factory=Samples,clock=lambda:self.now)
    def read(self):
        proof=self.service.preview_evidence(self.welcome,'Welcome')['read']
        return self.service.event('read',proof)
    def search(self):
        proof=self.service.search_evidence('blue travel pouch',[self.packing])['search']
        return self.service.event('search',proof)
    def source(self):
        proof=self.service.preview_evidence(self.packing,'blue travel pouch')['source']
        return self.service.event('source',proof)

    def test_read_only_status_and_real_response_proof_required(self):
        self.assertEqual(self.service.status()['completed'],[])
        self.assertFalse((self.workspace/'runtime').exists())
        with self.assertRaises(OnboardingError):self.service.event('read','not-a-proof')
        self.assertEqual(self.service.preview_evidence(self.welcome,'fabricated'),{})
        self.assertEqual(self.service.search_evidence('blue travel pouch',[self.welcome]),{})
        self.assertEqual(self.service.search_evidence('unrelated',[self.packing]),{})
        self.assertEqual(self.service.preview_evidence({**self.packing,'license':'unknown'},'blue travel pouch'),{})
        self.assertEqual(self.read()['completed'],['read'])

    def test_order_expiry_replay_and_receipt_binding(self):
        token=self.service.search_evidence('blue travel pouch',[self.packing])['search']
        with self.assertRaises(OnboardingError):self.service.event('search',token)
        token=self.service.preview_evidence(self.welcome,'Welcome')['read'];self.now+=601
        with self.assertRaises(OnboardingError):self.service.event('read',token)
        token=self.service.preview_evidence(self.welcome,'Welcome')['read']
        self.service.samples.value['receipt_id']='different'
        with self.assertRaises(OnboardingError):self.service.event('read',token)
        token=self.service.preview_evidence(self.welcome,'Welcome')['read']
        self.service.event('replay')
        with self.assertRaises(OnboardingError):self.service.event('read',token)

    def test_restart_skip_replay_finish_and_no_persisted_tokens(self):
        self.read();self.search();self.source()
        self.assertTrue(self.service.event('finish')['finished'])
        fresh=self.new_service();self.assertEqual(fresh.status()['completed'],['read','search','source'])
        self.assertTrue(fresh.status()['finished'])
        fresh.event('skip');self.assertTrue(self.new_service().status()['skipped'])
        fresh.event('replay');self.assertEqual(self.new_service().status()['completed'],[])
        with self.assertRaises(OnboardingError):fresh.event('finish')
        proof=fresh.preview_evidence(self.welcome,'Welcome')['read'];fresh.event('read',proof)
        raw=(self.workspace/STATE_PATH).read_text();self.assertNotIn(proof,raw)
        self.assertEqual(fresh.event('read',proof)['completed'],['read'])

    def test_changed_kit_or_sample_version_does_not_inherit_progress(self):
        self.read();self.service.samples.value['version']='2'
        self.assertEqual(self.service.status()['completed'],[])
        self.service.samples.value['version']='1'
        kit=json.loads((self.workspace/'kit.json').read_text());kit['kit_id']=str(uuid.uuid4())
        (self.workspace/'kit.json').write_text(json.dumps(kit))
        self.assertEqual(self.service.status()['completed'],[])

    def test_readiness_does_not_follow_progress_and_changed_sample_refuses_ack(self):
        self.read();self.search();self.source()
        self.service.samples.value['files_verified']=False
        self.assertFalse(self.service.status()['sample']['readiness']['files_verified'])
        self.assertEqual(self.service.preview_evidence(self.welcome,'Welcome'),{})
        with self.assertRaises(OnboardingError):self.service.event('finish')

    def test_progress_symlink_is_rejected_without_target_write(self):
        parent=self.workspace/'runtime/onboarding';parent.mkdir(parents=True)
        outside=Path(self.tmp.name)/'outside';outside.write_text('preserve')
        (parent/'progress.json').symlink_to(outside)
        with self.assertRaises((ValueError,OSError)):self.service.status()
        self.assertEqual(outside.read_text(),'preserve')

    def test_failed_persistence_keeps_proof_retryable(self):
        proof=self.service.preview_evidence(self.welcome,'Welcome')['read']
        with mock.patch.object(self.service.store,'write',side_effect=OSError('fixture write failure')):
            with self.assertRaises(OSError):self.service.event('read',proof)
        self.assertEqual(self.service.event('read',proof)['completed'],['read'])

    def test_malformed_progress_and_bool_kit_version_fail_closed(self):
        self.service.store.write(STATE_PATH,{'kit_id':self.kit_id,'version':1,'sample_version':'1',
            'receipt_id':'fixture-receipt','completed':'read','skipped':False,'finished':False})
        with self.assertRaises(OnboardingError):self.service.status()
        self.service.store.write(STATE_PATH,{'kit_id':self.kit_id,'version':True,'sample_version':'1',
            'receipt_id':'fixture-receipt','completed':[],'skipped':False,'finished':False})
        with self.assertRaises(OnboardingError):self.service.status()
        kit=json.loads((self.workspace/'kit.json').read_text());kit['format_version']=True
        (self.workspace/'kit.json').write_text(json.dumps(kit))
        with self.assertRaises(OnboardingError):self.service.status()

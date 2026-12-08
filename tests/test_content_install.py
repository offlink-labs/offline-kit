"""Phase 2 acceptance: synthetic transfers and crash recovery on fake SSD roots."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from offline_kit.content_catalog import migrate_catalog, CatalogError
from offline_kit.content_plans import build_plan, legacy_view, validate_plan
from offline_kit.content_install import InstallStore, install_plan, recover_projection, BASE, object_path
from scripts.storage import WorkspaceGuard
spec=importlib.util.spec_from_file_location('phase2_library',ROOT/'scripts/library.py')
library=importlib.util.module_from_spec(spec);spec.loader.exec_module(library)


class Response(io.BytesIO):
    status=200
    def __init__(self, url, body):
        super().__init__(body);self.url=url;self.headers={'Content-Length':str(len(body)),'ETag':'fixture'}
    def geturl(self): return self.url


class ContentInstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.old=(library.ROOT,library.MOUNT_ROOT,library.STATEFILE,library.MANIFEST)
        library.ROOT=library.MOUNT_ROOT=self.root;library.STATEFILE=self.root/'index/library-state.json'
        library.MANIFEST=self.root/'config/library-packs.json'
        self.guard=WorkspaceGuard(self.root,require_mount=False)
        self.store=InstallStore(self.root,self.guard)
        self.bodies={'https://example.invalid/one':b'first reference', 'https://example.invalid/two':b'second reference'}
        self.old_manifest={'schema_version':2,'packs':[{'id':'reference','description':'Fixture pack'}],
            'sources':[{'id':name,'pack':'reference','connector':'direct_https','source_url':url,
                        'destination':f'knowledge/reference/{name}.txt','format':'txt','max_bytes':1000,
                        'estimated_bytes':100,'refresh_days':1,'license':'Fixture license','notice':'Original credit notice'}
                       for name,url in zip(('one','two'),self.bodies)]}
        self.catalog=migrate_catalog(self.old_manifest)
        self.calls=[]
        def request(asset,headers):
            self.calls.append((asset['url'],dict(headers)))
            body=self.bodies[asset['url']]
            if isinstance(body,BaseException):raise body
            return Response(asset['url'],body)
        self.network=patch.object(library,'_request',side_effect=request);self.network.start()

    def tearDown(self):
        self.network.stop()
        library.ROOT,library.MOUNT_ROOT,library.STATEFILE,library.MANIFEST=self.old
        self.tmp.cleanup()

    def plan(self, catalog=None, **kwargs):
        return build_plan(catalog or self.catalog,[{'id':'reference'}],**kwargs)

    def install(self, plan=None, **kwargs):
        with self.store.locked():
            return install_plan(self.store,plan or self.plan(),library,**kwargs)

    def test_plan_is_pure_frozen_and_detects_tampering(self):
        plan=self.plan();self.assertFalse((self.root/'runtime').exists())
        original=copy.deepcopy(plan)
        self.catalog['documents'][0]['notice']='new notice'
        self.assertEqual(plan,original)
        tampered=copy.deepcopy(plan);tampered['assets'][0]['destination']='knowledge/evil.txt'
        with self.assertRaisesRegex(CatalogError,'modified'):validate_plan(tampered)
        self.assertEqual(legacy_view(plan['catalog']),self.old_manifest)

    def test_install_freezes_attribution_and_preserves_paths(self):
        plan=self.plan();result=self.install(plan)
        self.assertEqual(result['state'],'completed');self.assertEqual(len(self.calls),2)
        receipt=self.store.receipt(result['receipt_id'])
        self.assertTrue(receipt['complete']);self.assertEqual(receipt['catalog_release'],plan['catalog']['release']['id'])
        for source in self.old_manifest['sources']:
            self.assertEqual((self.root/source['destination']).read_bytes(),self.bodies[source['source_url']])
        credits=self.root/f'{BASE}/receipts/{receipt["id"]}/SOURCES.md'
        self.assertIn('Original credit notice',credits.read_text())
        self.catalog['documents'][0]['notice']='replacement notice'
        self.assertNotIn('replacement notice',credits.read_text())
        self.assertEqual(len(library.load_state()['assets']),2)
        self.assertTrue(self.store.registry()['active']['reference']['index_pending'])

    def test_retry_reuses_verified_files_without_network(self):
        self.install();self.calls.clear()
        self.assertEqual(self.install()['state'],'completed');self.assertEqual(self.calls,[])

    def test_shared_packs_and_assets_transfer_once(self):
        catalog=copy.deepcopy(self.catalog);other=copy.deepcopy(catalog['packs'][0]);other['id']='other';other.pop('legacy_pack_id');catalog['packs'].append(other)
        plan=build_plan(catalog,[{'id':'reference'},{'id':'other'}])
        self.assertEqual(len(plan['assets']),2)
        result=self.install(plan)
        self.assertEqual(result['state'],'completed');self.assertEqual(len(self.calls),2)
        self.assertEqual(set(self.store.registry()['active']),{'reference','other'})

    def test_native_pinned_bytes_shared_between_distinct_records(self):
        catalog=copy.deepcopy(self.catalog)
        for asset in catalog['assets']:
            asset.pop('legacy');asset['sha256']=hashlib.sha256(b'first reference').hexdigest();asset['bytes']=len(b'first reference')
        self.bodies['https://example.invalid/two']=b'first reference'
        plan=self.plan(catalog);self.assertEqual(plan['max_bytes'],1000)
        result=self.install(plan)
        self.assertEqual(result['state'],'completed');self.assertEqual(len(self.calls),1)
        results=list(result['assets'].values());self.assertEqual(results[0]['result']['local_path'],results[1]['result']['local_path'])

    def test_failed_required_asset_does_not_activate_and_retry_keeps_completed_asset(self):
        self.bodies['https://example.invalid/two']=RuntimeError('synthetic failure')
        plan=self.plan();result=self.install(plan)
        self.assertEqual(result['state'],'failed');self.assertEqual(self.store.registry()['active'],{})
        self.assertFalse((self.root/'knowledge/reference/one.txt').exists())
        self.bodies['https://example.invalid/two']=b'second reference';self.calls.clear()
        result=self.install(plan);self.assertEqual(result['state'],'completed')
        self.assertEqual([url for url,_ in self.calls],['https://example.invalid/two'])

    def test_optional_failure_is_partial_and_can_be_retried(self):
        self.catalog['packs'][0]['documents'][1]['required']=False
        plan=self.plan();self.bodies['https://example.invalid/two']=RuntimeError('optional failure')
        result=self.install(plan)
        self.assertEqual(result['state'],'partial');self.assertIn('reference',self.store.registry()['active'])
        receipt=self.store.receipt(result['receipt_id']);self.assertFalse(receipt['complete'])
        self.assertEqual(len(receipt['ready_documents']),1)
        self.bodies['https://example.invalid/two']=b'second reference';self.calls.clear()
        self.assertEqual(self.install(plan)['state'],'completed')
        self.assertEqual([url for url,_ in self.calls],['https://example.invalid/two'])

    def test_skip_optional_excludes_transfer(self):
        self.catalog['packs'][0]['documents'][1]['required']=False
        plan=self.plan(include_optional=False)
        self.assertEqual(len(plan['assets']),1)
        self.assertEqual(self.install(plan)['state'],'completed');self.assertEqual(len(self.calls),1)

    def test_adopts_legacy_state_without_network_or_moving_original(self):
        state={'assets':{}}
        for source in self.old_manifest['sources']:
            path=self.root/source['destination'];path.parent.mkdir(parents=True,exist_ok=True)
            body=self.bodies[source['source_url']];path.write_bytes(body)
            state['assets'][source['id']]={'path':source['destination'],'sha256':hashlib.sha256(body).hexdigest(),'bytes':len(body)}
        (self.root/'index').mkdir();library.STATEFILE.write_text(json.dumps(state))
        result=self.install();self.assertEqual(result['state'],'completed');self.assertEqual(self.calls,[])
        self.assertTrue(all(item['result']['legacy_adopted'] for item in result['assets'].values()))

    def test_corrupt_adopted_file_is_preserved(self):
        path=self.root/'knowledge/reference/one.txt';path.parent.mkdir(parents=True);path.write_bytes(b'changed')
        (self.root/'index').mkdir();library.STATEFILE.write_text(json.dumps({'assets':{'one':{'sha256':'a'*64}}}))
        result=self.install();self.assertEqual(result['state'],'failed');self.assertEqual(path.read_bytes(),b'changed')

    def test_new_edition_failure_and_success_preserve_previous_bytes(self):
        first=self.install();old_receipt=self.store.receipt(first['receipt_id'])
        updated=copy.deepcopy(self.old_manifest);updated['sources'][0]['version']='second'
        self.bodies['https://example.invalid/one']=b'new version'
        self.bodies['https://example.invalid/two']=RuntimeError('unneeded: existing asset reused')
        newer=migrate_catalog(updated)
        second=self.install(self.plan(newer));self.assertEqual(second['state'],'completed')
        old_entry=next(v for v in old_receipt['assets'].values() if v['entry']['asset']['id']=='one')
        self.assertEqual((self.root/old_entry['result']['local_path']).read_bytes(),b'first reference')
        self.assertEqual((self.root/'knowledge/reference/one.txt').read_bytes(),b'new version')
        third=copy.deepcopy(updated);third['sources'][0]['version']='third';self.bodies['https://example.invalid/one']=RuntimeError('failed new edition')
        failure=self.install(self.plan(migrate_catalog(third)));self.assertEqual(failure['state'],'failed')
        self.assertEqual(self.store.registry()['active']['reference']['receipt_id'],second['receipt_id'])
        self.assertEqual((self.root/'knowledge/reference/one.txt').read_bytes(),b'new version')

    def test_hash_and_exact_size_mismatch_never_activate(self):
        for kind in ('sha256','bytes'):
            with self.subTest(kind=kind):
                catalog=copy.deepcopy(self.catalog);asset=catalog['assets'][0]
                if kind=='sha256':asset['sha256']='a'*64
                else:asset['bytes']=999
                result=self.install(self.plan(catalog));self.assertEqual(result['state'],'failed')
                self.assertEqual(self.store.registry()['active'],{})

    def test_cancel_during_transfer_and_retry_after_restart(self):
        plan=self.plan();cancelled=False
        def point(name):
            nonlocal cancelled
            if name=='after_object':cancelled=True
        result=self.install(plan,cancel=lambda:cancelled,checkpoint=point)
        self.assertEqual(result['state'],'cancelled');self.assertEqual(self.store.registry()['active'],{})
        self.store=InstallStore(self.root,self.guard);self.calls.clear()
        saved=self.store.plan(plan['id']);result=self.install(saved)
        self.assertEqual(result['state'],'completed')
        self.assertEqual([url for url,_ in self.calls],['https://example.invalid/two'])

    def test_crash_before_activation_can_resume_offline(self):
        def crash(name):
            if name=='before_activation':raise RuntimeError('crash before commit')
        plan=self.plan()
        with self.assertRaisesRegex(RuntimeError,'crash'):self.install(plan,checkpoint=crash)
        self.assertEqual(self.store.registry()['active'],{})
        self.calls.clear();self.assertEqual(self.install(plan)['state'],'completed');self.assertEqual(self.calls,[])

    def test_crash_after_activation_recovers_projection_offline(self):
        def crash(name):
            if name=='after_activation':raise RuntimeError('crash after commit')
        plan=self.plan()
        with self.assertRaisesRegex(RuntimeError,'crash'):self.install(plan,checkpoint=crash)
        self.calls.clear()
        with self.store.locked():result=recover_projection(self.store,plan['id'],library)
        self.assertEqual(result['state'],'completed');self.assertEqual(self.calls,[])
        self.assertEqual((self.root/'knowledge/reference/one.txt').read_bytes(),b'first reference')

    def test_registry_commit_before_journal_write_recovers(self):
        original=self.store.write
        def write(path,value,**kwargs):
            original(path,value,**kwargs)
            if path==f'{BASE}/registry.json':raise RuntimeError('power loss after commit')
        plan=self.plan()
        with patch.object(self.store,'write',side_effect=write), self.assertRaises(RuntimeError):self.install(plan)
        with self.store.locked():result=recover_projection(self.store,plan['id'],library)
        self.assertEqual(result['state'],'completed')

    def test_insufficient_budget_storage_and_lock_fail_before_transfer(self):
        with self.assertRaisesRegex(CatalogError,'budget'):self.install(max_bytes=1)
        with patch('offline_kit.content_install.shutil.disk_usage') as usage:
            usage.return_value.free=1
            with self.assertRaisesRegex(CatalogError,'storage'):self.install()
        with self.store.locked():
            with self.assertRaisesRegex(CatalogError,'Another'):
                with self.store.locked():pass
        self.assertEqual(self.calls,[])

    def test_changed_destinations_are_not_overwritten_by_projection(self):
        first=self.install();path=self.root/'knowledge/reference/one.txt';path.write_bytes(b'user edit')
        with self.assertRaisesRegex(CatalogError,'preserved'):self.install()
        self.assertEqual(path.read_bytes(),b'user edit')

    def test_same_catalog_release_cannot_change_attribution(self):
        self.install();changed=copy.deepcopy(self.catalog);changed['documents'][0]['notice']='changed'
        with self.assertRaisesRegex(CatalogError,'identity'):self.install(self.plan(changed))

    def test_symlink_store_is_rejected(self):
        outside=self.root/'outside';outside.mkdir();(self.root/'runtime').mkdir();(self.root/'runtime/content').symlink_to(outside,target_is_directory=True)
        with self.assertRaises(OSError):self.install()
        self.assertEqual(list(outside.iterdir()),[])

    def test_plan_persists_and_ignores_changed_catalog_file(self):
        plan=self.plan()
        with self.store.locked():self.store.save_plan(plan)
        self.catalog['assets'][0]['download_url']='https://evil.invalid/changed'
        result=self.install(self.store.plan(plan['id']))
        self.assertEqual(result['state'],'completed')
        self.assertEqual([url for url,_ in self.calls],list(self.bodies))

    def test_safe_range_resume_after_interrupted_response(self):
        plan=self.plan();body=self.bodies['https://example.invalid/one'];headers_seen=[]
        class Interrupted(Response):
            def read(self,size=-1):
                if self.tell():raise KeyboardInterrupt('fixture interruption')
                return super().read(5)
        count=0
        def request(asset,headers):
            nonlocal count
            if asset['url'].endswith('/one'):
                count+=1;headers_seen.append(headers)
                if count==1:return Interrupted(asset['url'],body)
                response=Response(asset['url'],body[5:]);response.status=206
                response.headers['Content-Range']=f'bytes 5-{len(body)-1}/{len(body)}'
                return response
            return Response(asset['url'],self.bodies[asset['url']])
        with patch.object(library,'_request',side_effect=request):
            self.assertEqual(self.install(plan)['state'],'cancelled')
            self.assertEqual(self.install(plan)['state'],'completed')
        self.assertEqual(headers_seen[1]['Range'],'bytes=5-')
        self.assertEqual(headers_seen[1]['If-Range'],'fixture')

    def test_legacy_update_retains_previous_object_and_uses_conditional_request(self):
        first=self.install();old_receipt=self.store.receipt(first['receipt_id'])
        registry=self.store.registry()
        for result in registry['assets'].values():result['checked_at']=0
        with self.store.locked():self.store.write(f'{BASE}/registry.json',registry)
        self.bodies['https://example.invalid/one']=b'updated first reference';self.calls.clear()
        updated=self.install(self.plan(mode='update',cycle='fixture-refresh'))
        self.assertEqual(updated['state'],'completed')
        self.assertEqual(self.calls[0][1]['If-None-Match'],'fixture')
        self.assertEqual((self.root/'knowledge/reference/one.txt').read_bytes(),b'updated first reference')
        old=next(v['result'] for v in old_receipt['assets'].values() if v['entry']['asset']['id']=='one')
        self.assertEqual((self.root/old['local_path']).read_bytes(),b'first reference')

    def test_crash_between_file_publication_and_transfer_state_recovers(self):
        plan=self.plan();original=self.store.write;crashed=False
        class PowerLoss(BaseException):pass
        def write(path,value,**kwargs):
            nonlocal crashed
            if '/transfers/' in path and any(v.get('download_status')=='VERIFIED' for v in value.get('assets',{}).values()) and not crashed:
                crashed=True;raise PowerLoss()
            return original(path,value,**kwargs)
        with patch.object(self.store,'write',side_effect=write),self.assertRaises(PowerLoss):self.install(plan)
        self.calls.clear()
        self.assertEqual(self.install(plan)['state'],'completed')
        self.assertEqual([url for url,_ in self.calls],['https://example.invalid/two'])

    def test_saved_plan_cli_does_not_require_source_registry(self):
        plan=self.plan()
        with self.store.locked():self.store.save_plan(plan)
        with patch('sys.argv',['library.py','download','--plan-id',plan['id']]),patch.object(library,'WorkspaceGuard',return_value=self.guard):
            self.assertEqual(library.main(),0)
        self.assertFalse(library.MANIFEST.exists())

    def test_saved_plan_respects_new_reviewed_digest_when_registry_is_available(self):
        plan = self.plan()
        with self.store.locked():
            self.store.save_plan(plan)
        catalog = copy.deepcopy(self.old_manifest)
        catalog['sources'][0]['reviewed_sha256'] = hashlib.sha256(self.bodies['https://example.invalid/one']).hexdigest()
        library.MANIFEST.parent.mkdir()
        library.MANIFEST.write_text(json.dumps(catalog))
        with patch('sys.argv', ['library.py', 'download', '--plan-id', plan['id']]), \
                patch.object(library, 'WorkspaceGuard', return_value=self.guard):
            self.assertEqual(library.main(), 1)
        self.assertEqual(self.calls, [])

    def test_pack_edition_cannot_change_across_catalog_releases(self):
        self.install();changed=copy.deepcopy(self.catalog)
        changed['release']['id']='another-release';changed['documents'][0]['notice']='new metadata'
        with self.assertRaisesRegex(CatalogError,'pack edition'):self.install(self.plan(changed))

    def test_representation_selection_validates_parts_and_avoids_alternate_download(self):
        value=json.loads((ROOT/'tests/fixtures/content/multi-document-v3.json').read_text())
        plan=build_plan(value,[{'id':'reference'}],choices={'guide@2026-01':[1]})
        self.assertNotIn('guide',[e['asset']['id'] for e in plan['assets']])
        self.assertIn('guide-pdf',[e['asset']['id'] for e in plan['assets']])
        with self.assertRaises(CatalogError):build_plan(value,[{'id':'reference'}],choices={'guide@2026-01':[0,1]})
        with self.assertRaises(CatalogError):build_plan(value,[{'id':'reference'}],choices={'unknown@edition':[0]})

    def test_failed_digest_retry_discards_invalid_partial(self):
        catalog=copy.deepcopy(self.catalog)
        good=self.bodies['https://example.invalid/one']
        catalog['assets'][0]['sha256']=hashlib.sha256(good).hexdigest()
        self.bodies['https://example.invalid/one']=b'incorrect complete response'
        plan=self.plan(catalog);self.assertEqual(self.install(plan)['state'],'failed')
        self.bodies['https://example.invalid/one']=good;self.calls.clear()
        self.assertEqual(self.install(plan)['state'],'completed')
        self.assertNotIn('Range',self.calls[0][1])

    def test_completed_update_plan_never_refreshes_again(self):
        plan=self.plan(mode='update',cycle='one-refresh')
        first=self.install(plan)
        registry=self.store.registry()
        for result in registry['assets'].values():result['checked_at']=0
        with self.store.locked():self.store.write(f'{BASE}/registry.json',registry)
        self.calls.clear();self.bodies['https://example.invalid/one']=b'changed upstream later'
        second=self.install(plan)
        self.assertEqual(second['receipt_id'],first['receipt_id']);self.assertEqual(self.calls,[])
        self.assertEqual((self.root/'knowledge/reference/one.txt').read_bytes(),b'first reference')


if __name__=='__main__':unittest.main()

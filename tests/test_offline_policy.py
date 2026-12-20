"""Shared capability boundary and unavailable-native-provider regressions."""
import json
import os
import socket
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.offline_policy import BackendNetworkGuard, OfflinePolicy, NativeEnforcementUnavailable, require_native_browser_enforcement
from fastapi.testclient import TestClient
from offline_kit.web import create_app

ROOT=Path(__file__).resolve().parents[1]


class OfflinePolicyTests(unittest.TestCase):
    def setUp(self): self.policy=OfflinePolicy()

    def test_local_routes_remain_available(self):
        for method,path in [('GET','/'),('HEAD','/reader'),('GET','/api/runtime'),
                            ('POST','/api/chat'),('POST','/api/knowledge-index/apply'),
                            ('GET','/api/music/tracks/demo/audio'),('GET','/api/maps/regions/demo/region.pmtiles')]:
            with self.subTest(path=path):self.assertTrue(self.policy.route_allowed(method,path))

    def test_online_handoffs_unknown_and_encoded_routes_are_denied(self):
        for method,path in [('POST','/api/google/connect'),('POST','/api/items/1/google/upload'),
                ('POST','/api/items/1/open'),('POST','/api/jobs/download'),
                ('POST','/api/jobs/signed-download'),('POST','/api/maps/search/regions/demo/update'),
                ('POST','/api/maps/downloads/demo/standard/install'),('POST','/api/discover/preview'),
                ('POST','/api/repositories/clone'),('POST','/api/repositories/open'),
                ('POST','/api/runtime/start-chat'),('POST','/api/onboarding/install'),
                ('GET','/api/future-network-operation'),('GET','/api/runtime/'),
                ('GET','/assets/../api/jobs/download'),('GET','/assets/%2e%2e/test'),
                ('GET','/api//runtime'),('POST','/api/maps/regions/demo/install')]:
            with self.subTest(path=path):self.assertFalse(self.policy.route_allowed(method,path))

    def test_browser_routes_require_exact_local_destination(self):
        ports=(42001,42002)
        self.assertTrue(self.policy.browser_request_allowed('GET','http://127.0.0.1:42001/api/health',ports))
        for url in ['https://example.invalid/','http://127.0.0.1:42003/',
                    'http://localhost:42001/','http://[::1]:42001/',
                    'http://name@127.0.0.1:42001/','http://127.0.0.1:invalid/',
                    'http://127.0.0.1:42001/api/future-online-api']:
            with self.subTest(url=url):self.assertFalse(self.policy.browser_request_allowed('GET',url,ports))

    def test_network_roles_and_protocols_fail_closed(self):
        self.assertTrue(self.policy.destination_allowed('backend','127.0.0.1',42003,'tcp',{'model':42003}))
        for role,host,port,transport,bindings in [
                ('browser','127.0.0.1',42003,'tcp',{'model':42003}),
                ('backend','127.0.0.1',42003,'udp',{'model':42003}),
                ('backend','192.0.2.1',42003,'tcp',{'model':42003}),
                ('model','::1',42003,'tcp',{'runner':42003}),
                ('unknown','127.0.0.1',42003,'tcp',{'model':42003}),
                ('backend','127.0.0.1',True,'tcp',{'model':True}),
                ('backend','127.0.0.1',42003,'tcp',{})]:
            self.assertFalse(self.policy.destination_allowed(role,host,port,transport,bindings))

    def test_backend_guard_denies_tcp_udp_dns_and_missing_endpoint(self):
        endpoint=Mock(port=42003)
        guard=BackendNetworkGuard(self.policy,lambda:endpoint)
        guard('socket.connect',(Mock(type=socket.SOCK_STREAM),('127.0.0.1',42003)))
        for event,args in [
                ('socket.connect',(Mock(type=socket.SOCK_STREAM),('127.0.0.1',42004))),
                ('socket.connect',(Mock(type=socket.SOCK_STREAM),('192.0.2.1',42003))),
                ('socket.sendto',(Mock(type=socket.SOCK_DGRAM),('127.0.0.1',42003))),
                ('socket.getaddrinfo',('example.invalid',443))]:
            with self.subTest(event=event):
                with self.assertRaises(PermissionError):guard(event,args)
        with self.assertRaises(PermissionError):
            BackendNetworkGuard(self.policy,lambda:None)('socket.connect',
                (Mock(type=socket.SOCK_STREAM),('127.0.0.1',42003)))

    def test_sendmsg_is_denied_without_delivery_to_unrelated_listener(self):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as receiver:
            receiver.bind(('127.0.0.1',0));receiver.settimeout(.2)
            for connected in (False,True):
                code = (
                    'import socket,sys;from types import SimpleNamespace;'
                    'sys.path.insert(0,sys.argv[1]);'
                    'from offline_kit.offline_policy import OfflinePolicy,BackendNetworkGuard;'
                    's=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);'
                    'destination=("127.0.0.1",int(sys.argv[2]));'
                    + ('s.connect(destination);' if connected else '') +
                    'sys.addaudithook(BackendNetworkGuard(OfflinePolicy(),lambda:None));\n'
                    'try:\n s.sendmsg([b"fixture"],[],0,'+('None' if connected else 'destination')+')\n'
                    'except PermissionError:\n print("denied")\n'
                    'else:\n raise AssertionError("sendmsg escaped policy")\n')
                result=subprocess.run([sys.executable,'-IB','-c',code,str(ROOT/'src'),
                    str(receiver.getsockname()[1])],capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(result.stdout.strip(),'denied')
                with self.assertRaises(TimeoutError):receiver.recv(16)

    def test_backend_profile_matches_shared_policy(self):
        self.assertEqual((ROOT/'tools/offline-mode/loopback.sb').read_text(),self.policy.sandbox_profile())

    def test_native_enforcement_cannot_be_enabled_by_environment(self):
        with patch.dict(os.environ,{'OFFLINK_NATIVE_FILTER_ACTIVE':'1','OFFLINK_OFFLINE_MODE':'1'}):
            with self.assertRaises(NativeEnforcementUnavailable):require_native_browser_enforcement()

    def test_browser_entry_refuses_start_before_playwright_or_children(self):
        # Isolated mode excludes installed user packages. The native gate must
        # execute before Playwright import or any fixture/model/profile creation.
        with tempfile.TemporaryDirectory() as home:
            result=subprocess.run([sys.executable,'-IBS',str(ROOT/'tools/offline-mode/browser.py'),
                'offline-kit','--fixture-root',home],env={**os.environ,'HOME':home,
                'OFFLINK_NATIVE_FILTER_ACTIVE':'1'},capture_output=True,text=True,timeout=10)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('No browser or model session was started',result.stderr)
            self.assertNotIn('Traceback',result.stderr)
            self.assertEqual(list(Path(home).iterdir()),[])

    def test_full_browser_harness_records_blocked_before_copying_models(self):
        with tempfile.TemporaryDirectory() as temporary:
            output=Path(temporary)/'result.json'
            result=subprocess.run([sys.executable,'-IBS',str(ROOT/'tests/ui/check_offline_mode_lifecycle.py'),
                '--model-store',str(Path(temporary)/'absent'), '--output',str(output)],
                capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,2,result.stderr)
            record=json.loads(output.read_text())
            self.assertEqual(record['status'],'blocked')
            self.assertEqual(record['scenarios'],[])
            self.assertNotIn('Traceback',result.stderr)

    def test_capability_boundary_denies_before_new_or_existing_handlers(self):
        with tempfile.TemporaryDirectory() as home:
            root=Path(home)
            app=create_app(root,login_password='fixture-only',offline_policy=self.policy)
            invoked=Mock()
            @app.post('/api/future-network-operation')
            def future():invoked();return {'unexpected':True}
            with TestClient(app,base_url='http://127.0.0.1') as client:
                client.auth=('kit','fixture-only')
                token=client.get('/api/session').json()['csrf_token']
                headers={'Origin':'http://127.0.0.1','X-CSRF-Token':token}
                for path in ['/api/future-network-operation','/api/jobs/download','/api/items/1/open',
                             '/api/google/connect','/api/maps/downloads/demo/standard/install']:
                    response=client.post(path,json={'confirm':True},headers=headers)
                    self.assertEqual(response.status_code,403,response.text)
                    self.assertEqual(response.json()['code'],'offline_capability_unavailable')
                invoked.assert_not_called()
                caps=client.get('/api/capabilities').json()
                self.assertEqual(caps['policy'],self.policy.id)
                self.assertEqual(caps['browser_enforcement'],'native-integration-required')
                self.assertEqual(client.get('/api/health').status_code,200)

"""OK18 generated key, fake drives and mocked transport only."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src'), str(ROOT/'tests')]
import test_content_install as installs
import test_web_jobs as web
import test_content_index as indexing
from offline_kit import signed_downloads as sd


class SignedTests(unittest.TestCase):
    setUp = installs.ContentInstallTests.setUp
    tearDown = installs.ContentInstallTests.tearDown
    install = installs.ContentInstallTests.install

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.key = Path(tmp.name)/'test.pem'
        subprocess.run(['/usr/bin/openssl','genrsa','-out',str(cls.key),'3072'],check=True,capture_output=True)
        der = subprocess.check_output(['/usr/bin/openssl','rsa','-in',str(cls.key),'-pubout','-outform','DER'],stderr=subprocess.DEVNULL)
        cls.enterClassContext(patch.object(sd,'KEYS',[dict(id='fixture',spki=base64.b64encode(der).decode(),**{'from':'1','until':'5'})]))

    def sign(self, doc):
        raw = json.dumps(doc).encode()
        signature = subprocess.check_output(['/usr/bin/openssl','dgst','-sha256','-sign',str(self.key)],input=raw)
        return dict(payload=raw.decode(),signature=base64.b64encode(signature).decode())

    def prepare(self):
        url, data = next(iter(self.bodies.items()))
        sha = hashlib.sha256(data).hexdigest()
        self.old_manifest['sources'][0]['reviewed_sha256'] = sha
        (self.root/'config').mkdir()
        (self.root/'config/library-packs.json').write_text(json.dumps(self.old_manifest))
        self.catalog = sd.migrate_catalog(self.old_manifest)
        fp = sd.build_plan(self.catalog,[{'id':'reference'}])['edition_fingerprints']['reference']
        file = dict(source='one',format='txt',url=url,bytes=len(data),sha256=sha,requirements=None,
                    installed_bytes=None,route='user-download',title='Fixture',version='one',
                    territory='world',terms='https://example.invalid/terms',attribution='Fixture')
        pack = dict(id='reference',name='Example',revision=1,platforms=['macOS','Linux'],
                    bytes=len(data),limit=len(data),files=[file],fingerprint=fp)
        now = int(time.time()*1000)
        self.doc = dict(schema='offlink.downloads/1',issued=now-5000,expires=now+60000,
                        version='2',key='fixture',packs=[pack])
        self.store.write(sd.CACHE,{'envelope':self.sign(self.doc)})
        return sd.available(self.store,self.catalog)[0]['verified-reference']

    def test_custom_pack_cross_library_selection(self):
        self.prepare()
        pack = self.doc['packs'][0]
        pack['id'] = 'custom-study-guide'
        first = pack['files'][0]
        url, data = list(self.bodies.items())[1]
        sha = hashlib.sha256(data).hexdigest()
        second = dict(first, source='rfc-test', requirements='Text reader', title='Second title', url=url, bytes=len(data), sha256=sha)
        pack['files'].append(second)
        pack['bytes'] = pack['limit'] = first['bytes'] + len(data)
        pack['fingerprint'] = sd.digest([pack['id'],first['sha256'],sha])
        self.store.write(sd.CACHE,{'envelope':self.sign(self.doc)})
        self.assertFalse(sd.available(self.store,self.catalog)[0])
        with patch.dict(sd.RFC_PINS,{'rfc-test':(url,len(data),sha)}):
            plan = sd.available(self.store,self.catalog)[0]['verified-custom-study-guide']
            self.assertEqual(self.install(plan)['state'],'completed')
            self.assertEqual(len(self.calls),2)
            pack['files'].reverse()
            self.store.write(sd.CACHE,{'envelope':self.sign(self.doc)})
            self.assertFalse(sd.available(self.store,self.catalog)[0])

    def test_one_file_receipt_and_offline_reuse(self):
        plan = self.prepare()
        self.assertEqual(len(plan['assets']),1)
        self.assertEqual(self.install(plan)['state'],'completed')
        self.assertEqual(self.install(plan)['state'],'completed')
        self.assertEqual(len(self.calls),1)
        self.assertTrue(self.store.registry()['active']['verified-reference'])
        self.assertFalse((self.root/'knowledge/reference/one.txt').exists())
        self.store.write(sd.CACHE,{'envelope':self.sign(dict(self.doc,version='3',packs=[]))})
        with patch('socket.socket.connect',side_effect=AssertionError('offline')):
            self.assertFalse(indexing.index.scan(root=self.root))
            view = indexing.ContentIndexTests.view(self)
        self.assertEqual(view['documents'][0]['status'],'searchable')
        self.assertEqual(view['documents'][0]['document']['rights']['attribution'],'Fixture')

    def test_changed_source_and_unsupported_platform(self):
        plan = self.prepare()
        self.doc['packs'][0]['platforms'] = ['iOS']
        self.store.write(sd.CACHE, {'envelope':self.sign(self.doc)})
        self.assertFalse(sd.available(self.store,self.catalog)[0])
        self.doc['packs'][0]['platforms'] = ['macOS','Linux']
        self.doc['packs'][0]['files'][0]['url'] = 'https://different.invalid/file'
        self.store.write(sd.CACHE, {'envelope':self.sign(self.doc)})
        with self.assertRaises(sd.CatalogError):
            self.install(plan)
        self.assertFalse(self.calls)

    def test_wrong_bytes_never_activate(self):
        plan = self.prepare()
        self.bodies[next(iter(self.bodies))] = b'x' * plan['max_bytes']
        self.assertEqual(self.install(plan)['state'],'failed')
        self.assertFalse(self.store.registry()['active'])

    def test_expiry_and_dependency_gate(self):
        plan = self.prepare()
        for change in [dict(version='5'),dict(expires=self.doc['issued']+1),dict(packs=[])]:
            self.store.write(sd.CACHE,{'envelope':self.sign({**self.doc,**change})})
            with self.assertRaises(sd.CatalogError):
                self.install(plan)
        self.doc['packs'][0]['files'][0]['requirements']='Unavailable runtime'
        self.store.write(sd.CACHE,{'envelope':self.sign(self.doc)})
        self.assertFalse(sd.available(self.store,self.catalog)[0])
        self.assertFalse(self.calls)

    def test_withdrawal_before_activation(self):
        plan = self.prepare()
        def withdraw(point):
            if point=='before_activation':
                self.store.write(sd.CACHE,{'envelope':self.sign(dict(self.doc,version='3',packs=[]))})
        with self.assertRaises(sd.CatalogError):
            self.install(plan,checkpoint=withdraw)
        self.assertFalse(self.store.registry()['active'])

    def test_replay_tamper_and_interrupt_preserve_selection(self):
        self.prepare()
        for bad in [self.sign(dict(self.doc,version='1')),self.sign(dict(self.doc,packs=[])),
                    dict(self.sign(self.doc),payload='{}')]:
            with patch.object(sd,'fetch',return_value=bad),self.assertRaises(ValueError):
                sd.update(self.store)
        with patch.object(sd,'fetch',side_effect=OSError),self.assertRaises(OSError):
            sd.update(self.store)
        self.assertEqual(sd.discover(self.store,self.catalog)['compatible'],1)
        with patch.object(sd,'fetch',side_effect=[self.sign(dict(self.doc,version='3',packs=[])),OSError()]):
            self.assertFalse(sd.update(self.store))
        self.assertFalse(sd.available(self.store,self.catalog)[0])

    @unittest.skipIf(web.TestClient is None,'Requires web dependencies')
    def test_local_routes_and_stale_confirmation(self):
        plan = self.prepare()
        client=web.TestClient(web.create_app(self.root,login_password='fixture-only',job_runner=lambda *a:True),
            base_url='http://127.0.0.1',headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        self.addCleanup(client.close)
        headers={'origin':'http://127.0.0.1','x-csrf-token':client.get('/api/session').json()['csrf_token']}
        with patch('socket.socket.connect',side_effect=AssertionError('offline')):
            self.assertEqual(len(client.get('/api/discover').json()['libraries']),63)
            self.assertEqual(client.post('/api/discover/refresh',json={}).status_code,403)
            rows=client.get('/api/packs').json()['packs']
            self.assertEqual([p['id'] for p in rows],['reference','verified-reference'])
            self.assertEqual(rows[-1]['plan_id'],plan['id'])
            with patch.object(sd, 'fetch', side_effect=[self.sign(dict(self.doc, version='3', packs=[])),
                                                       {'schema_version':1,'libraries':[]}]):
                update=client.post('/api/discover/refresh',headers=headers,json={})
                self.assertEqual(update.status_code,200,update.text)
                self.assertEqual(client.get('/api/discover').json()['libraries'],[])
            reply=client.post('/api/jobs/download',headers=headers,json=dict(pack=rows[-1]['id'],plan_id=plan['id'],confirm=True))
            self.assertEqual(reply.status_code,409)

    @unittest.skipIf(web.TestClient is None, 'Requires web dependencies')
    def test_packaged_surface_only_offers_signed_plans(self):
        from offline_kit.runtime_context import RuntimeContext
        from offline_kit.launcher_sessions import LauncherSessions
        plan = self.prepare()
        resources = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (resources/'config').mkdir()
        (resources/'config/app-metadata.json').write_bytes((ROOT/'config/app-metadata.json').read_bytes())
        (resources/'config/library-packs.json').write_text(json.dumps(self.old_manifest))
        (self.root/'config/library-packs.json').write_text('Untrusted workspace copy')
        (resources/'ui').mkdir()
        host = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        ctx = RuntimeContext(resources, self.root, host, resources/'ui', require_mount=False)
        sessions = LauncherSessions(42112, reader_port=42113)
        calls = []
        def runner(kind, args, cancel, progress):
            calls.append((kind, args['plan_id']))
            return True
        app = web.create_app(runtime_context=ctx, launcher_sessions=sessions, job_runner=runner)
        with web.TestClient(app, base_url=sessions.origin) as client:
            self.assertEqual(client.get('/api/packs').status_code, 401)
            token = sessions.consume(sessions.handoff().split('#')[1])
            headers = {'origin':sessions.origin, 'authorization':'Bearer '+token}
            headers['x-csrf-token'] = client.get('/api/session', headers=headers).json()['csrf_token']
            rows = client.get('/api/packs', headers=headers).json()['packs']
            self.assertEqual([r['id'] for r in rows], ['verified-reference'])
            body = dict(pack='verified-reference', plan_id=plan['id'], confirm=True)
            def post(path, **changes):
                return client.post('/api/jobs/'+path, headers=headers, json={**body,**changes})
            self.assertEqual(post('download').status_code, 503)
            self.assertEqual(post('signed-download', pack='reference').status_code, 400)
            self.assertEqual(post('signed-download', plan_id='old').status_code, 409)
            self.assertEqual(post('signed-download', confirm=False).status_code, 400)
            self.assertFalse(calls)
            self.assertEqual(post('signed-download').status_code, 202)
        self.assertEqual(calls, [('download', plan['id'])])

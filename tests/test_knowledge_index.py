"""M6 offline browsing and bounded, confirmation-only release updates."""
import asyncio
import base64
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_browser_session import request
from offline_kit.runtime_context import packaged_route_allowed
from scripts.storage import path_identity
try:
    from offline_kit import knowledge_index as ki
    from offline_kit.web import create_app
except ModuleNotFoundError as exc:
    raise unittest.SkipTest('Requires web dependencies') from exc


def fixture(version='1.0.1', *, extra=None, mutate=None, broken=False):
    data = ki.seed()
    data['version'] = version
    if mutate:
        mutate(data['libraries'][0])
    files = {'catalog.json': json.dumps(data).encode(), 'catalog.sqlite': b'not executed'}
    if extra:
        files[extra] = b'unsafe'
    manifest = dict(schema_version=1, version=version, generated_at=data['generated_at'],
                    library_count=len(data['libraries']),
                    files={n:dict(bytes=len(v), sha256=ki.digest(v)) for n,v in files.items()})
    if broken:
        files['catalog.sqlite'] = b'tampered'
    out = io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(manifest))
        for name, body in files.items():
            z.writestr(name,body)
    return out.getvalue()


class KnowledgeIndexTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.identity = path_identity(self.root)

    def test_offline_seed_and_no_writes(self):
        with patch('socket.socket.connect',side_effect=AssertionError('network')):
            data = ki.current(self.root,self.identity)
            self.assertEqual((len(data['libraries']),len(data['categories'])),(50,12))
            self.assertEqual(data['origin'],'bundled')
        self.assertFalse(list(self.root.iterdir()))

    def test_validation(self):
        for blob in [b'bad',fixture(extra='../escape'),fixture(broken=True),
                     fixture(mutate=lambda r:r.update(source_url='javascript:alert(1)')),
                     fixture(mutate=lambda r:r.update(status='retired')),
                     fixture(mutate=lambda r:r.update(editorial_notes='private'))]:
            with self.assertRaises((ValueError,zipfile.BadZipFile)):
                ki.parse_release(blob)

    def test_write_failure_recovery_and_conflicts(self):
        ki.install(self.root,self.identity,ki.parse_release(fixture()))
        path = self.root/ki.FOLDER/ki.ACTIVE
        before = path.read_bytes()
        with patch.object(ki.PinnedDirectory,'replace',side_effect=OSError('full')):
            with self.assertRaises(OSError):
                ki.install(self.root,self.identity,ki.parse_release(fixture('1.1.0')))
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(list(path.parent.iterdir()),[path])
        with self.assertRaises(ki.HTTPException):
            ki.install(self.root,self.identity,ki.seed())
        path.write_bytes(b'corrupt')
        self.assertEqual(ki.current(self.root,self.identity)['origin'],'recovery')

    def test_symlink_boundary(self):
        (self.root/'outside').mkdir()
        (self.root/'metadata').symlink_to(self.root/'outside')
        with self.assertRaises(OSError):
            ki.install(self.root,self.identity,ki.parse_release(fixture()))
        self.assertFalse(list((self.root/'outside').iterdir()))

    def test_preview_apply_csrf_and_restart(self):
        path='/api/knowledge-index'
        app=create_app(self.root,login_password='test')
        auth={'authorization':'Basic '+base64.b64encode(b'kit:test').decode(),'origin':'http://127.0.0.1:8011'}
        token=asyncio.run(request(app,auth,'/api/session',response_body=True))['csrf_token']
        blob=fixture()
        def post(action,headers):
            return asyncio.run(request(app,headers,path+'/'+action,'POST',blob))[0]
        self.assertEqual(post('preview',auth),403)
        auth['x-csrf-token']=token
        self.assertEqual(post('preview',auth),200)
        self.assertFalse((self.root/ki.FOLDER).exists())
        self.assertEqual(post('apply',auth),409)
        auth['x-catalog-sha256']=ki.digest(blob)
        self.assertEqual(post('apply',auth),200)
        self.assertEqual(post('apply',auth),409)
        live=asyncio.run(request(create_app(self.root,login_password='test'),auth,path,response_body=True))
        self.assertEqual(live['version'],'1.0.1')
        self.assertTrue(packaged_route_allowed('GET',path))
        self.assertTrue(packaged_route_allowed('POST',path+'/apply'))
        self.assertFalse(packaged_route_allowed('POST',path+'/other'))

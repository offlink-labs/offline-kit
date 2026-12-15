"""DIR-UI-04 only measures disposable workspaces."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts.storage import path_identity, StorageError
from offline_kit import workspace_size as size


class SizeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / 'workspace'
        for name in ('maps','models','projects','datasets','index','cache','logs','runtime/content/objects'):
            (self.root / name).mkdir(parents=True, exist_ok=True)
        self.identity = path_identity(self.root)

    def scan(self):
        return size.measure(self.root, self.identity, 'legacy')

    def test_empty_and_hard_links_sparse_and_overlap(self):
        rows, partial = list(self.scan())[-1]
        self.assertFalse(partial)
        self.assertTrue(all(x == dict(logical_bytes=0, allocated_bytes=0) for x in rows.values()))
        for n, folder in enumerate(('maps','models','projects','datasets','cache'),1):
            (self.root / folder / 'file').write_bytes(b'x'*n)
        os.link(self.root/'maps/file', self.root/'datasets/alias')
        os.link(self.root/'models/file', self.root/'runtime/content/objects/model')
        with (self.root/'index/sparse').open('wb') as stream:
            stream.truncate(1000000)
        rows, partial = list(self.scan())[-1]
        self.assertFalse(partial)
        self.assertEqual([r['logical_bytes'] for r in rows.values()],[1,2,3,4,1000005])
        self.assertEqual(rows['system']['allocated_bytes'],sum((self.root/f).stat().st_blocks*512
                         for f in ('index/sparse','cache/file')))

    def test_unchecked_roots_and_excluded_descendants(self):
        other = self.root.parent/'outside'
        other.mkdir()
        (other/'secret').write_bytes(b'private')
        (self.root/'models').rmdir()
        (self.root/'models').symlink_to(other)
        (self.root/'projects/link').symlink_to(other)
        for name in ['worktrees','.git','backups','testing','releases','sealed']:
            target = self.root/'datasets'/name
            target.mkdir()
            (target/'ignored').write_bytes(b'private')
        rows, partial = list(self.scan())[-1]
        self.assertTrue(partial)
        self.assertIsNone(rows['models'])
        self.assertIsNone(rows['downloaded'])
        self.assertIsNone(rows['personal'])

    def test_close_stops_work_and_replacement_never_returns_totals(self):
        for n in range(260):
            (self.root/'maps'/str(n)).touch()
        scan = self.scan()
        self.assertEqual(next(scan),128)
        scan.close()
        self.assertEqual(list(scan),[])
        scan = self.scan()
        self.assertEqual(next(scan),128)
        self.root.rename(self.root.parent/'prior')
        self.root.mkdir()
        with self.assertRaises(StorageError):
            list(scan)
        self.assertEqual(list(self.root.iterdir()),[])

    def test_detached_subtree_stops_before_another_batch(self):
        folder = self.root / 'maps' / 'nested'
        folder.mkdir()
        for n in range(300):
            (folder / str(n)).touch()
        for replace in (False, True):
            with self.subTest(replace=replace):
                scan = self.scan()
                self.assertEqual(next(scan), 128)
                detached = self.root.parent / 'detached'
                folder.rename(detached)
                if replace:
                    folder.mkdir()
                with self.assertRaises(StorageError):
                    next(scan)
                if replace:
                    folder.rmdir()
                detached.rename(folder)

    def test_bounds_and_logical_only(self):
        (self.root/'maps/file').write_bytes(b'test')
        for limit in ('MAX_ENTRIES','MAX_SECONDS','MAX_BYTES'):
            with patch.object(size,limit,0), self.assertRaises(size.Limit):
                list(self.scan())
        original = os.stat
        def stat_without_blocks(path,*args,**kw):
            info = original(path,*args,**kw)
            return os.stat_result(tuple(info)) if path=='file' else info
        with patch.object(os,'stat',stat_without_blocks):
            rows, _ = list(self.scan())[-1]
        self.assertEqual(rows['maps'],dict(logical_bytes=4,allocated_bytes=None))

    def test_stream_requires_explicit_authenticated_session_and_no_paths(self):
        from fastapi.testclient import TestClient
        from jsonschema import validate
        from offline_kit.web import create_app
        origin='http://127.0.0.1:8022'
        with TestClient(create_app(self.root, login_password='fixture'),base_url=origin) as client:
            client.auth=('kit','fixture')
            url='/api/workspace/size'
            self.assertEqual(client.post(url).status_code,403)
            session=client.get('/api/session').json()
            self.assertEqual(session['workspace_size'],1)
            headers={'Origin':origin,'X-CSRF-Token':session['csrf_token']}
            for suffix, body in [('?root=/other',b''),('',b'{}')]:
                self.assertEqual(client.post(url+suffix,headers=headers,content=body).status_code,400)
            self.assertEqual(client.get(url).status_code,405)
            (self.root/'maps/private-name').write_bytes(b'map')
            result=client.post(url,headers=headers)
            self.assertEqual(result.status_code,200)
            self.assertNotIn('private-name',result.text)
            self.assertNotIn(str(self.root),result.text)
            start,end=map(json.loads,result.text.splitlines())
            self.assertEqual(start,dict(entries=0,request_id=end['request_id']))
            validate(end,json.loads((ROOT/'schemas/dir-ui-observation.schema.json').read_text()))
            self.assertEqual(end['categories']['maps']['logical_bytes'],3)
            self.assertEqual(end['catalog'],'missing')
            self.assertEqual(end['coverage'],'partial')

    def test_stream_disconnect_closes_scan_and_releases_slot(self):
        import asyncio
        from fastapi import FastAPI
        from starlette.requests import Request
        from offline_kit.workspace_observations import register_workspace_size
        app = FastAPI()
        path = '/api/workspace/size'
        register_workspace_size(app, self.root, self.identity, 'legacy', lambda _: None, lambda _: None)
        endpoint = next(r.endpoint for r in app.routes if r.path == path)
        closed = []
        def batches(*args):
            try:
                yield 128
                yield 256
                self.fail('continued after disconnect')
            finally:
                closed.append(True)

        async def test():
            for _ in range(2):
                disconnect = asyncio.Event()
                async def receive():
                    return {'type':'http.request','body':b'','more_body':False}
                async def listen():
                    await disconnect.wait()
                    return {'type':'http.disconnect'}
                async def send(message):
                    if message.get('body') and json.loads(message['body'])['entries'] == 128:
                        disconnect.set()
                        await asyncio.sleep(1)
                scope = dict(type='http',path=path,raw_path=path.encode(),query_string=b'',headers=[])
                response = await endpoint(Request(scope,receive))
                await asyncio.wait_for(response(scope, listen, send), 2)
        with patch.object(size,'measure',batches):
            asyncio.run(test())
        self.assertEqual(closed,[True,True])

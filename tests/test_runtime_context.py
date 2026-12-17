"""Packaged resource boundaries using disposable application/workspace fixtures."""
import json
from pathlib import Path
import shutil
import sys
import subprocess
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from offline_kit.runtime_context import RuntimeContext, packaged_route_allowed
from scripts.storage import StorageError


class ContextFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.resources = self.base / 'Application Resources'
        self.workspace = self.base / 'Fixture SSD'
        self.static = self.resources / 'frontend/dist'
        self.static.mkdir(parents=True)
        self.workspace.mkdir()

    def context(self, **overrides):
        args = dict(resource_root=self.resources, workspace_root=self.workspace,
                    static_root=self.static, host_state_root=self.base / 'host', require_mount=False)
        args.update(overrides)
        return RuntimeContext(**args)


class ContextTests(ContextFixture):
    def test_reject_overlap_symlink_and_workspace_replacement(self):
        for root in (self.resources, self.base):
            with self.subTest(root=root), self.assertRaises(ValueError):
                self.context(workspace_root=root)
        link = self.base / 'linked-workspace'
        link.symlink_to(self.workspace)
        with self.assertRaises(ValueError):
            self.context(workspace_root=link)
        context = self.context()
        self.workspace.rename(self.base / 'disconnected')
        self.workspace.mkdir()
        with self.assertRaises(StorageError):
            context.check_workspace()

    def test_resource_paths_and_mount_policy_fail_closed(self):
        context = self.context()
        for path in ('../secrets', '/absolute', 'missing'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                context.resource(path)
        (self.resources / 'escape').symlink_to(self.workspace)
        with self.assertRaises(ValueError):
            context.resource('escape/file')
        with self.assertRaises(StorageError):
            self.context(require_mount=True)

    def test_capabilities_do_not_expose_optional_side_effects(self):
        for method, path in [('POST','/api/google/connect'), ('POST','/api/chat'),
                             ('GET','/api/runtime/apps/kiwix/setup'), ('POST','/api/jobs/download'),
                             ('DELETE','/api/items/1'), ('GET','/api/maps/sources/locations')]:
            self.assertFalse(packaged_route_allowed(method, path))
        self.assertTrue(packaged_route_allowed('POST', '/api/jobs/index'))
        self.assertTrue(packaged_route_allowed('GET', '/api/items/12/preview'))

    def test_entrypoint_refuses_host_mode_and_legacy_app_is_lazy(self):
        repo = Path(__file__).resolve().parents[1]
        run = subprocess.run([sys.executable, '-B', str(repo / 'scripts/serve_packaged.py')],
                             capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('bundled Python with -I -B', run.stderr)
        code = '''
import os, sys
sys.path[:0] = [sys.argv[1] + '/src', sys.argv[1]]
os.environ['OFFLINE_KIT_LOGIN_OUTPUT_FD'] = '7'
from offline_kit import web, legacy_startup
checks=[]
def readiness(root):
    checks.append(root)
    return {'warnings':[]}
legacy_startup.inspect_startup=readiness
assert 'app' not in web.__dict__
assert os.environ['OFFLINE_KIT_LOGIN_OUTPUT_FD'] == '7'
calls=[]
sentinel=object()
def factory(**kwargs):
    calls.append(kwargs)
    return sentinel
web.create_app=factory
assert web.app is sentinel and web.app is sentinel
assert calls == [{'login_output_fd':7}]
assert checks == [web.ROOT]
'''
        run = subprocess.run([sys.executable, '-B', '-c', code, str(repo)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, 'Legacy lazy factory probe failed')


class PackagedWebTests(ContextFixture):
    def test_real_app_reads_resources_and_writes_only_workspace(self):
        from fastapi.testclient import TestClient
        from offline_kit import web
        from scripts import index
        (self.resources / 'config').mkdir()
        repo = Path(__file__).resolve().parents[1]
        for name in ('library-packs.json','app-metadata.json'):
            shutil.copyfile(repo / 'config' / name, self.resources / 'config' / name)
        (self.resources / 'scripts').mkdir()
        shutil.copyfile(repo / 'scripts/index.py', self.resources / 'scripts/index.py')
        (self.static / 'index.html').write_text('immutable fixture UI')
        (self.workspace / 'knowledge/docs').mkdir(parents=True)
        (self.workspace / 'knowledge/docs/sample.txt').write_text('blue travel pouch')
        (self.workspace / 'config').mkdir()
        (self.workspace / 'config/library-packs.json').write_text('untrusted invalid override')
        context = self.context()
        index.scan(context._guard, root=self.workspace, resource_root=self.resources)
        before = {str(p.relative_to(self.resources)):p.read_bytes()
                  for p in self.resources.rglob('*') if p.is_file()}
        app = web.create_app(runtime_context=context, login_password='fixture-only')
        with mock.patch.object(web.http.client, 'HTTPConnection', side_effect=AssertionError('network probe')), \
             TestClient(app, base_url='http://127.0.0.1') as client:
            self.assertEqual(client.get('/api/health').status_code, 401)
            client.auth = ('kit', 'fixture-only')
            self.assertEqual(client.get('/api/health').json()['status'], 'ready')
            self.assertFalse(client.get('/api/runtime').json()['model_available'])
            self.assertEqual(client.get('/').text, 'immutable fixture UI')
            self.assertEqual(client.get('/api/library/packs').status_code, 200)
            self.assertEqual(client.post('/api/google/connect').status_code, 503)
            self.assertEqual(client.post('/api/jobs/index', json={'confirm':True}).status_code, 403)
            token = client.get('/api/session').json()['csrf_token']
            with mock.patch.object(web.subprocess, 'Popen') as launch:
                launch.return_value.poll.return_value = 0
                launch.return_value.returncode = 0
                job = client.post('/api/jobs/index', json={'confirm':True},
                                  headers={'Origin':'http://127.0.0.1','X-CSRF-Token':token}).json()
                deadline = time.monotonic() + 2
                while job['state'] not in ('completed','failed') and time.monotonic() < deadline:
                    time.sleep(.01)
                    job = client.get('/api/jobs/' + job['id']).json()
                self.assertEqual(job['state'], 'completed')
                command = launch.call_args.args[0]
                self.assertEqual(command[1:3], ['-I','-B'])
                self.assertEqual(command[-1], context.workspace_identity_token)
                self.assertEqual(launch.call_args.kwargs['env']['PYTHONNOUSERSITE'], '1')
                self.assertEqual(launch.call_args.kwargs['env']['PYTHONDONTWRITEBYTECODE'], '1')
            row = client.get('/api/search', params={'q':'pouch'}).json()['items'][0]
            details = client.get('/api/items/' + str(row['id'])).json()
            self.assertFalse(details['locate_available'])
            self.assertFalse(details['delete_available'])
            self.assertIn('blue travel pouch', client.get('/api/items/' + str(row['id']) + '/preview').text)
            self.assertEqual(client.get('/api/capabilities').json()['mode'], 'packaged')
        self.assertTrue((self.workspace / 'runtime/ui').is_dir())
        self.assertEqual(before, {str(p.relative_to(self.resources)):p.read_bytes()
                                 for p in self.resources.rglob('*') if p.is_file()})
        self.assertFalse((self.resources / 'index').exists())


if __name__ == '__main__':
    unittest.main()

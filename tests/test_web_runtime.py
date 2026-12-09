"""Installed-model selection and named app preferences on a disposable SSD."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
try:
    from fastapi.testclient import TestClient
    from offline_kit import web
    from offline_kit.web import create_app
except ImportError:
    TestClient = None


@unittest.skipIf(TestClient is None, 'optional web dependencies unavailable')
class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve() / 'kit'
        self.root.mkdir()
        (self.root / 'config').mkdir()
        (self.root / 'config/ai.json').write_text(json.dumps({'rag': {
            'ollama_host': '127.0.0.1:11435', 'default_model': 'fixture:1b'}}))
        (self.root / 'index').mkdir()
        sqlite3.connect(self.root / 'index/catalog.sqlite').close()
        self.app_path = self.root.parent / 'Applications/Kiwix.app'
        self.app_path.mkdir(parents=True)
        signature = mock.patch.object(web, 'native_handoff')
        signature.start()
        self.addCleanup(signature.stop)
        self.models = ['fixture:1b', 'fixture:2b']
        self.answers = []
        self.client = self.make_client()
        self.headers = self.auth(self.client)

    def make_client(self):
        return TestClient(create_app(self.root, login_password='fixture-only', app_paths={'kiwix': self.root.parent / 'absent/Kiwix.app'},
            model_list_probe=lambda: self.models,
            answer_responder=lambda prompt, model: (self.answers.append(model) or 'Synthetic answer', [])),
            base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='})

    def auth(self, client):
        return {'Origin': 'http://127.0.0.1',
                'X-CSRF-Token': client.get('/api/session').json()['csrf_token']}

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def test_chat_start_reuses_service_and_requires_installed_manifest(self):
        endpoint = '/api/runtime/start-chat'
        self.assertEqual(self.client.post(endpoint).status_code, 403)
        self.assertTrue(self.client.post(endpoint, headers=self.headers).json()['model_available'])
        def stopped():
            raise OSError('service stopped')
        client = TestClient(create_app(self.root, login_password='fixture-only', model_list_probe=stopped),
                            base_url='http://127.0.0.1', headers=self.client.headers)
        with client, mock.patch.object(web.subprocess, 'run') as launch:
            self.assertEqual(client.post(endpoint, headers=self.auth(client)).status_code, 409)
            launch.assert_not_called()
            manifest = self.root / 'models/ollama/manifests/registry.ollama.ai/library/fixture/1b'
            manifest.parent.mkdir(parents=True)
            manifest.write_text('{}')
            with mock.patch.object(web, 'ROOT', self.root):
                self.assertEqual(client.post(endpoint, headers=self.auth(client)).status_code, 503)
            self.assertEqual(launch.call_args.args[0][-1], 'start-chat')

    def test_concurrent_chat_opens_start_ollama_once(self):
        manifest = self.root / 'models/ollama/manifests/registry.ollama.ai/library/fixture/1b'
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{}')
        ready = threading.Event()
        simultaneous_probes = threading.Barrier(2)
        local = threading.local()

        def models():
            if ready.is_set():
                return ['fixture:1b']
            if not getattr(local, 'probed', False):
                local.probed = True
                simultaneous_probes.wait(timeout=5)
            raise OSError('service stopped')

        client = TestClient(create_app(self.root, login_password='fixture-only', model_list_probe=models),
                            base_url='http://127.0.0.1', headers=self.client.headers)
        with client, mock.patch.object(web, 'ROOT', self.root), mock.patch.object(
                web.subprocess, 'run', side_effect=lambda *args, **kwargs: ready.set()) as launch:
            headers = self.auth(client)
            with ThreadPoolExecutor(2) as pool:
                requests = [pool.submit(client.post, '/api/runtime/start-chat', headers=headers) for _ in range(2)]
                for request in requests:
                    self.assertTrue(request.result(timeout=10).json()['model_available'])
            launch.assert_called_once()

    def test_model_selection_requires_confirmation_and_installed_model(self):
        status = self.client.get('/api/runtime')
        self.assertEqual(status.headers['cache-control'], 'no-store')
        self.assertEqual(status.json()['models'], self.models)
        self.assertTrue(status.json()['model_available'])
        self.assertEqual(self.client.put('/api/runtime', json={'confirm': True, 'model': 'fixture:2b'}).status_code, 403)
        self.assertEqual(self.client.put('/api/runtime', json={'model': 'fixture:2b'}, headers=self.headers).status_code, 400)
        self.assertEqual(self.client.put('/api/runtime', json={'confirm': True, 'model': 'remote:unknown'}, headers=self.headers).status_code, 400)
        result = self.client.put('/api/runtime', json={'confirm': True, 'model': 'fixture:2b'}, headers=self.headers)
        self.assertEqual(result.json()['model'], 'fixture:2b')
        self.assertEqual(self.client.get('/api/health').json()['model'], 'fixture:2b')
        self.assertEqual(self.client.post('/api/chat', json={'prompt': 'hello'}, headers=self.headers).status_code, 200)
        self.assertEqual(self.answers, ['fixture:2b'])
        self.assertEqual(self.client.post('/api/chat', json={'prompt': 'hello', 'model': 'fixture:1b'}, headers=self.headers).status_code, 200)
        self.assertEqual(self.answers[-1], 'fixture:1b')
        self.assertEqual(self.client.get('/api/runtime').json()['model'], 'fixture:2b')
        self.models.remove('fixture:2b')
        self.assertFalse(self.client.get('/api/runtime').json()['model_available'])
        self.assertEqual(self.client.post('/api/chat', json={'prompt': 'hello'}, headers=self.headers).status_code, 503)
        self.assertEqual(len(self.answers), 2)

    def test_discovers_current_user_apps_and_falls_back_to_system_apps(self):
        system = self.root.parent / 'system Applications/Kiwix.app'
        system.mkdir(parents=True)
        with mock.patch.dict(web.DEFAULT_APP_PATHS, {'kiwix': system}, clear=True):
            for user in ('First User', 'Second User'):
                home = self.root.parent / user
                user_app = home / 'Applications/Kiwix.app'
                user_app.mkdir(parents=True)
                with mock.patch.object(Path, 'home', return_value=home), TestClient(
                        create_app(self.root, login_password='fixture-only', model_list_probe=lambda: []),
                        base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='}) as client:
                    state = client.get('/api/runtime').json()['apps'][0]
                    self.assertEqual(state['path'], str(user_app))
                    self.assertTrue(state['available'])
                    user_app.rmdir()
                    state = client.get('/api/runtime').json()['apps'][0]
                    self.assertEqual(state['path'], str(system))
                    self.assertTrue(state['available'])
                    user_app.symlink_to(system, target_is_directory=True)
                    self.assertEqual(client.get('/api/runtime').json()['apps'][0]['path'], str(system))

    def test_runtime_preferences_persist_and_reset_preserves_history(self):
        result = self.client.put('/api/runtime', json={'confirm': True, 'model': 'fixture:2b',
            'app_paths': {'kiwix': str(self.app_path)}}, headers=self.headers)
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json()['apps'][0]['available'])
        cid = self.client.post('/api/chat', json={'prompt': 'saved history'}, headers=self.headers).json()['conversation_id']
        self.client.delete('/api/memory', headers=self.headers)
        self.assertEqual(self.client.get('/api/runtime').json()['model'], 'fixture:2b')
        cid = self.client.post('/api/chat', json={'prompt': 'saved history'}, headers=self.headers).json()['conversation_id']
        with self.make_client() as restarted:
            state = restarted.get('/api/runtime').json()
            self.assertEqual(state['model'], 'fixture:2b')
            self.assertEqual(state['apps'][0]['path'], str(self.app_path))
            restarted.post('/api/settings/reset', headers=self.auth(restarted))
            self.assertEqual(restarted.get('/api/runtime').json()['model'], 'fixture:1b')
            self.assertFalse(restarted.get('/api/runtime').json()['apps'][0]['available'])
            self.assertEqual(restarted.get(f'/api/conversations/{cid}').status_code, 200)

    def test_paths_reject_unknown_apps_missing_folders_and_symlinks(self):
        def put(paths):
            return self.client.put('/api/runtime', json={'confirm': True, 'app_paths': paths}, headers=self.headers)
        for value in ['relative/Kiwix.app', str(self.app_path.parent / 'Missing.app'),
                      str(self.app_path.parent / 'missing/Kiwix.app')]:
            self.assertEqual(put({'kiwix': value}).status_code, 400)
        self.assertEqual(put({'arbitrary': str(self.app_path)}).status_code, 400)
        link = self.root.parent / 'linked'
        link.symlink_to(self.app_path.parent, target_is_directory=True)
        self.assertEqual(put({'kiwix': str(link / 'Kiwix.app')}).status_code, 400)
        final = self.root.parent / 'Other/Kiwix.app'
        final.parent.mkdir()
        final.symlink_to(self.app_path, target_is_directory=True)
        self.assertEqual(put({'kiwix': str(final)}).status_code, 400)
        self.assertFalse(self.client.get('/api/runtime').json()['apps'][0]['available'])

    def test_app_setup_requires_explicit_installer_mapping(self):
        self.assertEqual(self.client.get('/api/runtime/apps/unknown/setup').status_code, 404)
        staged = self.root / 'installers/staged'
        staged.mkdir(parents=True)
        (staged / 'Kiwix.dmg').write_bytes(b'fixture')
        route = '/api/runtime/apps/kiwix/setup'
        self.assertEqual(self.client.get(route).json()['installers'], [])
        (self.root / 'config/provisioning.json').write_text(json.dumps({
            'schema_version': 1, 'artifacts': [{'id': 'kiwix-mac', 'kind': 'application_installer',
                'app_id': 'kiwix', 'path': 'installers/staged/Kiwix.dmg'}]}))
        result = self.client.get(route).json()
        self.assertTrue(result['download_url'].startswith('https://'))
        self.assertEqual(result['name'], 'Kiwix')
        self.assertTrue(result['description'])
        self.assertTrue(result['license'])
        self.assertTrue(result['website_url'].startswith('https://'))
        self.assertEqual(len(result['installers']), 1)
        self.assertIn('verification', result['installers'][0]['ready_action'])
        self.assertEqual(self.client.get('/api/runtime/apps/vlc/setup').json()['installers'], [])
        (staged / 'Kiwix.dmg').unlink()
        self.assertEqual(self.client.get(route).json()['installers'], [])

    def test_download_action_tracks_installer_and_app_availability(self):
        def app(key='kiwix'):
            return self.client.get('/api/registered/app:' + key).json()
        self.assertTrue(app()['download_app_url'].startswith('https://'))
        with mock.patch.dict(web.APP_METADATA['apps']['kiwix'], {'download_url': None}):
            self.assertIsNone(app()['download_app_url'])
        staged = self.root / 'installers/staged'
        staged.mkdir(parents=True)
        installer = staged / 'kiwix.dmg'
        installer.write_bytes(b'fixture')
        manifest = self.root / 'config/provisioning.json'
        manifest.write_text(json.dumps({'schema_version': 1, 'artifacts': [
            {'id': 'kiwix-mac', 'kind': 'application_installer', 'app_id': 'kiwix',
             'path': 'installers/staged/kiwix.dmg'}]}))
        self.assertIsNone(app()['download_app_url'])
        installer.unlink()
        self.assertTrue(app()['download_app_url'])
        manifest.write_text('invalid')
        self.assertIsNone(app()['download_app_url'])
        manifest.unlink()
        (self.root.parent / 'absent/Kiwix.app').mkdir(parents=True)
        self.assertIsNone(app()['download_app_url'])

    def test_browse_app_path_selects_without_saving(self):
        route = '/api/runtime/apps/kiwix/browse'
        self.assertEqual(self.client.post(route).status_code, 403)
        with mock.patch.object(web, 'choose_local_app', return_value=str(self.app_path)) as chooser:
            self.assertEqual(self.client.post('/api/runtime/apps/unknown/browse', headers=self.headers).status_code, 404)
            selected = self.client.post(route, headers=self.headers)
            self.assertEqual(selected.status_code, 200)
            self.assertEqual(selected.json(), {'cancelled': False, 'path': str(self.app_path)})
            chooser.assert_called_once_with()
        self.assertFalse(self.client.get('/api/runtime').json()['apps'][0]['available'])
        with mock.patch.object(web, 'choose_local_app', return_value=''):
            self.assertEqual(self.client.post(route, headers=self.headers).json(), {'cancelled': True})
        with mock.patch.object(web, 'choose_local_app', return_value=str(self.app_path.parent / 'Wrong.app')):
            self.assertEqual(self.client.post(route, headers=self.headers).status_code, 400)

    def test_browse_calibre_bundle_returns_viewer_path(self):
        viewer = self.root.parent / 'Applications/calibre.app/Contents/ebook-viewer.app'
        viewer.mkdir(parents=True)
        with mock.patch.object(web, 'choose_local_app', return_value=str(viewer.parents[1])):
            selected = self.client.post('/api/runtime/apps/calibre/browse', headers=self.headers)
        self.assertEqual(selected.status_code, 200)
        self.assertEqual(selected.json()['path'], str(viewer))
        self.assertEqual(self.client.get('/api/runtime').json()['apps'][0]['path'],
                         str(self.root.parent / 'absent/Kiwix.app'))

    def test_model_service_failure_and_missing_catalog_are_honest(self):
        self.models = []
        (self.root / 'index/catalog.sqlite').unlink()
        state = self.client.get('/api/runtime').json()
        self.assertTrue(state['service_available'])
        self.assertFalse(state['model_available'])
        self.assertEqual(state['catalog_status'], 'missing')
        def failed_probe():
            raise OSError('fixture unavailable')
        with TestClient(create_app(self.root, login_password='fixture-only', model_list_probe=failed_probe), base_url='http://127.0.0.1', headers={'Authorization': 'Basic a2l0OmZpeHR1cmUtb25seQ=='}) as failed:
            state = failed.get('/api/runtime').json()
            self.assertFalse(state['service_available'])
            self.assertEqual(state['models'], [])

    def test_malformed_model_configuration_does_not_break_readiness_or_settings(self):
        from scripts import index
        (self.root / 'knowledge').mkdir(exist_ok=True)
        (self.root / 'knowledge/fixture.txt').write_text('Synthetic readiness fixture')
        index.scan(root=self.root)
        path = self.root / 'config/ai.json'
        bad_values = [None, [], {'rag': []}, {'rag': None}, {'rag': 'invalid'}]
        bad_values += [{'rag': {'ollama_host': '127.0.0.1:11435', 'default_model': model}}
                       for model in ([], {}, 123, '', 'invalid model', 'x' * 201)]
        for value in bad_values:
            with self.subTest(value=value):
                path.write_text(json.dumps(value))
                state = self.client.get('/api/runtime')
                self.assertEqual(state.status_code, 200)
                self.assertEqual(state.json()['model'], '')
                self.assertFalse(state.json()['model_available'])
                self.assertTrue(state.json()['service_available'])
                self.assertEqual(self.client.get('/api/health').json()['status'], 'ready')
                self.assertEqual(self.client.get('/api/settings').status_code, 200)
        # A reviewed selection can still be saved through Settings, without rewriting config.
        selected = self.client.put('/api/runtime', headers=self.headers,
            json={'model': 'fixture:2b', 'confirm': True})
        self.assertEqual(selected.status_code, 200)
        self.assertEqual(selected.json()['model'], 'fixture:2b')
        self.assertTrue(selected.json()['model_available'])


if __name__ == '__main__':
    unittest.main()

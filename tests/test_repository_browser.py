"""Repository UI API tests use disposable host and SSD folders only."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi.testclient import TestClient
from offline_kit.web import create_app
from offline_kit import repository_browser


class RepositoryBrowserTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.root = self.base / 'ssd'
        self.root.mkdir()
        self.host = self.base / 'host'
        self.repo = self.host / 'example'
        (self.repo / '.git/objects').mkdir(parents=True)
        (self.repo / '.git/HEAD').write_text('ref: refs/heads/main\n')
        (self.repo / 'main.java').write_text('class Main {}')
        (self.repo / '.env').write_text('PRIVATE=fixture')
        self.client = TestClient(create_app(self.root, login_password='fixture-only'),
                                 base_url='http://127.0.0.1')
        self.client.auth = ('kit', 'fixture-only')
        self.addCleanup(self.client.close)
        self.headers = {'origin': 'http://127.0.0.1',
                        'x-csrf-token': self.client.get('/api/session').json()['csrf_token']}

    def scan(self):
        response = self.client.post('/api/repositories/discover', json={'path': str(self.host)}, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()['items']

    def copy(self, name='example'):
        token = self.scan()[0]['token']
        return self.client.post('/api/repositories/copy', json={'token': token, 'name': name}, headers=self.headers)

    def test_discover_copy_list_and_preview_without_catalog(self):
        self.assertEqual(self.client.get('/api/repositories').json()['items'], [])
        response = self.copy()
        self.assertEqual(response.status_code, 201, response.text)
        target = self.root / 'knowledge/repos/example'
        self.assertEqual((target / '.git/HEAD').read_text(), 'ref: refs/heads/main\n')
        self.assertEqual((target / '.env').read_text(), 'PRIVATE=fixture')
        self.assertTrue(self.repo.exists())
        items = self.client.get('/api/repositories').json()['items']
        self.assertEqual([item['path'] for item in items], ['knowledge/repos/example'])
        params = {'repo': items[0]['path']}
        files = self.client.get('/api/repositories/files', params=params).json()['entries']
        self.assertEqual([entry['name'] for entry in files], ['main.java'])
        params['path'] = 'main.java'
        self.assertEqual(self.client.get('/api/repositories/files', params=params).json()['text'], 'class Main {}')

    def test_scope_and_allowed_files(self):
        self.assertEqual(self.copy().status_code, 201)
        (self.root / 'projects/extra/.git').mkdir(parents=True)
        (self.root / 'knowledge/repos/example/movie.mp4').write_bytes(b'fixture')
        (self.root / 'knowledge/repos/example/.aws').mkdir()
        (self.root / 'knowledge/repos/example/.aws/credentials').write_text('fixture secret')
        (self.root / 'knowledge/repos/example/.DS_Store').write_text('fixture')
        default = self.client.get('/api/repositories').json()['items']
        self.assertEqual([item['path'] for item in default], ['knowledge/repos/example'])
        expanded = self.client.get('/api/repositories?scope=all').json()['items']
        self.assertEqual({item['path'] for item in expanded}, {'knowledge/repos/example', 'projects/extra'})
        files = self.client.get('/api/repositories/files', params={'repo':'knowledge/repos/example'}).json()['entries']
        self.assertNotIn('movie.mp4', [item['name'] for item in files])
        self.assertNotIn('.aws', [item['name'] for item in files])
        self.assertNotIn('.DS_Store', [item['name'] for item in files])

    def test_no_overwrite_and_no_traversal(self):
        self.assertEqual(self.copy().status_code, 201)
        self.assertEqual(self.copy().status_code, 409)
        self.assertEqual(self.copy('../escape').status_code, 400)
        self.assertFalse((self.root / 'knowledge/escape').exists())
        for path in ('../example/main.java', '.git/HEAD', '.env', 'secrets/credential.txt', '/etc/passwd'):
            result = self.client.get('/api/repositories/files', params={'repo': 'knowledge/repos/example', 'path': path})
            self.assertEqual(result.status_code, 400, result.text)

    def test_links_fail_and_partial_copy_is_removed(self):
        (self.repo / 'link').symlink_to(self.base)
        result = self.copy()
        self.assertEqual(result.status_code, 400, result.text)
        self.assertFalse((self.root / 'knowledge/repos/example').exists())

    def test_linked_destination_is_rejected(self):
        (self.root / 'knowledge').symlink_to(self.host)
        self.assertEqual(self.copy().status_code, 400)
        self.assertFalse((self.host / 'repos').exists())

    def test_budget_failure_removes_partial_copy(self):
        with patch.object(repository_browser, 'MAX_BYTES', 1):
            self.assertEqual(self.copy().status_code, 413)
        self.assertFalse((self.root / 'knowledge/repos/example').exists())

    def test_linked_worktrees_are_visible_but_not_copied(self):
        import shutil
        shutil.rmtree(self.repo / '.git')
        (self.repo / '.git').write_text('gitdir: /not/copied')
        self.assertEqual(self.scan()[0]['kind'], 'worktree')
        self.assertEqual(self.copy().status_code, 400)

    def test_partial_copies_are_hidden_and_nested_repos_found(self):
        self.assertEqual(self.copy().status_code, 201)
        (self.root / 'knowledge/repos/example/.copy-in-progress').mkdir()
        (self.root / 'knowledge/repos/team/other/.git').mkdir(parents=True)
        self.assertEqual([item['name'] for item in self.client.get('/api/repositories').json()['items']], ['other'])

    def test_scan_requires_csrf_and_source_cannot_be_replaced(self):
        response = self.client.post('/api/repositories/discover', json={'path': str(self.host)})
        self.assertEqual(response.status_code, 403)
        token = self.scan()[0]['token']
        self.repo.rename(self.host / 'old')
        self.repo.mkdir()
        response = self.client.post('/api/repositories/copy', json={'token': token, 'name': 'new'}, headers=self.headers)
        self.assertEqual(response.status_code, 409)

    def test_external_object_storage_rejected(self):
        (self.repo / '.git/objects/info').mkdir()
        (self.repo / '.git/objects/info/alternates').write_text('/outside/objects')
        self.assertEqual(self.copy().status_code, 400)

    def test_imported_sources_index_and_remain_protected(self):
        import importlib.util
        import sqlite3
        self.assertEqual(self.copy().status_code, 201)
        spec = importlib.util.spec_from_file_location('repository_index_fixture',
            Path(__file__).resolve().parents[1] / 'scripts/index.py')
        index = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(index)
        index.scan(root=self.root)
        with sqlite3.connect(self.root / 'index/catalog.sqlite') as con:
            rows = con.execute('SELECT id,path,parse_status FROM files').fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2], 'indexed')
        response = self.client.request('DELETE', f'/api/items/{rows[0][0]}',
            json={'confirm': True}, headers=self.headers)
        self.assertEqual(response.status_code, 403, response.text)
        self.assertTrue((self.root / rows[0][1]).exists())

    def test_source_formats_are_shared(self):
        from file_types import TEXT_EXTENSIONS
        from offline_kit.web import PREVIEW_EXTENSIONS, _categories
        self.assertIs(PREVIEW_EXTENSIONS, TEXT_EXTENSIONS)
        self.assertTrue({'.java', '.cs', '.kt', '.php', '.rb', '.vue', '.svelte', '.mjs', '.hpp'} <= TEXT_EXTENSIONS)
        self.assertEqual(_categories('knowledge/repos/example/main.java', 'knowledge'), ['Repos'])


if __name__ == '__main__':
    unittest.main()

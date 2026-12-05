"""Repository clone acquisition uses disposable roots and no external network."""
from pathlib import Path
import sys
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi.testclient import TestClient
from offline_kit.web import create_app
from offline_kit import web
from offline_kit import repository_library as library


class RepositoryLibraryTests(unittest.TestCase):
    def test_remote_validation_accepts_repo_urls_and_rejects_unsafe_forms(self):
        self.assertEqual(library.normalize_remote(' https://github.com/owner/project '),
                         'https://github.com/owner/project.git')
        self.assertEqual(library.normalize_remote('https://gitlab.com/group/sub/project.git'),
                         'https://gitlab.com/group/sub/project.git')
        for value in ('git@github.com:owner/project.git', 'http://github.com/owner/project',
                      'https://github.com/owner/project/issues', 'https://user@github.com/owner/project',
                      'https://github.com:8443/owner/project', 'https://127.0.0.1/owner/project',
                      'https://github.com/owner/%2e%2e/project', 'https://github.com/owner/project?token=x'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                library.normalize_remote(value)

    def test_commit_pin_requires_full_hex_object_id(self):
        digest = 'a' * 40
        self.assertEqual(library.validate_commit(digest), digest)
        with self.assertRaises(ValueError):
            library.validate_commit('main')

    def test_clone_publishes_only_verified_staged_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'ssd'; root.mkdir()
            def create_clone(_url, stage, _cancel, progress, _guard):
                (stage / '.git').mkdir()
                (stage / '.git' / 'HEAD').write_text('ref: refs/heads/main\n')
                (stage / 'README.md').write_text('offline alpha repository')
                progress(90)
            def git(*args, **_kwargs):
                if args[-1] == '--show-toplevel': return str(args[1])
                if args[-2:] == ('get-url', 'origin'): return 'https://github.com/owner/example.git'
                if args[-1] == 'HEAD': return 'a' * 40
                raise AssertionError(args)
            progress=[]
            with patch.object(library, '_require_public_addresses'), patch.object(library, '_run_clone', side_effect=create_clone), patch.object(library, '_git', side_effect=git):
                result=library.clone_remote(root, 'https://github.com/owner/example.git', 'example', 'job1',
                    threading.Event(), progress.append, lambda:None)
            final=root/'knowledge/repos/example'
            self.assertEqual(result['path'], 'knowledge/repos/example')
            self.assertTrue((final/'.git').is_dir())
            self.assertTrue((final/'README.md').is_file())
            self.assertFalse((final/'.clone-in-progress').exists())
            self.assertEqual(progress[-1],100)
            record=library.by_id(root,result['repository_id'])
            self.assertEqual(record['commit'],'a'*40)
            self.assertTrue(record['shallow'])
            self.assertGreater(record['bytes'],len('offline alpha repository'))

    def test_clone_pin_mismatch_leaves_no_ready_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'ssd';root.mkdir()
            def create_clone(_url,stage,_cancel,_progress,_guard):
                (stage/'.git').mkdir();(stage/'.git'/'HEAD').write_text('ref: refs/heads/main\n');(stage/'README.md').write_text('fixture')
            def git(*args,**_kwargs):
                if args[-1]=='--show-toplevel':return str(args[1])
                if args[-2:]==('get-url','origin'):return 'https://github.com/owner/example.git'
                if args[-1]=='HEAD':return 'b'*40
                return ''
            with patch.object(library,'_require_public_addresses'),patch.object(library,'_run_clone',side_effect=create_clone),patch.object(library,'_git',side_effect=git):
                with self.assertRaisesRegex(library.CloneFailure,'did not match'):
                    library.clone_remote(root,'https://github.com/owner/example.git','example','job2',
                        threading.Event(),lambda _value:None,lambda:None,'a'*40)
            self.assertFalse((root/'knowledge/repos/example').exists())
            self.assertFalse(list((root/'knowledge/repos').glob('.repo-stage-*')))
            self.assertEqual(library.records(root),{})

    def test_cancelled_clone_cleans_stage_and_never_publishes(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'ssd';root.mkdir()
            cancel=threading.Event()
            def cancel_clone(_url,_stage,_cancel,_progress,_guard):
                cancel.set()
                raise library.CloneFailure('Clone cancelled.')
            with patch.object(library,'_require_public_addresses'),patch.object(library,'_run_clone',side_effect=cancel_clone):
                with self.assertRaisesRegex(library.CloneFailure,'cancelled'):
                    library.clone_remote(root,'https://github.com/owner/example.git','example','job-cancelled',
                        cancel,lambda _value:None,lambda:None)
            self.assertFalse((root/'knowledge/repos/example').exists())
            self.assertFalse(list((root/'knowledge/repos').glob('.repo-stage-*')))
            self.assertEqual(library.records(root),{})

    def test_clone_endpoint_requires_confirmation_valid_url_and_csrf(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'ssd';root.mkdir()
            calls=[]
            def runner(kind,args,cancel,progress):
                calls.append((kind,args));progress(20);return True
            client=TestClient(create_app(root,login_password='fixture-only',job_runner=runner),
                base_url='http://127.0.0.1',headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='})
            self.addCleanup(client.close)
            headers={'origin':'http://127.0.0.1','x-csrf-token':client.get('/api/session').json()['csrf_token']}
            body={'url':'https://github.com/owner/example','confirm':True}
            self.assertEqual(client.post('/api/repositories/clone',json=body).status_code,403)
            self.assertEqual(client.post('/api/repositories/clone',json={**body,'confirm':False},headers=headers).status_code,400)
            self.assertEqual(client.post('/api/repositories/clone',json={**body,'url':'https://github.com/owner/example/issues'},headers=headers).status_code,400)
            response=client.post('/api/repositories/clone',json=body,headers=headers)
            self.assertEqual(response.status_code,202,response.text)
            for _ in range(100):
                job=client.get('/api/jobs/'+response.json()['id']).json()
                if job['state']=='completed':break
                time.sleep(.01)
            self.assertEqual(job['state'],'completed')
            self.assertEqual(calls[0][0],'repository_clone')
            self.assertEqual(calls[0][1]['url'],'https://github.com/owner/example.git')

    def test_repository_chat_requires_index_and_passes_contained_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve()/'ssd';(root/'knowledge/repos/alpha/.git').mkdir(parents=True)
            repository_id='repo-fixture-id'
            with library._catalog(root) as con:
                con.execute('''INSERT INTO repo_library(repository_id,path,source_kind,source_url,commit_hash,
                    shallow,bytes,acquisition_status,indexing_status,acquired_at,error)
                    VALUES(?,?,?,?,?,1,100,'ready','not_indexed',1,NULL)''',
                    (repository_id,'knowledge/repos/alpha','remote','https://github.com/owner/alpha.git','a'*40))
            jobs=[]
            def runner(kind,args,cancel,progress):
                jobs.append((kind,args));progress(1);return True
            client=TestClient(create_app(root,login_password='fixture-only',job_runner=runner),base_url='http://127.0.0.1',
                headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='})
            self.addCleanup(client.close)
            headers={'origin':'http://127.0.0.1','x-csrf-token':client.get('/api/session').json()['csrf_token']}
            body={'repository_id':repository_id,'prompt':'What does this module do?'}
            self.assertEqual(client.post('/api/repositories/ask',json=body,headers=headers).status_code,409)
            started=client.post(f'/api/repositories/{repository_id}/index',json={},headers=headers)
            self.assertEqual(started.status_code,202,started.text)
            for _ in range(100):
                job=client.get('/api/jobs/'+started.json()['id']).json()
                if job['state'] in {'completed','failed','cancelled'}:break
                time.sleep(.01)
            self.assertEqual(job['state'],'completed')
            self.assertEqual(jobs[0][0],'repository_index')
            self.assertEqual(library.by_id(root,repository_id)['indexing_status'],'indexed')
            with sqlite3.connect(root/'index/catalog.sqlite') as con:
                con.executescript('''CREATE TABLE files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,body TEXT,parse_status TEXT,duplicate_of INTEGER);
                    CREATE VIRTUAL TABLE files_fts USING fts5(name,path,body);''')
                con.execute("INSERT INTO files VALUES(1,'knowledge/repos/alpha/README.md','README.md','alpha unique marker','indexed',NULL)")
                con.execute("INSERT INTO files VALUES(2,'knowledge/repos/other/README.md','README.md','alpha unique marker','indexed',NULL)")
                con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(1,'README.md','knowledge/repos/alpha/README.md','alpha unique marker')")
                con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(2,'README.md','knowledge/repos/other/README.md','alpha unique marker')")
            search=client.get(f'/api/repositories/{repository_id}/search',params={'q':'alpha unique'},headers=headers)
            self.assertEqual(search.status_code,200,search.text)
            self.assertEqual([item['path'] for item in search.json()['items']],['knowledge/repos/alpha/README.md'])
            with patch.object(web,'local_answer',return_value=('Local scoped answer',[{'label':'knowledge/repos/alpha/main.py:1-4'}])) as answer:
                response=client.post('/api/repositories/ask',json=body,headers=headers)
            self.assertEqual(response.status_code,200,response.text)
            self.assertFalse(response.json()['saved'])
            self.assertEqual(response.json()['citations'][0]['label'],'knowledge/repos/alpha/main.py:1-4')
            self.assertEqual(answer.call_args.kwargs['path_scope'],'knowledge/repos/alpha/')


if __name__ == '__main__':
    unittest.main()

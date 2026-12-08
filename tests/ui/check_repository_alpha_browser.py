"""Exercise the Repos alpha journey with a disposable SSD and a fake Git job.

Run: python3 tests/ui/check_repository_alpha_browser.py
"""
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import uvicorn
from playwright.sync_api import sync_playwright, expect

SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE / 'src'))
sys.path.insert(0, str(SOURCE / 'scripts'))
from offline_kit import repository_library, web
from offline_kit.web import create_app


with tempfile.TemporaryDirectory(prefix='repository-alpha-') as temporary:
    root = Path(temporary).resolve() / 'ssd'
    root.mkdir()

    def runner(kind, args, cancel, progress):
        if cancel.is_set():
            return False
        if kind == 'repository_clone':
            target = root / 'knowledge/repos' / args['name']
            (target / '.git').mkdir(parents=True)
            (target / '.git/HEAD').write_text('ref: refs/heads/main\n')
            (target / 'README.md').write_text('# Safe offline library\n<script>window.repoExecuted=true</script>\n![remote](https://example.invalid/image.png)')
            (target / 'src/nested').mkdir(parents=True)
            (target / 'src/nested/example.py').write_text('def example():\n    return 42\n')
            (target / 'long.py').write_text('# Preview bound fixture\n' + 'x = 1\n' * 12000)
            (target / 'binary.py').write_bytes(b'\x00binary')
            (target / 'empty').mkdir()
            (target / 'constructor').mkdir()
            (target / 'constructor/check.py').write_text('value = 1\n')
            with repository_library._catalog(root) as con, con:
                con.execute('''INSERT INTO repo_library(repository_id,path,source_kind,source_url,commit_hash,
                    shallow,bytes,acquisition_status,indexing_status,acquired_at,error)
                    VALUES('browser-fixture',?,?,?,?,1,128,'ready','not_indexed',1,NULL)''',
                    (f"knowledge/repos/{args['name']}", 'remote', args['url'], 'a' * 40))
        elif kind == 'repository_index':
            with repository_library.closing(repository_library.sqlite3.connect(root / 'index/catalog.sqlite')) as con, con:
                con.executescript('''CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY,path TEXT,name TEXT,
                    body TEXT,parse_status TEXT,duplicate_of INTEGER);
                    CREATE VIRTUAL TABLE IF NOT EXISTS files_fts USING fts5(name,path,body);''')
                con.execute("INSERT INTO files VALUES(1,'knowledge/repos/browser-fixture/README.md','README.md',?,'indexed',NULL)",
                            ('fixture alpha describes a safe offline library',))
                con.execute("INSERT INTO files_fts(rowid,name,path,body) VALUES(1,'README.md','knowledge/repos/browser-fixture/README.md',?)",
                            ('fixture alpha describes a safe offline library',))
            progress(1)
        return True

    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    origin = f'http://127.0.0.1:{port}'
    app = create_app(root, SOURCE / 'frontend/dist', login_password='fixture-only',
                     model_probe=lambda _: False, job_runner=runner)
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started, 'Fixture server did not start'
        with sync_playwright() as playwright, patch.object(
                web, 'local_answer', return_value=('Scoped fixture answer', [{'label':'README.md:1-1'}])):
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(http_credentials={'username':'kit','password':'fixture-only'},
                                    viewport={'width':1440,'height':1000})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(origin + '/') else route.abort())
            page.goto(origin)
            page.get_by_role('navigation').get_by_role('button', name='Library', exact=True).click()
            page.get_by_role('group', name='Library categories').get_by_role('button', name='Repos', exact=True).click()
            page.get_by_role('button', name='Add repos', exact=True).click()
            page.get_by_role('button', name='From Github', exact=True).click()
            page.get_by_label('Public HTTPS repository URL').fill('https://github.com/owner/browser-fixture')
            page.get_by_role('button', name='Clone repository', exact=True).click()
            expect(page.get_by_role('status').filter(has_text='Clone complete')).to_be_visible(timeout=10000)
            page.locator('.repos-select').filter(has_text='browser-fixture').click()
            tree=page.get_by_role('navigation', name='Repository file explorer')
            failed_folder = []
            def transient_folder(route):
                path = parse_qs(urlsplit(route.request.url).query).get('path', [''])[0]
                if path == 'src/nested' and not failed_folder:
                    failed_folder.append(path)
                    route.fulfill(status=503, json={'detail':'Temporary fixture failure'})
                else:
                    route.continue_()
            page.route('**/api/repositories/files?*', transient_folder)
            # Filter before opening any folder: this must discover uncached descendants.
            page.get_by_label('Filter repository files').fill('example.py')
            expect(tree.get_by_role('alert')).to_contain_text('src/nested')
            tree.get_by_role('button', name='Retry', exact=True).click()
            expect(tree.get_by_role('treeitem', name='example.py', exact=True)).to_be_visible()
            expect(tree.get_by_role('alert')).to_have_count(0)
            expect(tree.get_by_role('treeitem', name='src', exact=True)).to_be_visible()
            page.get_by_label('Filter repository files').fill('no-such-file-fixture')
            expect(tree).to_contain_text('No matching files.')
            page.get_by_label('Filter repository files').fill('')
            # A temporary search expansion must not alter the manually collapsed state.
            expect(tree.get_by_role('treeitem', name='example.py')).to_have_count(0)
            tree.get_by_role('treeitem', name='constructor', exact=True).click()
            expect(tree.get_by_role('treeitem', name='check.py', exact=True)).to_be_visible()
            tree.get_by_role('treeitem', name='src', exact=True).focus()
            page.keyboard.press('ArrowRight')
            expect(tree.get_by_role('treeitem', name='src', exact=True)).to_have_attribute('aria-expanded','true')
            page.keyboard.press('ArrowRight')
            expect(tree.get_by_role('treeitem', name='nested', exact=True)).to_be_focused()
            page.keyboard.press('Home')
            expect(tree.locator('.repos-tree-entry').first).to_be_focused()
            page.keyboard.press('End')
            expect(tree.locator('.repos-tree-entry').last).to_be_focused()
            page.keyboard.press('ArrowUp')
            expect(tree.locator('.repos-tree-entry').nth(tree.locator('.repos-tree-entry').count()-2)).to_be_focused()
            page.keyboard.press('ArrowDown')
            expect(tree.locator('.repos-tree-entry').last).to_be_focused()
            tree.get_by_role('treeitem', name='nested', exact=True).click()
            tree.get_by_role('treeitem', name='example.py', exact=True).click()
            expect(page.locator('.repos-preview')).to_contain_text('return 42')
            expect(tree.get_by_role('treeitem', name='example.py', exact=True)).to_be_focused()
            expect(tree.get_by_role('treeitem', name='example.py')).to_have_attribute('aria-current','true')
            tree.get_by_role('treeitem', name='src', exact=True).click()
            tree.get_by_role('treeitem', name='src', exact=True).click()
            expect(tree.get_by_role('treeitem', name='example.py')).to_be_visible()
            tree.get_by_role('treeitem', name='example.py').focus()
            page.keyboard.press('ArrowLeft')
            expect(tree.get_by_role('treeitem', name='nested', exact=True)).to_be_focused()
            page.get_by_label('Filter repository files').fill('example.py')
            expect(tree.get_by_role('treeitem', name='src', exact=True)).to_be_visible()
            expect(tree.get_by_role('treeitem', name='example.py')).to_be_visible()
            expect(tree.get_by_role('treeitem', name='README.md')).to_have_count(0)
            page.get_by_label('Filter repository files').fill('')
            tree.get_by_role('treeitem', name='long.py', exact=True).click()
            expect(page.locator('.repos-preview')).to_contain_text('Preview limited to 64 KB.')
            assert len(page.locator('.repos-source').inner_text()) == 64000
            tree.get_by_role('treeitem', name='binary.py', exact=True).click()
            expect(page.locator('.repos-preview')).to_contain_text('Binary files cannot be previewed as text.')
            tree.get_by_role('treeitem', name='README.md', exact=True).click()
            expect(page.locator('.repos-markdown h1')).to_have_text('Safe offline library')
            assert page.evaluate('window.repoExecuted') is None
            assert page.locator('.repos-preview img, .repos-preview script').count()==0
            page.get_by_role('button',name='Source',exact=True).click()
            expect(page.locator('.repos-source')).to_contain_text('<script>')
            (root / 'knowledge/repos/browser-fixture/refreshed.py').write_text('updated = True\n')
            expect(tree.get_by_role('treeitem', name='refreshed.py', exact=True)).to_have_count(0)
            page.get_by_role('button', name='Refresh', exact=True).click()
            expect(tree.get_by_role('treeitem', name='refreshed.py', exact=True)).to_be_visible()
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            page.get_by_role('button', name='Index repository', exact=True).click()
            expect(page.get_by_text('Index status: ready', exact=True)).to_be_visible(timeout=10000)
            repo_files = page.get_by_role('region', name='Repository files')
            repo_files.get_by_label('Search this repository').fill('safe offline')
            search_responses = []
            page.on('response', lambda response: search_responses.append(response) if '/search?' in response.url else None)
            repo_files.get_by_role('button', name='Search', exact=True).click()
            expect(page.locator('.repos-search-results')).to_be_visible()
            assert search_responses[-1].json()['items'], search_responses[-1].json()
            expect(page.locator('.repos-search-results')).to_contain_text('README.md')
            repo_files.get_by_label('Ask about this repository').fill('What does this project describe?')
            repo_files.get_by_role('button', name='Ask locally', exact=True).click()
            expect(page.locator('.repos-answer')).to_contain_text('Scoped fixture answer')
            expect(page.locator('.repos-answer')).to_contain_text('README.md:1-1')
            assert not errors, errors
            browser.close()
            print('PASS: nested explorer, keyboard, safe previews, narrow layout and clone/index/scoped retrieval fixture')
    finally:
        server.should_exit = True
        thread.join(timeout=10)

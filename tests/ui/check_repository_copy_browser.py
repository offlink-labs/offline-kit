"""Exercise copy feedback with a long list against a disposable SSD and host.

Run: python3 tests/ui/check_repository_copy_browser.py
"""
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time

import uvicorn
from playwright.sync_api import sync_playwright, expect

SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE / 'src'))
from offline_kit.web import create_app

with tempfile.TemporaryDirectory(prefix='repository-copy-') as temporary:
    base = Path(temporary).resolve()
    root = base / 'ssd'
    root.mkdir()
    host = base / 'host'
    for index in range(40):
        repo = host / f'example-{index:02}'
        (repo / '.git').mkdir(parents=True)
        (repo / '.git/HEAD').write_text('ref: refs/heads/main\n')
        (repo / 'hello.py').write_text('print("fixture")\n')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    origin = f'http://127.0.0.1:{port}'
    app = create_app(root, SOURCE / 'frontend/dist', login_password='fixture-only', model_probe=lambda _: False)
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started, 'Fixture server did not start'
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(http_credentials={'username':'kit', 'password':'fixture-only'}, viewport={'width':1440, 'height':900})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(origin + '/') else route.abort())
            page.goto(origin)
            page.get_by_role('navigation').get_by_role('button', name='Library', exact=True).click()
            page.get_by_role('group', name='Library categories').get_by_role('button', name='Repos', exact=True).click()
            page.get_by_role('button', name='Find on this computer').click()
            page.get_by_label('Folder to search').fill(str(host))
            page.get_by_role('button', name='Find repositories', exact=True).click()
            buttons = page.get_by_role('button', name='Copy to SSD', exact=True)
            expect(buttons).to_have_count(40)
            expect(page.locator('.category-scope-actions').get_by_role('button', name='See more')).to_be_visible()
            heading = page.get_by_role('heading', name='Copy example-00 to SSD', exact=True)
            for width in (1440, 390):
                page.set_viewport_size({'width':width, 'height':900})
                buttons.first.click()
                expect(heading).to_be_focused()
                expect(heading).to_be_in_viewport()
                assert not (root / 'knowledge/repos/example-00').exists()
                page.get_by_role('button', name='Cancel', exact=True).click()
                expect(buttons.first).to_be_focused()
                expect(buttons.first).to_be_in_viewport()
            buttons.first.click()
            page.get_by_label('Folder name on SSD').fill('../invalid')
            page.get_by_role('button', name='Copy repository', exact=True).click()
            alert = page.locator('.repos-confirm [role=alert]')
            expect(alert).to_contain_text('Choose a folder name')
            expect(alert).to_be_focused()
            expect(alert).to_be_in_viewport()
            page.get_by_label('Folder name on SSD').fill('copied-fixture')
            page.get_by_role('button', name='Copy repository', exact=True).click()
            notice = page.locator('.catalog-notice[role=status]')
            expect(notice).to_contain_text('Copied to knowledge/repos/copied-fixture')
            expect(notice).to_be_focused()
            expect(notice).to_be_in_viewport()
            target = root / 'knowledge/repos/copied-fixture'
            assert (target / 'hello.py').read_bytes() == (host / 'example-00/hello.py').read_bytes()
            assert (target / '.git/HEAD').exists()
            expect(page.get_by_role('list', name='SSD repositories')).to_contain_text('copied-fixture')
            buttons.first.click()
            page.get_by_label('Folder name on SSD').fill('copied-fixture')
            page.get_by_role('button', name='Copy repository', exact=True).click()
            expect(alert).to_contain_text('already exists')
            expect(alert).to_be_in_viewport()
            assert not errors, errors
            browser.close()
            print('PASS: long-list confirmation, mobile/desktop focus, cancel, visible errors, real copy, SSD refresh, overwrite protection')
    finally:
        server.should_exit = True
        thread.join(timeout=10)

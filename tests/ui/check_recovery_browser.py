"""Run the interactive recovery fixture and verify its production browser states."""
import json
import os
from pathlib import Path
import queue
import socket
import subprocess
import sys
import threading
import time

from playwright.sync_api import sync_playwright, expect

BASE = 'http://127.0.0.1:8022'
with socket.socket() as probe:
    if probe.connect_ex(('127.0.0.1', 8022)) == 0:
        raise RuntimeError('Port 8022 is already occupied; stop your fixture before running this check')

process = subprocess.Popen([sys.executable, str(Path(__file__).with_name('recovery_fixture.py'))],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
lines = queue.Queue()
def collect():
    for line in process.stdout:
        lines.put(line.rstrip())
threading.Thread(target=collect, daemon=True).start()

def wait_for(prefix):
    deadline = time.monotonic() + 15
    output = []
    while time.monotonic() < deadline:
        try:
            line = lines.get(timeout=.2)
        except queue.Empty:
            if process.poll() is not None:
                break
            continue
        output.append(line)
        if line.startswith(prefix):
            return
    raise AssertionError(f'Missing fixture output {prefix}: {output}')

try:
    wait_for('READY ')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(http_credentials={'username':'kit','password':'fixture-only'})
        urls, errors, checks = [], [], []
        def local_only(route):
            if not route.request.url.startswith(BASE + '/'):
                urls.append(route.request.url)
                route.abort()
            else:
                route.continue_()
        page.route('**/*', local_only)
        page.on('pageerror', lambda error: errors.append(str(error)))

        def navigate(name):
            page.get_by_role('navigation', name='Main navigation').get_by_role('button', name=name, exact=True).click()
            expect(page.locator('#view-title')).to_be_visible()

        def mode(name):
            process.stdin.write(name + '\n')
            process.stdin.flush()
            wait_for('STATE ' + ('ready' if name == 'restore' else name) + ';')
            page.reload(wait_until='domcontentloaded')

        def chat():
            navigate('Chat')
            page.get_by_label('Ask a local question').fill('recovery cabinet')
            page.get_by_role('button', name='Send', exact=True).click()
            expect(page.get_by_role('log', name='Messages')).to_contain_text('seven blue notebooks')

        page.goto(BASE, wait_until='domcontentloaded')
        chat()
        mode('missing-model')
        navigate('Settings')
        expect(page.get_by_text('Selected model unavailable', exact=True)).to_be_visible()
        navigate('Chat')
        expect(page.get_by_text('Local model needed', exact=True)).to_be_visible()
        expect(page.get_by_role('button', name='Send', exact=True)).to_be_disabled()
        mode('restore')
        chat()
        checks.append('Missing model with reachable service: Settings warning, Chat disabled, restore answers')

        mode('missing-catalog')
        navigate('Home')
        expect(page.locator('.home-summary')).to_contain_text('Catalog unavailable')
        navigate('Settings')
        expect(page.get_by_text('Not indexed', exact=True)).to_be_visible()
        navigate('Library')
        expect(page.get_by_role('alert')).to_contain_text('catalog is unavailable')
        mode('restore')
        navigate('Library')
        expect(page.locator('.library-card').filter(has_text='Recovery guide')).to_be_visible()
        checks.append('Missing catalog: Home/Settings diagnostics, Library error, restore shows original item')

        mode('missing-ssd')
        navigate('Home')
        expect(page.locator('.home-summary')).to_contain_text('Drive unavailable')
        navigate('Settings')
        expect(page.get_by_role('button', name='Retry settings', exact=True)).to_be_visible()
        navigate('Chat')
        expect(page.get_by_role('button', name='Send', exact=True)).to_be_disabled()
        mode('restore')
        chat()
        navigate('Library')
        expect(page.locator('.library-card').filter(has_text='Recovery guide')).to_be_visible()
        checks.append('Missing temporary root: drive unavailable, Settings retry, Chat disabled, restore recovers')
        assert not urls, urls
        assert not errors, errors
        print(json.dumps({'browser': browser.version, 'checks': checks,
            'external_requests': urls, 'javascript_errors': errors,
            'limitations': ['Synthetic model and local temporary root; no physical unmount or real inference.',
                            'M1 manual results are recorded separately in the acceptance documents.']}, indent=2))
        browser.close()
finally:
    if process.poll() is None:
        process.stdin.write('quit\n')
        process.stdin.flush()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(timeout=5)
    process.stdin.close()
    process.stdout.close()
if process.returncode:
    raise RuntimeError(f'Fixture exited with {process.returncode}')

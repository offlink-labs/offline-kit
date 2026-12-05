"""UPI-02 browser checks: loopback fixtures only, no hardware or mobile claims.

Requires existing Playwright/browser installation and both built frontend outputs.
Run from a disposable source copy: python3 tests/ui/check_foundations_browser.py --output /tmp/evidence
"""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]

@contextmanager
def serve(command, port, log):
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1', port)) == 0:
            raise RuntimeError(f'Port {port} is already in use; no existing process was stopped')
    with log.open('w') as output:
        process = subprocess.Popen(command, cwd=ROOT, stdout=output, stderr=output)
        try:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError(log.read_text())
                try:
                    with urlopen(f'http://127.0.0.1:{port}/', timeout=.2):
                        break
                except HTTPError as exc:
                    if port == 8020 and exc.code == 401:
                        break
                    raise
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError('Fixture did not start')
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill(); process.wait()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(); out = args.output; out.mkdir(parents=True, exist_ok=True)
    assert not (ROOT/'frontend/dist/review.html').exists()
    assert all('Unified frontend foundation review' not in path.read_text() for path in (ROOT/'frontend/dist/assets').glob('*.js'))
    checks, errors, external = [], [], []
    with serve([sys.executable, 'tests/ui/all_tabs_fixture.py'], 8020, out/'desktop.log'), serve(
        [sys.executable, '-m', 'http.server', '8031', '--bind', '127.0.0.1', '--directory', str(ROOT/'frontend/review-dist')], 8031, out/'review.log'), sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(http_credentials={'username':'kit','password':'fixture-only'}, viewport={'width':1440,'height':1000})
        def local_only(route):
            if route.request.url.startswith(('http://127.0.0.1:8020/', 'http://127.0.0.1:8031/')):
                route.continue_()
            else:
                external.append(route.request.url);route.abort()
        context.route('**/*', local_only)
        page = context.new_page();page.on('pageerror', lambda error:errors.append(str(error)))
        page.goto('http://127.0.0.1:8031/review.html', wait_until='networkidle')
        for platform in ['desktop','mobile']:
            panel=page.locator(f'[data-platform="{platform}"]')
            panel.get_by_label('Search fixture content').fill('field')
            panel.get_by_role('button',name='Field Notes',exact=True).click()
            expect(panel.get_by_text('Publisher authentication not established',exact=True)).to_be_visible()
            panel.get_by_role('button',name='Simulate missing source').click()
            if platform=='mobile':
                expect(panel.get_by_role('button',name='Select SSD folder',exact=True)).to_be_visible()
                panel.get_by_role('button',name='Fixture: verified phone copy').click()
                expect(panel.get_by_text('Ready offline',exact=True)).to_be_visible()
            else:
                expect(panel.get_by_role('button',name='Reconnect source')).to_be_visible()
            expect(panel.get_by_label('Search fixture content')).to_have_value('field')
            panel.get_by_label('Review state').select_option('integrity_failed')
            expect(panel.get_by_text('Verification failed',exact=True)).to_be_visible()
            panel.get_by_role('button',name='Return to results').click()
            expect(panel.get_by_role('heading',name='Field Notes',exact=True)).to_be_visible()
            panel.get_by_role('button',name='Cancel operation').click()
            expect(panel.get_by_text('Operation cancelled',exact=True)).to_be_visible()
            trigger=panel.get_by_role('button',name='Preview Delete memory' if platform=='desktop' else 'Preview Remove device copy')
            trigger.click(); dialog=page.get_by_role('dialog')
            expect(dialog.get_by_role('button',name='Cancel',exact=True)).to_be_focused()
            page.keyboard.press('Shift+Tab')
            expect(dialog.get_by_role('button',name='Confirm fixture preview')).to_be_focused()
            page.keyboard.press('Escape');expect(dialog).not_to_be_visible();expect(trigger).to_be_focused()
        checks.append('Paired query/item recovery, readiness, provenance, cancellation and dialog keyboard focus')
        for theme in ['light','dark','contrast']:
            page.get_by_label('Theme',exact=True).select_option(theme)
            for size,width in [('100',1440),('150',390),('200',320)]:
                page.get_by_label('Text size',exact=True).select_option(size);page.set_viewport_size({'width':width,'height':900})
                assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),('review',theme,size,width)
            page.get_by_label('Text size',exact=True).select_option('100');page.set_viewport_size({'width':1440,'height':1000})
        page.get_by_label('Theme',exact=True).select_option('light');page.screenshot(path=str(out/'paired-light.png'),full_page=True)
        page.set_viewport_size({'width':390,'height':844});page.get_by_label('Theme',exact=True).select_option('dark')
        page.screenshot(path=str(out/'paired-narrow-dark.png'),full_page=True)
        checks.append('Paired layouts: light/dark/high-contrast at 320–1440 px and 100/150/200% text size')
        page.goto('http://127.0.0.1:8020/',wait_until='networkidle')
        def navigate(name):
            menu=page.get_by_role('button',name='Menu',exact=True)
            if menu.is_visible() and menu.get_attribute('aria-expanded')=='false':menu.click()
            page.get_by_role('navigation',name='Main navigation').get_by_role('button',name=name,exact=True).click()
            page.wait_for_load_state('networkidle')
            if name in ('Search','Library'):
                expect(page.get_by_role('region',name='Search results' if name=='Search' else 'Library items',exact=True)).to_have_attribute('aria-busy','false')
            elif name=='Settings':
                expect(page.get_by_label('Display name (optional)')).to_be_visible()
            elif name=='Download':
                expect(page.get_by_role('button',name='Preview plan for Reference',exact=True)).to_be_visible()
            elif name=='Home':
                expect(page.locator('.home-loading')).not_to_be_visible()
                expect(page.locator('.home-summary')).to_be_visible()
            elif name=='Chat':
                expect(page.get_by_label('Local model',exact=True)).to_be_enabled()
        page.set_viewport_size({'width':1440,'height':1000});navigate('Settings')
        page.get_by_label('Theme',exact=True).select_option('dark');page.get_by_label('Text size',exact=True).select_option('150')
        page.get_by_label('Motion',exact=True).select_option('reduce')
        page.reload(wait_until='networkidle');navigate('Settings')
        expect(page.get_by_label('Text size',exact=True)).to_have_value('150')
        data=page.evaluate('Object.fromEntries(Object.entries(localStorage))')
        assert set(data)=={'offline-kit.presentation.v1'}
        assert set(json.loads(data['offline-kit.presentation.v1']))=={'version','theme','textSize','motion'}
        checks.append('Versioned presentation persists across reload; storage contains only four allowed fields')
        page.get_by_role('button',name='Reset appearance').click()
        trigger=page.get_by_role('button',name='Delete memory',exact=True)
        trigger.click();dialog=page.get_by_role('dialog',name='Delete memory')
        expect(dialog.get_by_role('button',name='Cancel',exact=True)).to_be_focused()
        page.keyboard.press('Escape');expect(trigger).to_be_focused()
        assert page.request.get('http://127.0.0.1:8020/api/conversations').json()['items']
        checks.append('Desktop Delete memory preview cancels without deleting fixture memory')
        page.route('**/api/memory',lambda route:route.fulfill(status=503,json={'detail':'Fixture memory unavailable'}))
        trigger.click();dialog.get_by_role('button',name='Delete memory',exact=True).click()
        expect(dialog.get_by_role('alert')).to_contain_text('Fixture memory unavailable')
        dialog.get_by_role('button',name='Cancel',exact=True).click();page.unroute('**/api/memory')
        checks.append('Failed deletion keeps an actionable error inside the modal and permits cancellation')
        navigate('Search');page.get_by_label('Search your local catalog').fill('field')
        page.locator('.catalog-search').get_by_role('button',name='Search',exact=True).click()
        page.get_by_role('button',name='Field guide — reference notes',exact=True).click()
        expect(page.get_by_text('Publisher authentication not established',exact=True)).to_be_visible()
        page.route('**/api/catalog?**',lambda route:route.fulfill(status=503,body='{}',content_type='application/json'))
        page.locator('.catalog-search').get_by_role('button',name='Search',exact=True).click()
        expect(page.get_by_role('button',name='Retry search')).to_be_visible()
        expect(page.locator('.catalog-detail').get_by_text('Readiness needs recheck',exact=True)).to_be_visible()
        expect(page.locator('.detail-heading')).to_contain_text('Field guide')
        page.unroute('**/api/catalog?**');page.get_by_role('button',name='Retry search').click()
        expect(page.get_by_label('Search your local catalog')).to_have_value('field')
        expect(page.locator('.detail-heading')).to_contain_text('Field guide')
        expect(page.get_by_role('region',name='Search results')).to_have_attribute('aria-busy','false')
        expect(page.locator('.catalog-detail').get_by_text('Readiness needs recheck',exact=True)).to_be_visible()
        page.get_by_role('button',name='Refresh item details',exact=True).click()
        expect(page.locator('.catalog-detail').get_by_text('Ready offline',exact=True)).to_be_visible()
        checks.append('Production search retries retain query/detail after 503; readiness requires a fresh detail check')
        for name in ['Home','Chat','Search','Library','Download','Settings']:
            navigate(name)
            for width,size in [(1440,100),(390,150),(320,200)]:
                page.set_viewport_size({'width':width,'height':900});page.evaluate(f'document.documentElement.style.fontSize="{size}%"')
                assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),(name,width,size)
            page.evaluate('document.documentElement.style.fontSize="100%"');page.set_viewport_size({'width':1440,'height':1000})
        checks.append('All six production screens: 320–1440 px reflow at 100–200% text size')
        navigate('Library');page.screenshot(path=str(out/'desktop-library.png'),full_page=True)
        page.emulate_media(forced_colors='active',reduced_motion='reduce');page.set_viewport_size({'width':390,'height':844})
        assert not page.evaluate('document.documentElement.scrollWidth>innerWidth')
        checks.append('Forced colors and system reduced motion remain usable in narrow desktop library')
        denied=context.new_page();denied.on('pageerror',lambda error:errors.append(str(error)))
        denied.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new DOMException('Denied','SecurityError')}})")
        denied.goto('http://127.0.0.1:8031/review.html',wait_until='networkidle')
        denied.get_by_label('Theme',exact=True).select_option('dark')
        expect(denied.get_by_role('status').filter(has_text='Browser storage is unavailable')).to_be_visible()
        assert denied.locator('html').get_attribute('data-theme')=='dark'
        checks.append('Denied browser storage preserves session appearance and announces persistence failure')
        assert not errors,errors;assert not external,external
        browser.close()
    report={'status':'passed','checks':checks,'console_errors':errors,'external_requests':external,
            'limits':'Chromium fixture evidence only; no mobile production build, real file grants, VoiceOver or physical-device acceptance.'}
    (out/'browser-checks.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    main()

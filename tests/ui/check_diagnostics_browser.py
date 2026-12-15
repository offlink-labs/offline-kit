"""Production-bundle support flow against catalog_fixture.py on port 8019.

Run the fixture separately with the provisioned web interpreter. This check
uses only synthetic data, blocks external traffic and saves evidence to /tmp.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = 'http://127.0.0.1:8019'
evidence = Path('/tmp/offline-kit-diagnostics-evidence')
evidence.mkdir(exist_ok=True)
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    try:
        context = browser.new_context(http_credentials={'username':'kit','password':'fixture-only'},
                                      viewport={'width':1440,'height':1000}, accept_downloads=True)
        external, errors = [], []
        def local_only(route):
            if route.request.url.startswith(BASE + '/'):
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()
        context.route('**/*', local_only)
        page = context.new_page()
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(BASE)
        page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Settings', exact=True).click()
        create = page.get_by_role('button', name='Create support report', exact=True)
        create.click()
        preview = page.get_by_label('Complete support report')
        expect(preview).to_be_visible()
        expect(page.get_by_role('heading', name='Preview support report')).to_be_focused()
        original = json.loads(preview.inner_text())
        assert original['diagnostics']['events']
        assert 'fixture:1b' not in preview.inner_text()
        page.get_by_label('Include recent diagnostic events').uncheck()
        assert json.loads(preview.inner_text())['diagnostics'] == {'status':'excluded','events':[]}
        with page.expect_download() as download:
            page.get_by_role('button', name='Export report', exact=True).click()
        assert Path(download.value.path()).read_text() == preview.inner_text()
        assert download.value.suggested_filename == 'offline-kit-support-report.json'
        page.get_by_label('Include recent diagnostic events').check()
        assert json.loads(preview.inner_text()) == original
        assert page.evaluate('Object.values(localStorage).some(v=>v.includes("backend_started"))') is False
        assert page.evaluate('Object.values(sessionStorage).some(v=>v.includes("backend_started"))') is False

        for theme in ('light','dark','contrast'):
            page.evaluate('(theme)=>document.documentElement.dataset.theme=theme', theme)
            page.locator('.diagnostics-card').screenshot(path=str(evidence / f'{theme}.png'))
        for width in (390, 780):
            page.set_viewport_size({'width':width,'height':1000})
            page.evaluate('document.documentElement.style.fontSize="200%"')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
            expect(page.get_by_role('button', name='Export report', exact=True)).to_be_visible()
        page.locator('.diagnostics-card').screenshot(path=str(evidence / 'narrow.png'))
        page.evaluate('document.documentElement.style.fontSize=""')
        page.set_viewport_size({'width':1440,'height':1000})

        page.get_by_role('button', name='Discard preview').click()
        expect(preview).to_have_count(0)
        expect(create).to_be_focused()
        create.click()
        expect(preview).to_be_visible()
        page.clock.install()
        page.clock.fast_forward(10 * 60 * 1000 + 1000)
        # The timer predates clock installation; the export handler independently
        # refuses stale snapshots even after browser suspension.
        page.get_by_role('button', name='Export report', exact=True).click()
        expect(preview).to_have_count(0)
        expect(page.get_by_text('The preview expired. Create a new report to review and export.')).to_be_visible()

        page.get_by_role('button', name='Clear diagnostics', exact=True).click()
        dialog=page.get_by_role('dialog')
        dialog.get_by_role('button', name='Cancel', exact=True).click()
        create.click()
        expect(preview).to_be_visible()
        assert json.loads(preview.inner_text())['diagnostics']['events']
        page.get_by_role('button', name='Clear diagnostics', exact=True).click()
        dialog.get_by_role('button', name='Clear diagnostics', exact=True).click()
        expect(page.get_by_text('Local diagnostics cleared. Previously exported copies remain where you saved them.')).to_be_visible()
        create.click()
        expect(preview).to_be_visible()
        assert json.loads(preview.inner_text())['diagnostics']['events'] == []

        page.route('**/api/diagnostics/report', lambda route: route.fulfill(status=503,json={'detail':'Synthetic unavailable'}))
        create.click()
        expect(page.get_by_text('Diagnostics are unavailable. Check the SSD and retry.')).to_be_visible()
        expect(preview).to_have_count(0)
        page.unroute('**/api/diagnostics/report')
        create.click()
        expect(preview).to_be_visible()
        # A launcher session replacement must not export the previous drive's
        # snapshot, even before the next periodic workspace observation.
        downloads = []
        page.on('download', lambda download: downloads.append(download))
        page.evaluate('sessionStorage.setItem("offlink.launcher.session", "synthetic-replacement")')
        page.get_by_role('button', name='Export report', exact=True).click()
        expect(preview).to_have_count(0)
        expect(create).to_be_disabled()
        assert downloads == []
        page.evaluate('sessionStorage.removeItem("offlink.launcher.session")')
        page.reload()
        page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Settings', exact=True).click()
        deletes = []
        page.on('request', lambda request: deletes.append(request.url)
                if request.method == 'DELETE' and request.url.endswith('/api/diagnostics') else None)
        page.get_by_role('button', name='Clear diagnostics', exact=True).click()
        page.evaluate('sessionStorage.setItem("offlink.launcher.session", "synthetic-replacement")')
        page.get_by_role('dialog').get_by_role('button', name='Clear diagnostics', exact=True).click()
        expect(create).to_be_disabled()
        assert deletes == []
        assert errors == [], errors
        assert external == [], external
        result = {'passed':True,'checks':['Preview and exact JSON export','Exclude/restore events',
            'Discard and expiry','Clear cancellation and confirmation','Unavailable and retry',
            'Light/dark/contrast and 200% text reflow','No external requests or diagnostic browser storage',
            'Workspace replacement blocks stale export and pending clear confirmation'],
            'errors':errors,'external_requests':external}
        (evidence / 'results.json').write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))
    finally:
        browser.close()

"""Validate the repository fixture with external requests blocked."""
from pathlib import Path
import time
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(http_credentials={'username':'kit','password':'fixture-only'},viewport={'width':1440,'height':1000})
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith('http://127.0.0.1:8037') else route.abort())
    page.goto('http://127.0.0.1:8037')
    page.get_by_role('navigation').get_by_role('button',name='Library',exact=True).click()
    page.get_by_role('group',name='Library categories').get_by_role('button',name='Repos',exact=True).click()
    expect(page.get_by_role('heading',name='Your repositories')).to_be_visible()
    page.get_by_role('button',name='sample-code',exact=False).click()
    page.get_by_role('button',name='hello.java',exact=True).click()
    expect(page.locator('.repos-files pre')).to_contain_text('class Hello')
    page.get_by_role('button',name='Find on this computer').click()
    page.get_by_label('Folder to search').fill(Path('/tmp/repos-browser-host.txt').read_text())
    page.get_by_role('button',name='Find repositories',exact=True).click()
    page.get_by_role('button',name='Copy to SSD',exact=True).click()
    imported_name='imported-code-' + str(time.time_ns())
    page.get_by_label('Folder name on SSD').fill(imported_name)
    page.get_by_role('button',name='Copy repository',exact=True).click()
    expect(page.get_by_role('button',name=imported_name,exact=False)).to_be_visible()
    page.get_by_role('button',name='Find on this computer').click()
    page.screenshot(path='/tmp/repos-desktop.png',full_page=True)
    for width in (1440,768,390):
        page.set_viewport_size({'width':width,'height':900})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),f'Overflow at {width}'
    page.screenshot(path='/tmp/repos-mobile.png',full_page=True)
    assert not errors,errors
    browser.close()
    print('PASS: SSD folders, Java preview, local discovery, copy, refresh, no JS errors, no overflow at 1440/768/390px')

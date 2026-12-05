"""Real HTML audio playback/seek/navigation using generated audio and loopback only."""
from pathlib import Path
import os
from urllib.parse import urlparse
import json
import sys
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_fixture import tone

out = Path('/tmp/offkit-music-evidence')
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(http_credentials={'username': 'kit', 'password': 'fixture-only'}, viewport={'width': 1440, 'height': 1000})
    external, errors = [], []
    def route(request):
        if urlparse(request.request.url).hostname not in ('127.0.0.1', 'localhost'):
            external.append(request.request.url)
            request.abort()
        else:
            request.continue_()
    context.route('**/*', route)
    page = context.new_page()
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(os.environ.get('MUSIC_FIXTURE_URL', 'http://127.0.0.1:8031/'))
    nav = page.get_by_role('navigation', name='Main navigation')
    nav.get_by_role('button', name='Library', exact=True).click()
    page.get_by_role('group', name='Library categories').get_by_role('button', name='Music', exact=True).click()
    expect(page.get_by_role('heading', name='Music', exact=True)).to_be_visible()
    page.get_by_label('Select music files', exact=True).set_input_files({'name': 'Blue Hours.wav', 'mimeType': 'audio/wav', 'buffer': tone(30)})
    expect(page.get_by_text('Scanned 2 music files.')).to_be_visible(timeout=15000)
    page.get_by_role('button', name='Songs', exact=True).click()
    expect(page.get_by_role('button', name='Play Blue Hours', exact=True)).to_be_enabled()
    nav.get_by_role('button', name='Search', exact=True).click()
    page.locator('#catalog-query').fill('Blue Hours')
    page.locator('form.catalog-search').get_by_role('button', name='Search', exact=True).click()
    expect(page.get_by_role('heading', name='Music', exact=True)).to_be_visible()
    page.get_by_role('button', name='Play Blue Hours', exact=True).click()
    page.wait_for_function('()=>document.querySelector("audio").currentTime > 0.3 && !document.querySelector("audio").paused')
    page.evaluate('window.originalMusicAudio=document.querySelector("audio")')
    page.get_by_label('Seek', exact=True).fill('8')
    page.wait_for_function('()=>document.querySelector("audio").currentTime >= 8')
    nav.get_by_role('button', name='Chat', exact=True).click()
    page.wait_for_function('()=>document.querySelector("audio").currentTime > 8.5')
    assert page.evaluate('document.querySelector("audio")===window.originalMusicAudio')
    assert page.locator('audio').count() == 1
    nav.get_by_role('button', name='Library', exact=True).click()
    page.get_by_role('group', name='Library categories').get_by_role('button', name='Music', exact=True).click()
    page.get_by_role('button', name='Songs', exact=True).click()
    page.get_by_label('Queue actions for Blue Hours').click()
    page.get_by_role('button', name='Add to queue', exact=True).click()
    if not page.get_by_role('complementary', name='Play queue').is_visible():
        page.get_by_role('group', name='Music views').get_by_role('button', name='Queue').click()
    expect(page.get_by_role('complementary', name='Play queue').locator('li')).to_have_count(2)
    page.get_by_label('Queue actions for Blue Hours').click()
    page.get_by_role('button', name='Albums', exact=True).click()
    page.screenshot(path=str(out / 'music-desktop.png'), full_page=True)
    page.set_viewport_size({'width':390, 'height':844})
    page.get_by_role('button', name='Expand player').click()
    expect(page.get_by_label('Seek', exact=True)).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=str(out / 'music-narrow.png'), full_page=True)
    page.get_by_role('button', name='Pause', exact=True).click()
    assert page.locator('audio').evaluate('node=>node.paused')
    page.reload()
    assert page.locator('audio').evaluate('node=>node.paused')
    assert not external, external
    assert not errors, errors
    (out / 'browser-results.json').write_text(json.dumps({'status': 'passed', 'browser': browser.version,
        'checks': ['import generated PCM WAV', 'scan', 'global search-to-play', 'actual media time advancement', 'seek',
                   'navigation preserves same audio node', 'duplicate queue entries', 'narrow layout', 'pause', 'reload without autoplay'],
        'external_requests': external, 'page_errors': errors}, indent=2))
    browser.close()
print('Music browser checks passed')

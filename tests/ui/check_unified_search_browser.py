"""Check mixed search rows, shared filters, playback and narrow layout offline."""
from pathlib import Path
import sys
from contextlib import closing

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / 'src'), str(REPO / 'tests'), str(REPO / 'tests/ui')]
from check_music_views_browser import fixture
from playwright.sync_api import sync_playwright, expect
from scripts.index import db_connect


def sources(root):
    with closing(db_connect(root)) as con, con:
        for name in ['Morning Light guide.txt', 'Morning Light notes.txt']:
            path = 'knowledge/' + name
            (root / path).write_text('Morning Light fixture reference.')
            cur = con.execute("INSERT INTO files(path,name,size,modified_ns,kind,parse_status) VALUES(?,?,?,?,?,?)", (path, name, 32, 1, 'knowledge', 'indexed'))
            con.execute('UPDATE files SET body=? WHERE id=?', ('Morning Light fixture reference.', cur.lastrowid))


def prepare(app):
    app.state.music.lock.acquire()
    app.state.music.scan()
    assert app.state.music.job['state'] == 'completed'


def main():
    with fixture(source_builder=sources, prepare_app=prepare) as url:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(http_credentials={'username': 'kit', 'password': 'fixture-only'}, viewport={'width': 1440, 'height': 1100})
            context.route('**/*', lambda route: route.continue_() if route.request.url.startswith(url) else route.abort())
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(url)
            page.get_by_role('navigation', name='Main navigation').get_by_role('button', name='Search', exact=True).click()
            page.get_by_label('Search your local catalog', exact=True).fill('Morning Light')
            page.locator('.catalog-search').get_by_role('button', name='Search', exact=True).click()
            expect(page.locator('.search-result')).to_have_count(3)
            expect(page.locator('.search-track')).to_have_count(1)
            expect(page.get_by_role('heading', name='Search results', exact=True)).to_be_visible()
            expect(page.locator('.music-search-results')).to_have_count(0)
            page.get_by_role('button', name='Play Morning Light', exact=True).click()
            expect(page.locator('audio')).to_have_attribute('src', __import__('re').compile('/api/music/audio/|/api/music/tracks/'))
            page.wait_for_function('() => document.querySelector("audio").currentTime > 0')
            page.get_by_role('button', name='Add Morning Light to queue', exact=True).click()
            page.get_by_label('More actions for Morning Light').click()
            expect(page.get_by_role('button', name='Play next', exact=True)).to_be_visible()
            page.get_by_label('More actions for Morning Light').click()
            page.get_by_label('Content type', exact=True).select_option('Music')
            expect(page.locator('.search-result')).to_have_count(1)
            page.get_by_label('Content type', exact=True).select_option('')
            expect(page.locator('.search-result')).to_have_count(3)
            page.get_by_label('Sort results', exact=True).select_option('title')
            expect(page.locator('.search-result')).to_have_count(3)
            page.get_by_role('button', name='Table view', exact=True).click()
            expect(page.get_by_role('table', name='Search results')).to_be_visible()
            expect(page.get_by_role('button', name='Play Morning Light', exact=True)).to_be_enabled()
            page.get_by_role('button', name='Card view', exact=True).click()
            expect(page.locator('.search-result')).to_have_count(3)
            page.screenshot(path='/private/tmp/offlink-unified-search-desktop.png', full_page=True)
            page.set_viewport_size({'width': 390, 'height': 844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Horizontal overflow'
            page.screenshot(path='/private/tmp/offlink-unified-search-mobile.png', full_page=True)
            assert not errors, errors
            browser.close()
            print('PASS: mixed rows, search, shared filters, sorting, playback, queue, mobile width and no browser errors')


if __name__ == '__main__':
    main()

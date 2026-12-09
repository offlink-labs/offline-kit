"""Search ranking and safe highlighted previews against a disposable local app."""
from pathlib import Path
import json
import sys
from contextlib import closing
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'tests'),str(ROOT/'tests/ui')]
from check_music_views_browser import fixture
from playwright.sync_api import sync_playwright,expect
from scripts.index import db_connect


def sources(root):
    body='Amber ledger entries preserve the previous copy. '+('Context for the indexed reference. '*6)+'Never replace the old copy when verification fails. <img src=x onerror="window.searchInjected=true">'
    with closing(db_connect(root)) as con,con:
        for name,text in [('A amber note.txt','Amber background only.'),('Z ledger reference.txt',body)]:
            path='knowledge/'+name;(root/path).write_text(text)
            con.execute('INSERT INTO files(path,name,size,modified_ns,kind,parse_status,body) VALUES(?,?,?,?,?,?,?)',(path,name,len(text),1,'knowledge','indexed',text))


def main():
    results=[]
    with fixture(source_builder=sources) as url, sync_playwright() as play:
        browser=play.chromium.launch()
        for width in (1440,390):
            context=browser.new_context(http_credentials={'username':'kit','password':'fixture-only'},viewport={'width':width,'height':1000})
            page=context.new_page();errors=[];external=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            def route(r):
                if r.request.url.startswith(url):r.continue_()
                else:external.append(r.request.url);r.abort()
            page.route('**/*',route)
            page.goto(url)
            nav=page.get_by_role('navigation',name='Main navigation')
            if not nav.is_visible():page.get_by_role('button',name='Menu',exact=True).click()
            nav.get_by_role('button',name='Search',exact=True).click()
            page.get_by_label('Search your local catalog',exact=True).fill('amber ledger')
            page.locator('.catalog-search').get_by_role('button',name='Search',exact=True).click()
            expect(page.locator('.search-result').first).to_contain_text('Z ledger reference.txt')
            expect(page.locator('.search-result').first.locator('mark').first).to_have_text('Amber')
            summary=page.get_by_label('View matching passage for Z ledger reference.txt')
            summary.focus();page.keyboard.press('Enter')
            passage=page.locator('.search-result').first.locator('.passage-text')
            expect(passage).to_be_visible();expect(passage).to_contain_text('Never replace the old copy when verification fails.')
            expect(passage).to_contain_text('<img')
            expect(passage.locator('img')).to_have_count(0)
            assert not page.evaluate('Boolean(window.searchInjected)')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.screenshot(path=f'/private/tmp/search-passages-{width}.png',full_page=True)
            page.get_by_role('button',name='Table view',exact=True).click()
            expect(page.get_by_role('table',name='Search results').locator('mark').first).to_have_text('Amber')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert not errors,errors
            assert not external,external
            results.append({'width':width,'ranking':'passed','highlighting':'passed','keyboard_preview':'passed','escaped_source_markup':'passed','table_preview':'passed','horizontal_overflow':False,'external_requests':0,'browser_errors':0})
            context.close()
        browser.close()
    Path('/private/tmp/search-passages-browser.json').write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps(results))
if __name__=='__main__':main()

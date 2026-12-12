"""Disposable current-file navigation and explicit no-results recovery checks."""
from pathlib import Path
import os,sys,json
sys.path[:0]=[str(Path(__file__).resolve().parents[2]),str(Path(__file__).resolve().parents[2]/'src'),str(Path(__file__).resolve().parent)]
from check_search_passages_browser import sources
from check_music_views_browser import fixture
from playwright.sync_api import sync_playwright,expect

def main():
 results=[]
 with fixture(source_builder=sources) as url,sync_playwright() as play:
  browser=play.chromium.launch(executable_path=os.getenv('CHROME_PATH'))
  for width in [1440,390]:
   context=browser.new_context(http_credentials={'username':'kit','password':'fixture-only'},viewport={'width':width,'height':900})
   page=context.new_page();errors=[];external=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   def route(r):
    if r.request.url.startswith(url):r.continue_()
    else:external.append(r.request.url);r.abort()
   page.route('**/*',route);page.goto(url)
   nav=page.get_by_role('navigation',name='Main navigation')
   if not nav.is_visible():page.get_by_role('button',name='Menu',exact=True).click()
   nav.get_by_role('button',name='Search',exact=True).click()
   def search(q):
    page.get_by_label('Search your local catalog',exact=True).fill(q)
    page.locator('.catalog-search').get_by_role('button',name='Search',exact=True).click()
   search('amber ledger')
   opening=page.get_by_role('button',name='Open matching passage in Z ledger reference.txt',exact=True)
   opening.focus();page.keyboard.press('Enter')
   dialog=page.get_by_role('dialog',name='Matching passage in Z ledger reference.txt')
   expect(dialog).to_be_visible();expect(dialog.locator('mark')).to_have_text('Amber ledger')
   expect(dialog.locator('pre')).to_contain_text('<img');expect(dialog.locator('img')).to_have_count(0)
   assert not page.evaluate('Boolean(window.searchInjected)')
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   page.screenshot(path=f'/private/tmp/search-navigation-{width}.png',full_page=True)
   page.keyboard.press('Escape');expect(dialog).not_to_be_visible();expect(opening).to_be_focused()
   search('zxqvmissingnavigation')
   recovery=page.get_by_role('region',name='Search recovery');expect(recovery).to_be_visible()
   recovery.get_by_role('button',name='Edit search terms').click()
   expect(page.get_by_label('Search your local catalog',exact=True)).to_be_focused()
   # Restrict a real match to Music, then explicitly clear the restriction.
   search('amber ledger')
   page.get_by_label('Content type',exact=True).select_option('Music')
   expect(recovery).to_be_visible()
   recovery.get_by_role('button',name='Clear filters and search again').click()
   expect(opening).to_be_visible()
   expect(page.get_by_label('Search your local catalog',exact=True)).to_have_value('amber ledger')
   assert not errors,errors
   assert not external,external
   results.append({'width':width,'navigation':'passed','escaped_markup':'passed','keyboard_return':'passed','recovery':'passed','browser_errors':0,'external_requests':0})
   context.close()
  browser.close()
 Path('/private/tmp/search-navigation-browser.json').write_text(json.dumps(results,indent=2));print(json.dumps(results))
if __name__=='__main__':main()

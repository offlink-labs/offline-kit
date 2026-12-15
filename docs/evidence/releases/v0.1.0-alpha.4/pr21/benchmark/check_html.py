from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(channel='chrome')
 for width in (390,1280):
  tab=b.new_page(viewport={'width':width,'height':820},offline=True)
  errors=[]
  tab.on('pageerror',lambda e:errors.append(str(e)))
  tab.goto(Path('run/comparison.html').resolve().as_uri())
  assert tab.locator('details').count()==20
  assert tab.evaluate('document.documentElement.scrollWidth<=innerWidth')
  tab.locator('select').select_option(label='programming')
  assert tab.locator('details:visible').count()==4
  tab.locator('details:visible summary').first.click()
  assert tab.locator('details[open] tbody tr').count()==5
  assert not errors,errors
  print('Offline report passed',width)
  tab.close()
 b.close()

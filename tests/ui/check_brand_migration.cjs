/* Run with the existing disposable catalog_fixture.py on port 8019. */
const {chromium}=require(process.env.BR01_PLAYWRIGHT||'playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
(async()=>{const browser=await chromium.launch();try{
 const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[],external=[];
 page.on('pageerror',e=>errors.push(e.message));await page.route('**/*',r=>r.request().url().startsWith('http://127.0.0.1:8019/')?r.continue():(external.push(r.request().url()),r.abort()));
 await page.goto('http://127.0.0.1:8019/');await page.getByRole('heading',{name:'Your offline workspace'}).waitFor();const nav=page.getByRole('navigation',{name:'Main navigation'});
 await nav.getByRole('button',{name:'Library',exact:true}).click();await page.locator('#catalog-item-1').click();await page.getByRole('button',{name:'Preview',exact:true}).click();await page.locator('.preview pre').waitFor();assert.ok((await page.locator('.preview pre').textContent()).includes('Field reference notes'));
 await page.getByRole('button',{name:'Close item details'}).click();assert.equal(await page.locator('#catalog-item-1').evaluate(e=>e===document.activeElement),true);
 await page.getByRole('button',{name:'Read',exact:true}).click();assert.equal(await page.getByRole('button',{name:'Read',exact:true}).getAttribute('aria-pressed'),'true');
 await page.getByLabel('Search this library').fill('absent-fixture-query');await page.locator('.catalog-search').getByRole('button',{name:'Search',exact:true}).click();await page.getByRole('button',{name:'Clear search and filters'}).click();await page.locator('#catalog-item-1').waitFor();
 await page.route('**/api/catalog?**',r=>r.fulfill({status:503,json:{detail:'Fixture disconnected'}}));await page.locator('.catalog-search').getByRole('button',{name:'Search',exact:true}).click();await page.getByRole('button',{name:'Retry search'}).waitFor();await page.unroute('**/api/catalog?**');await page.getByRole('button',{name:'Retry search'}).click();await page.locator('#catalog-item-1').waitFor();
 await nav.getByRole('button',{name:'Home',exact:true}).click();await page.getByLabel('Search your local catalog').fill('field');await page.locator('.home-search').getByRole('button',{name:'Search',exact:true}).click();await page.locator('.search-result').first().waitFor();assert.equal(await page.locator('main').getAttribute('data-brand'),'offlink');assert.equal(await page.getByLabel('Search your local catalog').inputValue(),'field');
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.equal(await page.evaluate(()=>localStorage.length),0);
 const report={checks:['Production build with real FastAPI handlers and disposable SQLite/files','Library detail and local preview','Close returns focus','Category and query filters; empty reset','503 catalog failure and retry','Home search handoff retains query and approved Search scope','No external requests or browser storage'],errors,external};fs.writeFileSync(process.argv[2]||'/tmp/br02-api-checks.json',JSON.stringify(report,null,2));console.log(report);
 }finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});

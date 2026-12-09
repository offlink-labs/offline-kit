// Runs only against the synthetic screen-review entry; blocks external requests.
import fs from 'node:fs';
import assert from 'node:assert/strict';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const origin=process.env.RESPONSIVE_ORIGIN || 'http://127.0.0.1:8778';
assert.equal(new URL(origin).hostname,'127.0.0.1');
const output=process.env.RESPONSIVE_OUTPUT || '/tmp/offline-kit-responsive-p2-evidence';
fs.mkdirSync(output,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
const report={checks:[],errors:[],externalRequests:[]};
const context=await browser.newContext();
await context.route('**/*',route=>{if(new URL(route.request().url()).origin!==origin){report.externalRequests.push(route.request().url());return route.abort();}return route.continue();});
const page=await context.newPage();page.on('pageerror',e=>report.errors.push(String(e)));
async function navigate(name){if(await page.locator('.menu-toggle').isVisible())await page.locator('.menu-toggle').click();await page.getByRole('navigation').getByRole('button',{name,exact:true}).click();}
async function noOverflow(label){assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),label+' overflow');}
async function readyDetail(){await page.locator('.detail-heading h2').waitFor();await page.waitForFunction(()=>document.activeElement===document.querySelector('.detail-heading h2'));}
async function prepare(width,height,scale){await page.setViewportSize({width,height});await page.goto(origin+'/screen-review.html');await page.getByLabel('Review text size',{exact:true}).selectOption(String(scale));}
try{
 for(const [width,height] of [[320,740],[390,844],[768,1024],[820,1180],[1024,768],[1440,1000],[844,390]]){
  for(const scale of [100,200]){
   await prepare(width,height,scale);
   for(const view of ['Library','Search']){
    await navigate(view);
    await page.getByLabel('Readiness',{exact:true}).selectOption('Ready offline');
    await page.getByLabel('Source',{exact:true}).selectOption('fixture');
    await page.locator('#catalog-query').fill('Field');
    await page.locator('.catalog-search').getByRole('button',{name:'Search',exact:true}).click();
    await page.waitForFunction(()=>document.querySelectorAll('.library-card,.search-result').length===1&&document.querySelector('[aria-label="Library items"],[aria-label="Search results"]')?.getAttribute('aria-busy')==='false');
    const trigger=page.locator('#catalog-item-1');await trigger.waitFor();await trigger.scrollIntoViewIfNeeded();
    const scroll=await page.evaluate(()=>scrollY);
    await trigger.click();await readyDetail();
    const compact=await page.locator('.catalog-back').isVisible();
    assert.equal(await page.locator('.catalog-browse-controls').isVisible(),!compact);
    assert.equal(await page.locator(view==='Library'?'.library-results-panel':'.search-results-panel').isVisible(),!compact);
    await noOverflow(view+' detail '+width+'/'+scale);
    if(scale===100&&[390,820].includes(width))await page.screenshot({path:`${output}/${view.toLowerCase()}-${width}.png`,fullPage:true});
    if(compact){
     await page.locator('.catalog-back').click();
     await page.waitForFunction(()=>document.activeElement?.id==='catalog-item-1');
     assert.equal(await page.locator('.catalog-detail').isVisible(),false);
     assert(Math.abs((await page.evaluate(()=>scrollY))-scroll)<3,'Catalog return scroll');
     assert.equal(await trigger.getAttribute(view==='Library'?'aria-current':'id'),view==='Library'?'true':'catalog-item-1');
    }else await page.locator('.close-detail').click();
    assert.equal(await page.locator('#catalog-query').inputValue(),'Field');
    assert.equal(await page.getByLabel('Readiness',{exact:true}).inputValue(),'Ready offline');
    assert.equal(await page.getByLabel('Source',{exact:true}).inputValue(),'fixture');
    await noOverflow(view+' list '+width+'/'+scale);
   }
   await navigate('Download');await page.locator('#download-pack-travel').waitFor();
   await page.evaluate(()=>{window.__transfers=[];const original=window.fetch;window.fetch=(input,init)=>{if(String(input).includes('/api/jobs/download'))window.__transfers.push(String(input));return original(input,init);};});
   const packButton=page.locator('#download-pack-travel');await packButton.scrollIntoViewIfNeeded();const scroll=await page.evaluate(()=>scrollY);
   await packButton.click();await page.waitForFunction(()=>document.activeElement?.id==='download-plan-title');
   const compact=await page.locator('.download-back').isVisible();
   assert.equal(await page.locator('.download-pack-list').isVisible(),!compact);
   assert.match(await page.locator('.download-plan').innerText(),/Travel/);
   await noOverflow('Download review '+width+'/'+scale);
   if(scale===100&&[390,820].includes(width))await page.screenshot({path:`${output}/download-${width}.png`,fullPage:true});
   if(compact){
    await page.locator('.download-back').click();await page.waitForFunction(()=>document.activeElement?.id==='download-pack-travel');
    assert.equal(await packButton.getAttribute('aria-pressed'),'true');assert.equal(await page.locator('.download-plan').isVisible(),false);
    assert(Math.abs((await page.evaluate(()=>scrollY))-scroll)<3,'Pack return scroll');
   }
   assert.deepEqual(await page.evaluate(()=>window.__transfers),[]);
   report.checks.push({width,height,textScale:scale,compactDownloads:compact,passed:true});
  }
 }
 // Failure, retry and back while a detail request is pending.
 await prepare(390,844,100);await navigate('Search');await page.locator('#catalog-item-1').waitFor();
 await page.evaluate(()=>{const original=window.fetch;let fail=true;window.fetch=(input,init)=>{if(String(input)==='/api/items/1'&&fail){fail=false;return Promise.resolve(new Response('{}',{status:503}));}return original(input,init);};});
 await page.locator('#catalog-item-1').click();await page.getByRole('button',{name:'Retry details'}).waitFor();
 assert(await page.locator('.catalog-back').isVisible());await page.getByRole('button',{name:'Retry details'}).click();await readyDetail();await page.locator('.catalog-back').click();
 await page.evaluate(()=>{const original=window.fetch;window.fetch=(input,init)=>String(input)==='/api/items/1'?new Promise(resolve=>{window.__releaseDetail=()=>original(input,init).then(resolve);}):original(input,init);});
 await page.locator('#catalog-item-1').click();await page.getByText('Loading item details…',{exact:true}).waitFor();
 await page.locator('.catalog-back').click();await page.evaluate(()=>window.__releaseDetail());
 assert.equal(await page.locator('.catalog-detail').isVisible(),false);report.detailRecovery=true;
 // Home → item and item → Download handoffs enter the appropriate compact step.
 await prepare(390,844,100);await navigate('Library');await page.locator('#catalog-item-1').click();await readyDetail();
 await page.getByRole('button',{name:'Review programming downloads'}).click();await page.locator('.download-back').waitFor();
 assert.equal(await page.locator('.download-pack-list').isVisible(),false);await page.locator('.download-back').click();await page.waitForFunction(()=>document.activeElement?.id==='download-pack-programming');report.downloadHandoff=true;
 // Resize an open detail and review across the compact/wide boundary.
 await navigate('Library');await page.locator('#catalog-item-1').click();await readyDetail();
 await page.setViewportSize({width:820,height:1180});await page.locator('.library-results-panel').waitFor();
 await page.setViewportSize({width:390,height:844});await page.locator('.catalog-back').waitFor();assert.equal(await page.locator('.library-results-panel').isVisible(),false);
 await page.locator('.catalog-back').click();await navigate('Download');await page.locator('#download-pack-travel').click();
 await page.setViewportSize({width:820,height:1180});await page.locator('.download-pack-list').waitFor();
 await page.setViewportSize({width:390,height:844});await page.locator('.download-back').waitFor();assert.match(await page.locator('.download-plan').innerText(),/Travel/);report.resizePreservation=true;
 await page.evaluate(()=>{window.__transfers=[];const original=window.fetch;window.fetch=(input,init)=>{if(String(input).includes('/api/jobs/download'))window.__transfers.push(String(input));return original(input,init);};});
 await page.locator('.download-start').click();
 await page.getByRole('dialog',{name:'Download pack',exact:true}).getByRole('button',{name:'Cancel',exact:true}).click();
 assert.deepEqual(await page.evaluate(()=>window.__transfers),[]);report.cancelledConfirmationNoTransfer=true;
 for(const scenario of ['empty','unavailable']){
  await page.getByLabel('Review fixture',{exact:true}).selectOption(scenario);await navigate('Download');
  await page.getByText(scenario==='empty'?'No registered packs yet':'Retry download information',{exact:true}).waitFor();
  await noOverflow('Download '+scenario);
 }
 report.emptyAndUnavailable=true;
 assert.deepEqual(report.errors,[]);assert.deepEqual(report.externalRequests,[]);report.passed=true;
}catch(error){report.passed=false;report.failure=String(error);await page.screenshot({path:output+'/failure.png',fullPage:true});}
finally{await browser.close();fs.writeFileSync(output+'/report.json',JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report,null,2));}
if(!report.passed)process.exitCode=1;

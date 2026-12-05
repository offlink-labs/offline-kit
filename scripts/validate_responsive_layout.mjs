// Synthetic screen-review build only. No real API/content access.
import fs from 'node:fs';
import assert from 'node:assert/strict';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const origin=process.env.RESPONSIVE_ORIGIN || 'http://127.0.0.1:8778';
assert.equal(new URL(origin).hostname,'127.0.0.1');
const output=process.env.RESPONSIVE_OUTPUT || '/tmp/offline-kit-responsive-evidence';
fs.mkdirSync(output,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
const report={checks:[],errors:[],externalRequests:[]};
const context=await browser.newContext();
await context.route('**/*',route=>{if(new URL(route.request().url()).origin!==origin){report.externalRequests.push(route.request().url());return route.abort();}return route.continue();});
const page=await context.newPage();page.on('pageerror',error=>report.errors.push(String(error)));
async function navigate(name){if(await page.locator('.menu-toggle').isVisible())await page.locator('.menu-toggle').click();await page.getByRole('navigation').getByRole('button',{name,exact:true}).click();}
async function noOverflow(label){assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),label+' page overflow');}
try {
 for(const [width,height] of [[320,740],[390,844],[768,1024],[820,1180],[1024,768],[1180,820],[1440,1000],[844,390]]){
  for(const scale of [100,200]){
   await page.setViewportSize({width,height});await page.goto(origin+'/screen-review.html');
   await page.getByLabel('Review text size',{exact:true}).selectOption(String(scale));
   if(width>1020)await page.getByRole('button',{name:'Drive status'}).click();
   await page.getByText('Drive connected',{exact:true}).filter({visible:true}).waitFor();
   if(width>1020)await page.keyboard.press('Escape');
   await noOverflow('Home '+width+'/'+scale);
   assert.equal(await page.locator('.menu-toggle').isVisible(),width<=1020);
   if(width<=1020){
    await page.locator('.compact-status summary').click();assert.match(await page.locator('.compact-status').innerText(),/320 GB available/);
    await page.locator('.compact-status summary').click();
    await page.locator('.menu-toggle').click();await page.getByRole('navigation').getByRole('button',{name:'Chat',exact:true}).focus();await page.keyboard.press('Escape');assert.equal(await page.locator('.menu-toggle').getAttribute('aria-expanded'),'false');
   }
   await navigate('Chat');await page.waitForFunction(()=>!document.querySelector('#chat-model')?.disabled && document.querySelector('#chat-model')?.value);
   await noOverflow('Chat '+width+'/'+scale);
   const compact=await page.locator('.chat-history-toggle').isVisible();
   if(compact){
    assert.equal(await page.locator('#chat-history-content').isVisible(),false);
    await page.locator('.chat-history-toggle').click();await page.locator('.chat-conversation').click();
    await page.waitForFunction(()=>document.activeElement?.id==='chat-prompt');
    assert.equal(await page.locator('#chat-history-content').isVisible(),false);
    await page.locator('.chat-history-toggle').click();await page.locator('.chat-conversation').focus();await page.keyboard.press('Escape');
    assert.equal(await page.locator('.chat-history-toggle').getAttribute('aria-expanded'),'false');
    await page.getByRole('button',{name:/^New chat/}).click();
   }
   await page.locator('#chat-prompt').fill('Draft survives viewport changes');
   await page.locator('#chat-prompt').scrollIntoViewIfNeeded();
   await noOverflow('Composer '+width+'/'+scale);
   await page.screenshot({path:`${output}/chat-${width}-${scale}.png`});
   report.checks.push({width,height,textScale:scale,compactHistory:compact,passed:true});
  }
 }
 for(const width of [390,820]){
  await page.setViewportSize({width,height:900});await page.goto(origin+'/screen-review.html');
  for(const name of ['Chat','Search','Library','Download','Settings','Home']){
   await navigate(name);await page.locator('.compact-status').getByText('Drive connected',{exact:true}).waitFor();
   assert.equal(await page.locator('.menu-toggle').getAttribute('aria-expanded'),'false');
   await noOverflow(name+' '+width);
  }
 }
 report.allTabNavigation=true;
 // Short visual viewport proxy; physical software-keyboard behavior is a separate gate.
 await page.setViewportSize({width:390,height:844});await page.goto(origin+'/screen-review.html');await navigate('Chat');
 await page.locator('#chat-prompt').fill('Keyboard draft');await page.setViewportSize({width:390,height:360});
 await page.waitForFunction(()=>{const r=document.querySelector('.chat-composer').getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight+1;});
 assert.equal(await page.locator('#chat-prompt').inputValue(),'Keyboard draft');
 const composer=await page.locator('.chat-composer').boundingBox();assert(composer.y>=0&&composer.y+composer.height<=361,'Composer within short viewport');
 await page.screenshot({path:output+'/chat-short-viewport.png'});report.shortViewportProxy=true;
 await page.getByLabel('Review fixture',{exact:true}).selectOption('unavailable');
 await page.locator('.compact-status').getByText('Drive unavailable',{exact:true}).waitFor();
 assert.match(await page.locator('.compact-status').innerText(),/Drive unavailable/);
 await noOverflow('Unavailable status');report.unavailableStatus=true;
 assert.deepEqual(report.errors,[]);assert.deepEqual(report.externalRequests,[]);report.passed=true;
} catch(error){report.passed=false;report.failure=String(error);await page.screenshot({path:output+'/failure.png',fullPage:true});}
finally{await browser.close();fs.writeFileSync(output+'/report.json',JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report,null,2));}
if(!report.passed)process.exitCode=1;

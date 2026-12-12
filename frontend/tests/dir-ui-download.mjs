import {primary} from './dir-ui-primary.mjs';
// Run after a production build. All API responses, files, transfers and jobs are synthetic.
import assert from 'node:assert/strict';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {isAbsolute, join} from 'node:path';
import {preview} from 'vite';

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const {ready}=JSON.parse(await readFile(new URL('../../tests/fixtures/dir-ui-observations.json',import.meta.url)));
const output=process.env.DOWNLOAD_CAPTURES;
if (output) {
  assert.ok(isAbsolute(output),'Supply a fresh absolute capture directory');
  await mkdir(output);
}
const book='knowledge/books/guide.epub', map='maps/imports/region.osm.pbf';
function fixture(id,description,destinations,number) {
  const assets=destinations.map((destination,i)=>({
    id:id+'-'+i,edition:'2026',license:'CC0-1.0',status:'PLANNED',destination,
    estimated_bytes:1000000,max_bytes:1500000,checked_at:1796256000,
    source_url:'https://publisher.invalid/'+destination.split('/').at(-1),
    source_page:'https://publisher.invalid/collection',refresh_days:180,
    publisher_sha256:'a'.repeat(64),publisher_sha256_verified:false
  }));
  return {id,description,assets,plan_id:number.toString(16).padStart(64,'0'),has_local_content:false,
    estimated_bytes:assets.length*1000000,max_bytes:assets.length*1500000,storage_bytes:assets.length*1800000};
}
function catalog() {
  return [
    fixture('books-classics','A collection of classic books for offline reading.',[book],1),
    fixture('maps-archive','A regional map source for offline use.',[map],2),
    fixture('mixed','A field guide and a regional map source.',[book,map],3),
    {...fixture('survival','Get this publication directly from its publisher.',[],4),manual_url:'https://publisher.invalid/manual'}
  ];
}
const item={
  id:1,name:'Guide update',kind:'knowledge',entry_type:'file',categories:['Docs'],path:'knowledge/docs/guide.txt',
  size:24000,parse_status:'indexed',readiness:'Ready offline',ready_action:'Available on this drive.',
  source_id:'Local collection',license:'CC0-1.0',source_version:'Fixture edition',handoffs:[],
  locate_available:false,preview_available:false,delete_available:false,download_pack:'mixed'
};
const replies={
  '/api/items/1':item,
  '/api/home':{ready:[],recent:[],settings:null,memory_error:null},
  '/api/workspace/status':ready,'/api/onboarding':{enabled:false},'/api/session':{csrf_token:'fixture'},
  '/api/music/playback':{playback:null},'/api/music/history':{history_revision:1,items:[]},'/api/music/favorites':{items:[]},
  '/api/discover':{libraries:[],version:null,expires:null,compatible:0,unavailable:0},
  '/api/library/packs':{packs:[],documents:[],index_current:true,index_state:'completed',total:0,next_offset:null},
  '/api/categories':{categories:['Books','Maps','Docs'].map(name=>({name,count:1,visible:true}))},
  '/api/catalog':{items:[item],registered_items:[],next_offset:null,sources:[],warnings:[]},
  '/api/maps/regions/jobs':{jobs:[]},'/api/maps/regions':{packages:[],regions:[]},'/api/maps/files/local':{files:[]},
  '/api/maps/search/regions':{indexes:[]},'/api/maps/search/status':{ready:false},'/api/maps/status':{ready:false},
  '/api/maps/geopackages':{geopackages:[]},'/api/maps/downloads/local':{downloads:[]}
};

async function exercise(browser,entry,width,height) {
  const mobile=width<600;
  const page=await browser.newPage({viewport:{width,height},serviceWorkers:'block',reducedMotion:'reduce',
    locale:'en-US',timezoneId:'UTC'});
  page.setDefaultTimeout(5000);
  const violations=[],posts=[];
  let packs=catalog(),free=282000000000,mapJobs=[],packChecks=0,holdPacks=false,held;
  let job,failPost=false;
  page.on('pageerror',error=>violations.push(error.message));
  await page.route('**/*',route=>{
    const req=route.request();
    const {origin,pathname}=new URL(req.url());
    if (origin===entry.origin && req.method()==='GET') {
      if (pathname==='/' || pathname.startsWith('/assets/')) return route.continue();
      if (Object.hasOwn(replies,pathname)) return route.fulfill({json:replies[pathname]});
      if (pathname==='/api/packs') {
        packChecks++;
        if (holdPacks) {held=route;return;}
        return route.fulfill({json:{packs}});
      }
      if (pathname==='/api/health') return route.fulfill({json:{status:'ready',total_bytes:1e12,free_bytes:free}});
      if (pathname==='/api/maps/downloads/jobs') return route.fulfill({json:{jobs:mapJobs}});
      if (job && pathname==='/api/jobs/'+job.id) return route.fulfill({json:job});
    }
    if (origin===entry.origin && req.method()==='POST' && req.headers()['x-csrf-token']==='fixture') {
      const body=req.postDataJSON();
      posts.push({pathname,body});
      if (pathname==='/api/jobs/download') {
        if (failPost) return route.fulfill({status:409,json:{code:'stale_plan',detail:'The pack changed. Review the current plan.'}});
        job={id:'transfer-'+posts.length,kind:'download',state:'running',progress:30,done:0,total:1};
        return route.fulfill({status:202,json:job});
      }
      if (job && pathname==='/api/jobs/'+job.id+'/cancel') {
        job={...job,state:'cancelled'};
        return route.fulfill({json:job});
      }
      if (pathname==='/api/jobs/index') return route.fulfill({status:202,json:{
        id:'index',kind:'index',state:'completed',progress:100,done:1,total:1}});
    }
    violations.push(req.method()+' '+req.url());
    return route.abort();
  });
  const button=name=>page.getByRole('button',{name,exact:true});
  const nav=page.locator('#main-navigation');
  const picker=page.locator('#download-pack'),plan=page.locator('.download-plan');
  const card=id=>page.locator('#download-pack-'+id);
  const start=page.locator('.download-start'),check=page.locator('#download-check');
  const dialog=page.getByRole('dialog',{name:'Download pack'});
  const confirm=dialog.getByRole('button',{name:'Download pack',exact:true});
  const focus=id=>page.waitForFunction(id=>document.activeElement?.id===id,id);
  const textInPlan=pattern=>plan.getByText(pattern).first().waitFor();
  const disabled=async expected=>page.waitForFunction(value=>{
    const node=document.querySelector('.download-start');
    return node && node.disabled===value;
  },expected);
  async function go(name) {
    if (!await nav.isVisible()) await button('Menu').click();
    await nav.getByRole('button',{name,exact:true}).click();
  }
  async function capture(name) {
    await page.evaluate(async()=>{await document.fonts.ready;window.scrollTo({top:0,behavior:'instant'});});
    assert.deepEqual(violations,[]);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' overflow at '+width);
    if(output) await writeFile(join(output,name+'-'+width+'.png'),
      await page.screenshot({fullPage:true,animations:'disabled'}),{flag:'wx'});
  }
  async function choose(id) {
    if (mobile && !await card(id).isVisible()) await page.getByRole('button',{name:/Back to packs/}).click();
    await card(id).press('Enter');
    await plan.waitFor();
    if (mobile) await focus('download-plan-title');
    assert.equal(await picker.inputValue(),id);
    assert.equal(await card(id).getAttribute('aria-pressed'),'true');
  }
  async function confirmOnce() {
    await dialog.waitFor();
    assert.match(await dialog.innerText(),/publisher\.invalid/);
    assert.match(await dialog.innerText(),/maximum|limit/i);
    await confirm.evaluate(node=>{node.click();node.click();});
  }
  async function refresh(value) {
    const before=posts.length,previous=packChecks;
    free=value;
    const request=page.waitForRequest('**/api/packs');
    await check.click();
    await request;
    await page.waitForFunction(()=>!document.querySelector('#download-check[aria-disabled="true"]'));
    assert.ok(packChecks>previous);
    assert.equal(posts.length,before);
  }
  await page.goto(entry.href);
  await go('Download');
  await picker.waitFor();
  await page.getByText(/No active downloads/).waitFor();
  assert.equal(await picker.locator('option').count(),4);
  assert.equal(await picker.inputValue(),'books-classics');
  assert.equal(await plan.isVisible(),!mobile);
  await capture('choose');
  if (mobile) await choose('books-classics');
  await textInPlan(/Enough space/);
  await disabled(false);
  const labels=await plan.locator('.download-plan-summary dt').allTextContents();
  assert.equal(labels[0],'Destination');
  assert.equal(labels[1],'Estimated transfer');
  assert.match(await plan.innerText(),/Library\s*→\s*Books/);
  await capture('ready');
  const disclosure=plan.getByText('Source, license and verification',{exact:true});
  await disclosure.click();
  for(const expected of [book,'CC0-1.0','2026','publisher.invalid','Transfer limit','Last checked','Local integrity','Publisher checksum'])
    assert.ok((await plan.innerText()).includes(expected),expected);
  await capture('expanded');
  // Test the reflow at 200% with evidence expanded, including long URLs.
  if (!mobile) await choose('books-classics');
  await page.setViewportSize({width:width/2,height:height/2});
  await plan.waitFor();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Expanded plan overflow at '+width/2);
  assert.ok(await start.isVisible());
  await page.setViewportSize({width,height});
  await disclosure.click();
  if (mobile) {
    await page.getByRole('button',{name:/Back to packs/}).click();
    await focus('download-pack-books-classics');
    assert.match(await card('books-classics').innerText(),/Preview plan/);
  }
  await picker.selectOption('mixed');
  await textInPlan(/individual file destinations/i);
  assert.equal(await card('mixed').getAttribute('aria-pressed'),'true');
  const beforeBack=packChecks;
  await page.locator('#download-storage').click();
  await page.locator('#storage-heading').waitFor();
  await page.goBack();
  await textInPlan(/Enough space/);
  assert.ok(packChecks>beforeBack);
  assert.equal(await picker.inputValue(),'mixed');
  assert.equal(await card('mixed').getAttribute('aria-pressed'),'true');
  await focus('download-storage');
  await choose('survival');
  await plan.locator('a[href="https://publisher.invalid/manual"]').waitFor();
  assert.equal(await plan.locator('button:enabled').filter({hasText:'Start download'}).count(),0);
  await choose('books-classics');
  for(const theme of ['dark','contrast','light']){
    await page.evaluate(theme=>document.documentElement.dataset.theme=theme,theme);
    await primary(start);
    await start.press('Enter');
    await dialog.waitFor();
    await primary(confirm);
    assert.match(await dialog.ariaSnapshot(),/dialog "Download pack"/);
    assert.ok(await dialog.evaluate(el=>el.contains(document.activeElement)));
    await page.keyboard.press('Escape');
    await dialog.waitFor({state:'hidden'});
    assert.ok(await start.evaluate(el=>document.activeElement===el));
  }
  assert.deepEqual(posts,[]);
  await start.click();
  free=1799999;
  await confirmOnce();
  await textInPlan(/Not enough space/);
  await textInPlan(/1 KB/);
  await disabled(true);
  assert.deepEqual(posts,[]);
  await capture('low');
  await refresh(null);
  await textInPlan(/Storage unavailable/);
  await disabled(true);
  assert.doesNotMatch(await plan.innerText(),/Enough space/);
  await capture('unknown');
  await page.locator('#download-storage').click();
  await page.locator('#storage-heading').waitFor();
  free=1800000;
  const beforeReturn=packChecks;
  await page.getByRole('button',{name:/Back to Download/}).click();
  await textInPlan(/Enough space/);
  assert.ok(packChecks>beforeReturn);
  assert.equal(await picker.inputValue(),'books-classics');
  await disabled(false);
  await capture('exact');
  await page.context().setOffline(true);
  await disabled(true);
  await page.context().setOffline(false);
  await disabled(false);
  await start.click();
  packs[0].plan_id='e'.repeat(64);
  await confirmOnce();
  await textInPlan(/Plan out of date/);
  await disabled(true);
  assert.deepEqual(posts,[]);
  await capture('stale');
  holdPacks=true;
  const pending=page.waitForRequest('**/api/packs');
  await check.click();
  await pending;
  await disabled(true);
  assert.deepEqual(posts,[]);
  holdPacks=false;
  await held.fulfill({json:{packs}});
  await page.getByText('Plan and storage checked.',{exact:true}).waitFor();
  await disabled(false);
  await start.click();
  failPost=true;
  await confirmOnce();
  await textInPlan(/Plan out of date/);
  failPost=false;
  assert.equal(posts.length,1);
  assert.equal(posts[0].body.plan_id,packs[0].plan_id);
  await refresh(282000000000);
  await disabled(false);
  await start.click();
  await confirmOnce();
  const transfer=page.locator('.download-job');
  await transfer.getByRole('button',{name:'Cancel download'}).waitFor();
  assert.equal(posts.length,2);
  assert.equal(posts[1].body.pack,'books-classics');
  assert.equal(posts[1].body.max_bytes,1500000);
  assert.equal(posts[1].body.confirm,true);
  await choose('maps-archive');
  assert.match(await transfer.innerText(),/Books Classics/i);
  await disabled(true);
  await capture('running');
  await transfer.getByRole('button',{name:'Cancel download'}).click();
  const retry=button('Review and retry download');
  await retry.waitFor();
  await plan.getByText(/Books Classics · Download cancelled/).waitFor();
  assert.equal(await plan.getByText(/Download complete/).count(),0);
  assert.equal(posts[2].pathname,'/api/jobs/transfer-2/cancel');
  await retry.click();
  await start.click();
  await confirmOnce();
  await transfer.getByRole('button',{name:'Cancel download'}).waitFor();
  assert.equal(posts[3].body.pack,'books-classics');
  job={...job,state:'failed',error:'Interrupted. Partial files retained.'};
  await transfer.getByText(/Interrupted/).waitFor();
  await plan.getByText(/Books Classics · Download failed/).waitFor();
  assert.equal(await plan.getByText(/Download complete/).count(),0);
  await retry.click();
  await start.click();
  await confirmOnce();
  await transfer.getByRole('button',{name:'Cancel download'}).waitFor();
  assert.equal(posts[4].body.pack,'books-classics');
  Object.assign(packs[0].assets[0],{status:'VERIFIED',downloaded_bytes:1000000,downloaded_at:1796256000});
  job={...job,state:'completed',progress:100,done:1};
  await transfer.getByText('Library updated.',{exact:true}).waitFor();
  await button('View in Books').waitFor();
  await plan.getByRole('status').filter({hasText:'Books Classics · Download complete'}).waitFor();
  assert.match(await plan.locator('.download-result').innerText(),/1 \/ 1 files processed/);
  await plan.getByRole('button',{name:'Open Books',exact:true}).waitFor();
  await choose('maps-archive');
  await plan.getByText(/Books Classics · Download complete/).waitFor();
  await choose('books-classics');
  await page.locator('.download-completed').waitFor();
  assert.equal(posts.filter(p=>p.pathname==='/api/jobs/index').length,1);
  await capture('completed');
  await go('Library');
  await page.locator('#catalog-item-1').press('Enter');
  await button('Review mixed downloads').click();
  await textInPlan(/individual file destinations/i);
  assert.equal(await picker.inputValue(),'mixed');
  assert.equal(await card('mixed').getAttribute('aria-pressed'),'true');
  await focus('download-plan-title');
  // A withdrawn selection must not silently select its neighbor or poison a fresh choice.
  await page.locator('#download-storage').click();
  await page.locator('#storage-heading').waitFor();
  packs=packs.filter(p=>p.id!=='mixed');
  await button('Back to Download').click();
  await page.getByText(/This pack is no longer available/).waitFor();
  assert.equal(await picker.inputValue(),'');
  await picker.selectOption('books-classics');
  await textInPlan(/Enough space/);
  await disabled(false);
  assert.equal(posts.length,6);
  await go('Home');
  packs=[];
  await go('Download');
  await page.getByText('No registered packs yet',{exact:true}).waitFor();
  await go('Home');
  packs=catalog();
  for(let i=0;i<30;i++)packs.push(fixture('collection-'+i,'More offline reading.',[book],i+10));
  packs.at(-1).assets[0].license='';
  mapJobs=[{job_id:'map-transfer',name:'Regional extract',artifact_id:'extract',state:'downloading',
    source_name:'Regional data',bytes_done:25000,bytes_total:100000}];
  await go('Download');
  await picker.waitFor();
  assert.equal(await picker.locator('option').count(),34);
  await picker.selectOption('collection-29');
  await textInPlan(/license/i);
  await disabled(true);
  await page.locator('.map-download-jobs').getByText(/Regional extract/).waitFor();
  await button('Open Maps').click();
  await page.locator('.maps-destination').waitFor();
  assert.equal(posts.length,6);
  assert.deepEqual(violations,[]);
  await page.close();
  console.log('Download and transfer safeguards passed at '+width+'px.');
}

const server=await preview({preview:{host:'127.0.0.1',port:0}});
let browser;
try {
  browser=await chromium.launch({executablePath:process.env.CHROME_PATH});
  for (const [width,height] of [[1440,900],[390,844]]) await exercise(browser,new URL(server.resolvedUrls.local[0]),width,height);
} finally {
  await browser?.close();
  await server.close();
}

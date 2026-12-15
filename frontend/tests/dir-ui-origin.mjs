// Build the production UI first. Optional ORIGIN_BASELINE points to a pre-change
// build from the same branch. ORIGIN_CAPTURES must be a fresh absolute directory.
import assert from 'node:assert/strict';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {isAbsolute, join} from 'node:path';
import {preview} from 'vite';

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const {ready,disconnected,workspace_changed}=JSON.parse(await readFile(new URL('../../tests/fixtures/dir-ui-observations.json',import.meta.url)));
const {ORIGIN_BASELINE:baseline,ORIGIN_CAPTURES:output}=process.env;
if (output) {
  assert.ok(isAbsolute(output));
  await mkdir(output);
}
const origins=['Personal','Downloaded','Bundled','Unknown'];
const items=origins.map((label,index)=>({
  id:index+1,name:['Field notes','Field guide','Trail guide','Field survey'][index],
  origin:label.toLowerCase(),kind:'knowledge',entry_type:'file',categories:['Docs'],
  path:'knowledge/docs/fixture-'+index+'.txt',size:24000,parse_status:'indexed',
  readiness:index===3?'App needed':'Ready offline',ready_action:'Available on this drive.',
  source_id:index===2?'Example collection':'Local collection',source_url:'https://example.invalid/fixture',
  license:'CC0-1.0',source_version:'Fixture edition',handoffs:[],locate_available:false,
  preview_available:false,delete_available:false
}));
const replies={
  '/api/runtime':{model:'Local model',models:[],model_available:false,service_available:false,apps:[]},
  '/api/workspace/status':ready,'/api/health':{status:'ready',model_available:false},
  '/api/onboarding':{enabled:false},'/api/home':{settings:null,ready:[],recent:[],memory_error:null},
  '/api/music/playback':{playback:null},'/api/music/favorites':{items:[]},'/api/music/history':{history_revision:1},
  '/api/categories':{categories:[{name:'Docs',visible:true,count:4}]},
  '/api/library/packs':{packs:[],documents:[],index_current:true,index_state:'completed',total:0,next_offset:null},
};
const withoutOrigin=({origin,...fields})=>fields;
const controls='select[aria-label="Origin"]';
const baselineShots=new Map();
// Keep byte comparisons stable across contexts, including antialiased edges.
const browser=await chromium.launch({
  executablePath:process.env.CHROME_PATH,
  args:['--disable-gpu','--disable-skia-runtime-opts'],
});

async function exercise(server,width,reference) {
  const entry=new URL(server.resolvedUrls.local[0]);
  const page=await browser.newPage({viewport:{width,height:width===390?844:900},reducedMotion:'reduce',
    serviceWorkers:'block',locale:'en-US',timezoneId:'UTC'});
  page.setDefaultTimeout(5000);
  const violations=[];
  let search=false, workspace=ready;
  page.on('pageerror',e=>violations.push(e.message));
  await page.route('**/*',route=>{
    const request=route.request();
    const {origin,pathname,searchParams:p}=new URL(request.url());
    if (entry.origin===origin && request.method()==='GET') {
      if (pathname==='/' || pathname.startsWith('/assets/')) return route.continue();
      if (pathname==='/api/workspace/status') return route.fulfill({json:workspace});
      if (Object.hasOwn(replies,pathname)) return route.fulfill({json:replies[pathname]});
      if (search && (p.has('origin') || p.has('include_origin'))) violations.push('Search requested origin metadata');
      if (pathname==='/api/catalog') {
        const rows=items.filter(item=>item.name.toLowerCase().includes((p.get('q')||'').toLowerCase()) &&
          (!p.get('category') || item.categories.includes(p.get('category'))) &&
          (!p.get('readiness') || item.readiness===p.get('readiness')) &&
          (!p.get('source') || item.source_id===p.get('source')) &&
          (!p.get('origin') || p.get('origin')==='all' || item.origin===p.get('origin')));
        return route.fulfill({json:{items:rows.map(withoutOrigin),registered_items:[],next_offset:null,
          sources:['Local collection','Example collection'],warnings:[]}});
      }
      if (/^\/api\/items\/[1-4]$/.test(pathname)) {
        const item=items[Number(pathname.split('/').at(-1))-1];
        return route.fulfill({json:p.get('include_origin')==='true'?item:withoutOrigin(item)});
      }
    }
    violations.push(request.method()+' '+pathname);
    return route.abort();
  });
  const button=name=>page.getByRole('button',{name,exact:true});
  const nav=page.locator('#main-navigation');
  const filter=page.locator(controls);
  const provenance=page.locator('.ui-provenance');
  const row=provenance.locator('dt').filter({hasText:/^Origin$/});
  const card=id=>page.locator('#catalog-item-'+id);
  async function go(name) {
    if (!await nav.isVisible()) await button('Menu').click();
    await nav.getByRole('button',{name,exact:true}).click();
    await card(1).waitFor();
  }
  async function capture(name,compare=true) {
    await page.mouse.move(0,0);
    await page.evaluate(async()=>{
      await document.fonts.ready;
      window.scrollTo({top:0,behavior:'instant'});
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
    });
    assert.deepEqual(violations,[]);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' overflow');
    const key=name+'-'+width;
    const shot=()=>page.screenshot({fullPage:true,animations:'disabled'});
    const image=await shot();
    if (output) await writeFile(join(output,(reference?'before-':'')+key+'.png'),image,{flag:'wx'});
    if (!baseline || !compare) return;
    // Remove the entire filter strip from both builds to account for its new
    // grid track and wrapping. Compare Search without touching its layout.
    let normalized=image;
    if (!search) {
      const style=await page.addStyleTag({content:'.library-view>.catalog-filters, .ui-provenance dt[data-test-origin], .ui-provenance dt[data-test-origin]+dd {display:none!important}'});
      await row.evaluateAll(nodes=>nodes.forEach(node=>node.setAttribute('data-test-origin','')));
      normalized=await shot();
      await style.evaluate(el=>el.remove());
      await row.evaluateAll(nodes=>nodes.forEach(node=>node.removeAttribute('data-test-origin')));
    }
    if (reference) baselineShots.set(key,normalized);
    else assert.ok(normalized.equals(baselineShots.get(key)),key+' changed beyond Origin and its reflow');
  }
  async function close() {
    const back=page.locator('.catalog-back');
    if (await back.isVisible()) await back.click();
    else await page.locator('.close-detail').click();
    await provenance.waitFor({state:'detached'});
  }
  async function ids(expected) {
    await page.waitForFunction(ids=>JSON.stringify([...document.querySelectorAll('[id^="catalog-item-"]')].map(n=>n.id))===JSON.stringify(ids),
      expected.map(id=>'catalog-item-'+id));
  }
  await page.goto(entry.href);
  await go('Library');
  await button('Card view').click();
  await ids([1,2,3,4]);
  const strip=page.locator('.library-view>.catalog-filters');
  assert.deepEqual(await strip.locator('select').evaluateAll(nodes=>nodes.map(el=>el.getAttribute('aria-label'))),
    reference?['Readiness','Source']:['Readiness','Source','Origin']);
  assert.ok(await strip.evaluate(el=>{
    const boxes=[...el.children].map(child=>child.getBoundingClientRect());
    return boxes.every((a,i)=>a.width>0 && a.left>=0 && a.right<=innerWidth &&
      boxes.slice(i+1).every(b=>a.right<=b.left || b.right<=a.left || a.bottom<=b.top || b.bottom<=a.top));
  }),'Library controls must not overlap or leave the viewport');
  await capture('cards');
  await button('Table view').click();
  await page.locator('table #catalog-item-1').waitFor();
  await capture('table');
  await button('Card view').click();
  await card(1).press('Enter');
  await provenance.waitFor();
  await capture('details');
  await close();
  if (!reference) {
    assert.deepEqual(await filter.locator('option').allTextContents(),['All origins',...origins]);
    assert.equal(await filter.inputValue(),'');
    const source=page.getByLabel('Source',{exact:true});
    await source.focus();
    await page.keyboard.press('Tab');
    assert.ok(await filter.evaluate(el=>el===document.activeElement));
    for (const [index,label] of origins.entries()) {
      await filter.press(label[0].toLowerCase());
      await ids([index+1]);
      await card(index+1).press('Enter');
      await row.waitFor();
      assert.equal(await row.evaluate(node=>node.nextElementSibling.textContent),label);
      assert.equal(await row.evaluate(node=>node.previousElementSibling.previousElementSibling.textContent),'Source');
      await close();
      assert.equal(await filter.inputValue(),label.toLowerCase());
    }
    await filter.selectOption('downloaded');
    await ids([2]);
    await page.locator('[data-category="Docs"]').click();
    await source.selectOption('Local collection');
    const readiness=page.getByLabel('Readiness',{exact:true});
    await readiness.selectOption('Ready offline');
    const query=page.locator('#catalog-query');
    await query.fill('Field');
    const combined=page.waitForRequest(req=>{
      const p=new URL(req.url()).searchParams;
      return p.get('q')==='Field' && p.get('category')==='Docs' && p.get('origin')==='downloaded' &&
        p.get('readiness')==='Ready offline' && p.get('source')==='Local collection';
    });
    await query.press('Enter');
    await combined;
    await ids([2]);
    await button('Table view').click();
    await page.locator('table #catalog-item-2').waitFor();
    await capture('combined',false);
    await page.locator('table #catalog-item-2').press('Enter');
    await row.waitFor();
    await close();
    assert.equal(await filter.inputValue(),'downloaded');
    await filter.selectOption('');
    await ids([1,2]);
    assert.equal(await source.inputValue(),'Local collection');
    assert.equal(await readiness.inputValue(),'Ready offline');
    assert.equal(await query.inputValue(),'Field');
    await capture('cleared',false);
  }
  search=true;
  await go('Search');
  await page.locator('.search-view #catalog-item-1').waitFor();
  assert.equal(await filter.count(),0);
  await capture('search');
  await card(1).click();
  await provenance.waitFor();
  assert.equal(await row.count(),0);
  await capture('search-details');
  if (!reference) {
    // Loss of identity must unmount the previous detail, including hidden DOM.
    const recheck=()=>page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
    workspace=disconnected;
    await recheck();
    await button('Retry').waitFor();
    assert.equal(await provenance.count(),0);
    assert.equal(await card(1).count(),0);
    workspace=ready;
    await button('Retry').press('Enter');
    await card(1).waitFor();
    assert.equal(await provenance.count(),0);
    search=false;
    await go('Library');
    await card(1).press('Enter');
    await provenance.waitFor();
    workspace=workspace_changed;
    await recheck();
    await page.locator('main').getByText(/Workspace changed/).first().waitFor();
    assert.equal(await provenance.count(),0);
    assert.equal(await button('Retry').count(),0);
    workspace=ready;
    await recheck();
    assert.equal(await card(1).count(),0);
    await page.reload();
    await go('Library');
    await card(1).waitFor();
    assert.equal(await provenance.count(),0);
    assert.deepEqual(violations,[]);
  }
  await page.close();
  console.log((reference?'Baseline':'Origin')+' passed at '+width+'px');
}

try {
  for (const reference of baseline?[true,false]:[false]) {
    const server=await preview({build:{outDir:reference?baseline:'dist'},preview:{host:'127.0.0.1',port:0}});
    try {
      for (const width of [1440,390]) await exercise(server,width,reference);
    } finally {await server.close();}
  }
} finally {await browser.close();}

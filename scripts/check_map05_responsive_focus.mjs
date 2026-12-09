// Disposable installed indexes; verify Maps and compact Catalog do not compete for focus.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {startServer} from './map05_browser_server.mjs';
const [dataRoot,v4File,output]=process.argv.slice(2);
if(!output)throw Error('Usage: check_map05_responsive_focus.mjs DATA_ROOT V4_SQLITE NEW_REPORT');
const repo=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const config=JSON.parse(await fs.readFile(path.join(repo,'config/map-places.json')));
const region='pt-lisbon-addresses';
const base=config.packages.find(i=>i.region===region),update=config.updates.find(i=>i.region===region&&i.edition.endsWith('-v4'));
const tmp=await fs.mkdtemp(path.join(os.tmpdir(),'map05-responsive-'));
const report={temporaryRoot:true,breakpoints:[],errors:[],external:[]};let browser,server;
try{
 for(const p of ['maps/packages/global-overview','maps/packages/gazetteer',base.path])await fs.cp(path.join(dataRoot,p),path.join(tmp,p),{recursive:true});
 const dest=path.join(tmp,update.path.replace('/packages/','/imports/'));await fs.mkdir(path.dirname(dest),{recursive:true});await fs.copyFile(v4File,dest);
 server=await startServer(repo,tmp);
 const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');browser=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true});
 const context=await browser.newContext({viewport:{width:390,height:844},serviceWorkers:'block'});
 await context.route('**/*',r=>{if(new URL(r.request().url()).origin!==server.origin){report.external.push(r.request().url());return r.abort();}return r.continue();});
 const page=await context.newPage();page.on('pageerror',e=>report.errors.push(String(e)));
 const item={id:9001,name:'Responsive map item',entry_type:'file',categories:['Maps'],kind:'maps',readiness:'Limited support',ready_action:'Synthetic catalog item for focus validation.',preview_available:false,handoffs:[],locate_available:false,delete_available:false,path:'maps/test.gpkg',source_url:null,source_version:null,license:null,source_verified_at:null,last_verified:null,size:1,parse_status:'unsupported'};
 await page.route('**/api/catalog?*',r=>r.fulfill({json:{items:[item],registered_items:[],next_offset:null,sources:[],warnings:[]}}));
 await page.route('**/api/items/9001',r=>r.fulfill({json:item}));
 await page.goto(server.origin);await page.getByRole('button',{name:'Explore maps',exact:true}).click();await page.locator('[data-map-ready="true"]').waitFor({timeout:30000});
 let release;const delayed=new Promise(resolve=>{release=resolve;});
 const endpoint=server.origin+'/api/maps/search/regions/'+region+'/update';
 await page.route(endpoint,async r=>{await delayed;await r.continue();});
 await page.getByRole('button',{name:'Review and update to '+update.edition,exact:true}).click();
 await page.getByRole('dialog',{name:'Update',exact:true}).getByRole('button',{name:'Update',exact:true}).click();
 await page.locator('#catalog-item-9001').click();await page.waitForFunction(()=>document.activeElement===document.querySelector('.detail-heading h2'));
 assert.equal(await page.locator('#map-search-scope').isVisible(),false);
 const response=page.waitForResponse(r=>r.url()===endpoint);release();assert.equal((await response).status(),200);
 await page.waitForFunction(()=>document.querySelector('.map-search').textContent.includes('index updated'));
 assert(await page.locator('.detail-heading h2').evaluate(el=>document.activeElement===el));
 await page.locator('.catalog-back').click();await page.waitForFunction(()=>document.activeElement?.id==='catalog-item-9001');report.hiddenUpdateAndBack=true;
 for(const scale of [100,200]){
  await page.evaluate(scale=>document.documentElement.style.fontSize=scale+'%',scale);
  for(const width of [390,768,791,792,793,820,1020,1021,1180]){
   await page.setViewportSize({width,height:900});
   assert.equal(await page.locator('.menu-toggle').isVisible(),width<=1020);
   const contentWidth=await page.locator('.catalog-view').evaluate(el=>el.clientWidth);
   await page.locator('#map-search-scope').focus();await page.keyboard.press('Tab');
   assert(await page.evaluate(()=>document.activeElement?.getClientRects().length>0),'Tab lands on visible control');
   await page.locator('#catalog-item-9001').click();await page.locator('.detail-heading h2').waitFor();
   const compact=contentWidth<=760;assert.equal(await page.locator('#map-search-scope').isVisible(),!compact);
   if(compact)await page.locator('.catalog-back').click();else await page.locator('.close-detail').click();
   await page.waitForFunction(()=>document.activeElement?.id==='catalog-item-9001');
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Page overflow at '+width+'/'+scale);
   await page.waitForFunction(()=>{const el=document.querySelector('.map-canvas');return Math.abs(el.clientWidth-el.querySelector('canvas').clientWidth)<=2;},null,{timeout:3000});
   const mapSize=await page.locator('.map-canvas').evaluate(el=>({container:el.clientWidth,canvas:el.querySelector('canvas')?.clientWidth}));
   assert(Math.abs(mapSize.container-mapSize.canvas)<=2,'Map canvas size tracks container');
   report.breakpoints.push({width,scale,contentWidth,compact,passed:true});
  }
 }
 assert.deepEqual(report.errors,[]);assert.deepEqual(report.external,[]);report.passed=true;
}catch(e){report.passed=false;report.error=String(e);process.exitCode=1;}
finally{await browser?.close();if(server){server.proc.kill('SIGTERM');await server.done;}await fs.rm(tmp,{recursive:true,force:true});await fs.writeFile(output,JSON.stringify(report,null,2)+'\n',{flag:'wx'});console.log(JSON.stringify(report));}

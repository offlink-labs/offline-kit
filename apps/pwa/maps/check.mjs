// Run only on disposable browser storage and private test packages.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import http from 'node:http';
import https from 'node:https';
import {X509Certificate,createHash} from 'node:crypto';
import path from 'node:path';
import os from 'node:os';
const {chromium,webkit} = await import(process.env.PLAYWRIGHT_MODULE);
const [engine,build,world,region] = process.argv.slice(2);
const profile = await fs.mkdtemp(path.join(os.tmpdir(),'map04-browser-'));
const types = {'.js':'application/javascript','.mjs':'application/javascript','.html':'text/html','.css':'text/css','.json':'application/json','.webmanifest':'application/manifest+json','.svg':'image/svg+xml','.png':'image/png'};
const tls = process.env.MAP04_LOCAL_CERT && {cert:await fs.readFile(process.env.MAP04_LOCAL_CERT),key:await fs.readFile(process.env.MAP04_LOCAL_KEY)};
const certPin = tls && createHash('sha256').update(new X509Certificate(tls.cert).publicKey.export({type:'spki',format:'der'})).digest('base64');
const serve = async (req,res) => {
  try {
    const file = path.resolve(build,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));
    assert.ok(file.startsWith(path.resolve(build)+path.sep));
    const data = await fs.readFile(file);
    res.writeHead(200,{'Content-Type':types[path.extname(file)] || 'application/octet-stream'}).end(data);
  } catch { res.writeHead(404).end(); }
};
const server = tls ? https.createServer(tls,serve) : http.createServer(serve);
await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
const origin = (tls ? 'https://' : 'http://')+'127.0.0.1:' + server.address().port;
const checks = [], external = [], errors = [];
let ctx;
async function launch() {
  ctx = await ({chromium,webkit}[engine]).launchPersistentContext(profile,{
    ...(engine === 'chromium' ? {executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--enable-unsafe-swiftshader',...(tls ? ['--ignore-certificate-errors-spki-list='+certPin] : [])]} : {}),
    ignoreHTTPSErrors:!!tls && engine === 'webkit',
    ...(engine === 'webkit' && process.env.WEBKIT_PATH ? {executablePath:process.env.WEBKIT_PATH}:{}),
    viewport:{width:390,height:844}
  });
  ctx.setDefaultTimeout(20000);
  ctx.on('request', r => { if (/^https?:/.test(r.url()) && new URL(r.url()).origin !== origin) external.push(r.url()); });
  const page = await ctx.newPage();
  await page.bringToFront();
  page.on('console', m => { if (m.text().startsWith('MAP-04 ')) console.error(m.text()); });
  if (process.env.MAP04_DEBUG) { page.on('console',m=>console.error(m.type(),m.text())); page.on('requestfailed',r=>console.error('failed',r.url(),r.failure())); page.on('worker',w=>console.error('worker',w.url())); }
  if (process.env.MAP04_DEBUG) page.on('response',r=>{if(r.status()>=400) console.error(r.status(),r.url());});
  page.on('pageerror',e => errors.push(String(e)));
  return page;
}
async function status(page,pattern) {
  try { await page.locator('#status').filter({hasText:pattern}).waitFor({timeout:90000}); }
  catch(e) {console.error('map state',await page.evaluate(()=>{
    const m=window.observedMap;
    return m && {loaded:m.loaded(),tiles:m.areTilesLoaded(),style:m.isStyleLoaded(),moving:m.isMoving(),size:[m.getCanvas().width,m.getCanvas().height],visibility:document.visibilityState,resources:performance.getEntriesByType('resource').slice(-8).map(r=>r.name)};
  }));console.error('cache entries',await page.evaluate(async()=>Promise.all((await caches.keys()).map(async k=>[k,(await(await caches.open(k)).keys()).length]))));throw Error('Expected '+pattern+'; status '+await page.locator('#status').textContent()+'; '+errors, {cause:e});}
}
try {
  let page = await launch();
  await page.goto(origin+'/index.html');
  await page.getByRole('button',{name:'Prepare offline viewer'}).click();
  await page.waitForFunction(() => /Offline viewer (prepared|available)|Missing viewer files|preparation failed/.test(document.getElementById('status').textContent),null,{timeout:90000});
  if (/Missing viewer files|preparation failed/.test(await page.locator('#status').textContent())) {
    throw Error(await page.locator('#status').textContent());
  }
  console.error('MAP-04 verified viewer shell');
  checks.push('verified shell prepared');
  if (process.env.MAP04_DEBUG) await page.evaluate(async () => {
    const {Map} = await import('./lib/maplibre-gl.mjs');
    const add = Map.prototype.addControl;
    Map.prototype.addControl = function(...args) {window.observedMap=this;return add.apply(this,args);};
  });
  for (const [name,file] of [['Worldwide overview',world],['Atlanta area',region]]) {
    await page.locator('#packs').selectOption({label:name});
    await page.locator('#source').setInputFiles(file);
    await page.locator('#save').click(); await status(page,/Saved and verified/);
    await page.locator('#open').click(); await status(page,name+' ready offline');
    console.error('MAP-04 rendered '+name);
    checks.push(name+' saved, verified, and rendered');
  }
  // Interrupt a real OPFS writer after a chunk but before commit by closing
  // its browsing context. Keep the original input outside disposable storage.
  page.once('dialog', d => d.accept());
  await page.locator('#remove').click(); await status(page,'Saved copy removed');
  await page.locator('#source').setInputFiles(region);
  await page.evaluate(() => {
    const write = FileSystemWritableFileStream.prototype.write;
    FileSystemWritableFileStream.prototype.write = async function(chunk) {
      await write.call(this,chunk);
      window.wrotePartialMap = true;
      await new Promise(() => {});
    };
  });
  await page.locator('#save').click();
  await page.waitForFunction(() => window.wrotePartialMap === true);
  await page.close();
  page = await ctx.newPage();
  page.on('pageerror',e => errors.push(String(e)));
  await page.goto(origin+'/index.html'); await status(page,/Offline viewer available/);
  await page.locator('#packs').selectOption({label:'Atlanta area'});
  await page.locator('#open').click(); await status(page,/Saved copy unavailable|File size differs|Checksum mismatch/);
  await page.locator('#source').setInputFiles(region);
  await page.locator('#save').click(); await status(page,/Saved and verified/);
  checks.push('tab terminated with an open writer, partial copy rejected, retry succeeded');
  const stats = await page.evaluate(async () => {
    const {openMap,installMap,removeMap} = await import('./storage.js');
    const pack = (await (await fetch('packages.json')).json())[1];
    const saved = await openMap(pack);
    const file = new File([await saved.arrayBuffer()],"input.pmtiles");
    const times = [];
    for (let i=0;i<100;i++) {
      const offset = Math.floor((file.size-1048576)*((i*37)%100)/99), start=performance.now();
      const bytes=await saved.slice(offset,offset+1048576).arrayBuffer();
      if(bytes.byteLength!==1048576) throw Error('Short read');
      times.push(performance.now()-start);
    }
    await removeMap(pack);
    console.info('MAP-04 testing quota');
    const storage = navigator.storage;
    Object.defineProperty(storage,'estimate',{configurable:true,value:async()=>({usage:100,quota:100})});
    try { await installMap(pack,file,new AbortController().signal,()=>{});throw Error('Quota check missed'); }
    catch(e){if(!e.message.includes('Insufficient'))throw e;} finally {delete storage.estimate;}
    console.info('MAP-04 testing cancellation');
    const controller = new AbortController();
    try { await installMap(pack,file,controller.signal,()=>controller.abort()); throw Error('Accepted cancellation'); }
    catch(e){if(e.name!=='AbortError')throw e;}
    try {await openMap(pack);throw Error('Opened cancelled copy');}catch(e){if(e.name!=='NotFoundError')throw e;}
    const corrupt = new File([new Uint8Array([0]),file.slice(1)],'bad.pmtiles');
    try {await installMap(pack,corrupt,new AbortController().signal,()=>{});throw Error('Accepted bad hash');}
    catch(e){if(!e.message.includes('Checksum mismatch'))throw e;}
    await installMap(pack,file,new AbortController().signal,()=>{});
    const dir = await (await navigator.storage.getDirectory()).getDirectoryHandle('offlink-map04-v1');
    const handle = await dir.getFileHandle(pack.sha256+'.pmtiles');
    console.info('MAP-04 damaging disposable file');
    const writer = await handle.createWritable();
    await writer.write(corrupt); await writer.close();
    try {await openMap(pack);throw Error('Opened damaged saved copy');}
    catch(e){if(!e.message.includes('Checksum mismatch'))throw e;}
    await installMap(pack,file,new AbortController().signal,()=>{});
    console.info('MAP-04 restored file');
    return {reads:times.length,p95Ms:times.sort((a,b)=>a-b)[94]};
  });
  checks.push('100 random-access reads','cancel and retry','checksum rejection','injected quota shortage','damaged saved copy rejected and restored');
  await ctx.close();
  await new Promise(resolve=>server.close(resolve));
  page = await launch();
  // WebKit's emulated offline switch aborts navigation before worker dispatch.
  // The origin is already shut down for both engines.
  if (engine === 'chromium') await ctx.setOffline(true);
  await page.goto(origin+'/index.html'); await status(page,/Offline viewer available/);
  await page.locator('#packs').selectOption({label:'Atlanta area'});
  await page.locator('#open').click(); await status(page,'Atlanta area ready offline');
  checks.push(engine === 'chromium' ? 'cold relaunch and region render with host stopped and browser offline' : 'cold relaunch and region render with host stopped');
  page.once('dialog',d=>d.accept());
  await page.locator('#remove').click(); await status(page,'Saved copy removed');
  await page.locator('#open').click(); await status(page,'Saved copy unavailable');
  await page.locator('#packs').selectOption({label:'Worldwide overview'});
  await page.locator('#open').click(); await status(page,'Worldwide overview ready offline');
  checks.push('independent removal and overview recovery');
  await page.evaluate(async()=>{
    const reg = await navigator.serviceWorker.ready;
    await new Promise((resolve,reject) => {
      const req = indexedDB.open('offlink-map04:'+reg.scope+':viewer');
      req.onsuccess = () => {
        const db = req.result, tx = db.transaction('assets','readwrite'), store = tx.objectStore('assets');
        const keys = store.getAllKeys();
        keys.onsuccess = () => store.delete(keys.result.find(key=>key.endsWith('/sprites/v4/light.json')));
        tx.oncomplete=()=>{db.close();resolve();}; tx.onabort=()=>reject(tx.error);
      };
    });
  });
  await page.locator('#open').click(); await status(page,'Missing viewer files');
  await page.reload();
  await page.getByRole('button',{name:'Restore viewer files'}).waitFor();
  checks.push('missing dependency detected and offline recovery screen available');
  assert.deepEqual(errors,[]); assert.deepEqual(external,[]);
  console.log(JSON.stringify({engine, browserVersion:ctx.browser()?.version(), origin:tls ? 'disposable loopback HTTPS' : 'loopback HTTP', workerSha256:createHash('sha256').update(await fs.readFile(path.join(build,'worker.js'))).digest('hex'), checks, stats, errors, external},null,2));
} finally {
  await ctx?.close(); server.close(); await fs.rm(profile,{recursive:true,force:true});
}

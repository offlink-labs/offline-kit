// Explicit opt-in browser test against a disposable MAP-02 loopback server.
// PLAYWRIGHT_MODULE, CHROME_PATH, MAP02_OUTPUT must reference local paths.
import fs from 'node:fs/promises';
import path from 'node:path';
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE);
const origin = 'http://127.0.0.1:8778';
const output = process.env.MAP02_OUTPUT;
if (!output || !path.isAbsolute(output)) throw new Error('MAP02_OUTPUT must be absolute');
await fs.mkdir(output, {recursive:true});
const report = {startedAt:new Date().toISOString(), origin,
  isolation:'Browser context denies every HTTP(S) origin except the exact disposable loopback origin; service workers blocked; WebSockets blocked. Host remains online.',
  blocked:[], requests:[], responses:[], failures:[], consoleErrors:[], cases:[], passed:false};
const browser = await chromium.launch({executablePath:process.env.CHROME_PATH, headless:true});
report.browser = browser.version();
const context = await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
let phase = 'control';
await context.route('**/*', route => {
  const url = route.request().url();
  if (new URL(url).origin !== origin) {
    report.blocked.push({phase,url,kind:'http'});
    return route.abort('blockedbyclient');
  }
  return route.continue();
});
await context.routeWebSocket('**/*', socket => {
  report.blocked.push({phase,url:socket.url(),kind:'websocket'});
  socket.close();
});
context.on('request', request => report.requests.push({phase,url:request.url(),method:request.method(),range:request.headers().range||null}));
context.on('response', response => report.responses.push({phase,url:response.url(),status:response.status(),contentRange:response.headers()['content-range']||null}));
context.on('requestfailed', request => report.failures.push({phase,url:request.url(),reason:request.failure()?.errorText}));
await context.tracing.start({screenshots:true,snapshots:true,sources:false});
const controlPage = await context.newPage();
const page = await context.newPage();
page.on('pageerror', error => report.consoleErrors.push({phase,message:String(error)}));
page.on('console', message => {if(message.type()==='error')report.consoleErrors.push({phase,message:message.text()});});
const ready = async text => {
  await page.getByText(text,{exact:true}).waitFor({timeout:30000});
  await page.locator('.map-canvas[data-map-idle="true"]').waitFor({timeout:30000});
};
const locateMap=()=>{
        const node=document.querySelector('.map-canvas');
        let fiber=node[Object.keys(node).find(key=>key.startsWith('__reactFiber$'))];
        while(fiber) {
          let hook=fiber.memoizedState;
          while(hook) {
            const value=hook.memoizedState?.current;
            if(value&&typeof value.jumpTo==='function'&&typeof value.queryRenderedFeatures==='function') {return value;}
            hook=hook.next;
          }
          fiber=fiber.return;
        }
        throw new Error('Cannot locate test map ref');
};

try {
  // Negative control is intercepted before any DNS or external transfer.
  try {await controlPage.goto('https://map02-network-control.invalid/',{timeout:10000});}
  catch(error) {report.controlError=String(error).split('\n')[0];}
  report.blockingControlPassed=report.blocked.some(x=>x.phase==='control'&&x.url==='https://map02-network-control.invalid/');
  if(!report.blockingControlPassed)throw new Error('External denial control failed');
  await controlPage.close();
  phase='application';
  await page.goto(origin,{waitUntil:'domcontentloaded'});
  await page.getByRole('button',{name:'Explore maps',exact:true}).click();
  await ready('Worldwide overview ready offline.');
  for (const [id,name] of [['atlanta-area-candidate','Atlanta area'],['valencia-area-candidate','Valencia area'],['portugal-area-candidate','Portugal area, including islands']]) {
    const bounds={ 'atlanta-area-candidate':[-85.3,33,-83.1,34.8], 'valencia-area-candidate':[-1.8,37.8,.8,40.9], 'portugal-area-candidate':[-31.3,30,-6,42.2]}[id];
    const started=Date.now();
    await page.getByRole('article').filter({hasText:name}).getByRole('button',{name:'Use as detailed layer',exact:true}).click();
    await ready(`${name} detail ready offline.`);
    const item={id,name,readyMs:Date.now()-started};
    await page.getByRole('region',{name:'Offline world map. Use arrow keys to pan and plus or minus to zoom.',exact:true}).press('ArrowRight');
    // Observe a completed animation, not the preceding idle state.
    await page.waitForTimeout(800);
    await ready(`${name} detail ready offline.`);
    item.map=await page.locator('.map-canvas').evaluate(node=>({...node.dataset}));
    await page.locator('.map-canvas').screenshot({path:path.join(output,`${id}.png`)});
    if(process.env.MAP02_PERFORMANCE==='1') {
      item.warmZoomSettleMs=[];
      for(const direction of ['Zoom in','Zoom out','Zoom in']) {
        const previous=await page.locator('.map-canvas').getAttribute('data-map-frame');
        await page.getByRole('button',{name:direction,exact:true}).click();
        await page.waitForFunction(previous=>{
          const node=document.querySelector('.map-canvas');
          return node.dataset.mapIdle==='true'&&node.dataset.mapFrame!==previous;
        },previous,{timeout:30000});
        item.warmZoomSettleMs.push(Number(await page.locator('.map-canvas').getAttribute('data-map-settle-ms')));
      }
    }
    item.seamViews=[];
    // Refit the region before each directional probe; record the resulting zoom.
    for (const [view,key] of [['west','ArrowLeft'],['east','ArrowRight'],['north','ArrowUp'],['south','ArrowDown'],['zoom-out',null]]) {
      await page.getByRole('button',{name:'Hide regional detail',exact:true}).click();
      await ready('Worldwide overview ready offline.');
      await page.getByRole('article').filter({hasText:name}).getByRole('button',{name:'Use as detailed layer',exact:true}).click();
      await ready(`${name} detail ready offline.`);
      const canvas=page.getByRole('region',{name:'Offline world map. Use arrow keys to pan and plus or minus to zoom.',exact:true});
      if(key) {
        for(let n=0;n<8;n++) { await canvas.press(key); await page.waitForTimeout(350); }
      } else {
        await page.getByRole('button',{name:'Zoom out',exact:true}).click();
      }
      await page.waitForTimeout(800);
      // Directional pans may deliberately leave the selected package.
      const mapHandle=await page.evaluateHandle(locateMap);
      const [lng,lat]=await mapHandle.evaluate(map=>map.getCenter().toArray());
      await mapHandle.dispose();
      const outside=lng<bounds[0]||lng>bounds[2]||lat<bounds[1]||lat>bounds[3];
      await ready(outside?`Outside coverage for ${name} · worldwide overview.`:`${name} detail ready offline.`);
      const filename=`${id}-${view}.png`;
      await page.locator('.map-canvas').screenshot({path:path.join(output,filename)});
      item.seamViews.push({view,filename,map:await page.locator('.map-canvas').evaluate(node=>({...node.dataset}))});
    }
    if(process.env.MAP02_FIXED_VIEWS==='1') {
      // Test-only access to the existing React map ref; no shipped debug hook.
      await page.evaluate(locateMapHandle=>{window.__map02TestMap=locateMapHandle;},await page.evaluateHandle(locateMap));
      const [w,s,e,n]=bounds, x=(w+e)/2,y=(s+n)/2;
      const points=[['west',w,y],['east',e,y],['north',x,n],['south',x,s],['nw',w,n],['ne',e,n],['sw',w,s],['se',e,s]];
      if(id==='portugal-area-candidate')points.push(['lisbon',-9.14,38.72],['azores',-25.67,37.74],['madeira',-16.92,32.65]);
      const maximum=id==='portugal-area-candidate'?11:12;
      item.fixedViews=[];
      for(const [label,lon,lat] of points)for(const zoom of [5,8,maximum]) {
        await page.evaluate(({lon,lat,zoom})=>new Promise((resolve,reject)=>{
          const map=window.__map02TestMap;
          const timeout=setTimeout(()=>reject(new Error('Fixed view did not settle within 30 seconds')),30000);
          map.once('idle',()=>{clearTimeout(timeout);resolve();});map.jumpTo({center:[lon,lat],zoom});
        }),{lon,lat,zoom});
        const state=await page.evaluate(()=>{
          const map=window.__map02TestMap;
          const features=map.queryRenderedFeatures().filter(f=>f.layer.type==='symbol'&&f.layer['source-layer']==='places'&&f.geometry.type==='Point');
          // Same name at nearly the same anchor from both sources is a duplicate.
          const names=new Map();
          for(const f of features) {
            const name=f.properties['name:en']||f.properties.name;
            if(!name)continue;
            const key=name+'|'+f.geometry.coordinates.map(x=>x.toFixed(2)).join(',');
            if(!names.has(key))names.set(key,new Set());names.get(key).add(f.source);
          }
          return {center:map.getCenter().toArray(),zoom:map.getZoom(),duplicateAnchors:[...names].filter(([,sources])=>sources.size>1).map(([key])=>key),labelFeatures:features.length};
        });
        const filename=`${id}-fixed-${label}-z${zoom}.png`;
        await page.locator('.map-canvas').screenshot({path:path.join(output,filename)});
        item.fixedViews.push({filename,...state});
        console.log(`Captured ${filename}`);
      }
      if(item.fixedViews.some(view=>view.duplicateAnchors.length))throw new Error('Duplicate cross-source place labels');
    }
    item.rangeResponses=report.responses.filter(x=>x.url.includes(`/regions/${id}/`)&&x.status===206).length;
    report.cases.push(item);
    await page.getByRole('button',{name:'Hide regional detail',exact:true}).click();
    await ready('Worldwide overview ready offline.');
  }
  await page.locator('.map-canvas').screenshot({path:path.join(output,'overview-restored.png')});
  report.overviewRestored=true;
  report.externalApplicationRequests=report.requests.filter(x=>x.phase==='application'&&new URL(x.url).origin!==origin);
  report.failedMapRequests=report.failures.filter(x=>x.phase==='application'&&x.url.includes('/api/maps/'));
  report.cancelledStatusRequests=report.failedMapRequests.filter(x=>x.url===origin+'/api/maps/status'&&x.reason==='net::ERR_ABORTED');
  report.unexpectedMapFailures=report.failedMapRequests.filter(x=>!report.cancelledStatusRequests.includes(x));
  report.badMapResponses=report.responses.filter(x=>x.url.includes('/api/maps/')&&x.status>=400);
  report.passed=report.blockingControlPassed&&report.externalApplicationRequests.length===0&&report.blocked.filter(x=>x.phase==='application').length===0&&report.unexpectedMapFailures.length===0&&report.badMapResponses.length===0&&report.cases.every(x=>x.rangeResponses>0);
} catch(error) { report.error=String(error); }
finally {
  report.finishedAt=new Date().toISOString();
  await context.tracing.stop({path:path.join(output,'trace.zip')});
  await fs.writeFile(path.join(output,'report.json'),JSON.stringify(report,null,2)+'\n');
  await browser.close();
}
console.log(JSON.stringify({passed:report.passed,cases:report.cases,error:report.error,externalApplicationRequests:report.externalApplicationRequests?.length,failedMapRequests:report.failedMapRequests?.length,badMapResponses:report.badMapResponses?.length},null,2));
if(!report.passed)process.exitCode=1;

// MAP-03 browser acceptance. All remote-origin requests are recorded and aborted.
import fs from 'node:fs';
import {execFileSync} from 'node:child_process';
import {checkKeyboardPan} from './map03_keyboard_check.mjs';

const loginPassword=fs.readFileSync(0,'utf8').trim();
if(!/^[A-Za-z0-9_-]{32}$/.test(loginPassword))throw new Error('Current server login required on stdin');
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const origin=process.env.MAP03_TEST_ORIGIN||'http://127.0.0.1:8768';
const output=process.env.MAP03_TEST_OUTPUT||'/tmp/map03-browser-evidence';
const packageId=process.env.MAP03_TEST_PACKAGE_ID;
const packageName=process.env.MAP03_TEST_PACKAGE_NAME;
const serverStartedAtMs=Number(process.env.MAP03_TEST_SERVER_STARTED_AT_MS||0);
if(new URL(origin).hostname!=='127.0.0.1')throw new Error('MAP-03 acceptance requires a loopback server');
if(!packageId||!packageName)throw new Error('MAP-03 package ID and name are required');
fs.mkdirSync(output,{recursive:true});
const externalRequests=[],pageErrors=[],requestFailures=[],responses=[];
let peakBrowserRssKiB=0;
const systemSamples=[];
const initialSwap=()=>execFileSync('sysctl',['-n','vm.swapusage'],{encoding:'utf8'}).trim();
function sampleSystem(){
  const vm=execFileSync('vm_stat',[],{encoding:'utf8'});
  const pageSize=Number(vm.match(/page size of (\d+) bytes/)?.[1]||0);
  const pages=Object.fromEntries([...vm.matchAll(/^Pages (free|active|inactive|speculative|throttled|wired down|occupied by compressor):\s+(\d+)\.?/gm)].map(m=>[m[1],Number(m[2])]));
  const swap=initialSwap();
  const pressure=execFileSync('memory_pressure',['-Q'],{encoding:'utf8'}).trim();
  let pressureLevel=null;
  try{pressureLevel=Number(execFileSync('sysctl',['-n','kern.memorystatus_vm_pressure_level'],{encoding:'utf8'}).trim());}catch{}
  const sample={at:new Date().toISOString(),pageSize,pages,swap,pressure,pressureLevel};
  systemSamples.push(sample);return sample;
}
const initialSwapValue=initialSwap();
sampleSystem();
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true});
const cdp=await browser.newBrowserCDPSession();
async function sampleMemory(){
  const {processInfo}=await cdp.send('SystemInfo.getProcessInfo');
  const pids=processInfo.map(p=>p.id);
  if(pids.length){
    const raw=execFileSync('ps',['-o','rss=','-p',pids.join(',')],{encoding:'utf8'}).trim();
    const total=raw?raw.split(/\s+/).map(Number).reduce((a,b)=>a+b,0):0;
    peakBrowserRssKiB=Math.max(peakBrowserRssKiB,total);
  }
  sampleSystem();
}
const context=await browser.newContext({httpCredentials:{username:'kit',password:loginPassword,origin},viewport:{width:1440,height:1000}});
await context.route('**/*',route=>{
  const url=new URL(route.request().url());
  if(url.origin!==origin){externalRequests.push(url.href);return route.abort();}
  return route.continue();
});
const page=await context.newPage();
page.on('console',message=>{if(message.type()==='error')pageErrors.push(message.text());});
page.on('pageerror',error=>pageErrors.push(String(error)));
page.on('requestfailed',request=>{
  const url=new URL(request.url());
  if(url.pathname.startsWith('/api/maps/')||url.pathname.includes('maplibre-gl-worker'))
    requestFailures.push({url:request.url(),failure:request.failure()});
});
page.on('response',response=>{
  const url=new URL(response.url());
  if(url.pathname.startsWith('/api/maps/'))responses.push({path:url.pathname,status:response.status(),range:response.request().headers()['range']||null});
});
const sampler=setInterval(()=>sampleMemory().catch(error=>pageErrors.push(String(error))),1000);
const report={hardware:process.env.MAP03_TEST_HARDWARE||'target M1 (hardware checked by Python runner)',
  packageId,packageName,browser:browser.version(),networkPolicy:'Every non-loopback browser request was blocked and logged',
  budgets:{coldStartThroughReadyMs:30000,overviewFirstRenderMs:5000,regionalFirstRenderMs:5000,
    regionalReloadRenderMs:5000,warmZoomSettleMs:1000,browserRssKiB:1048576,
    swapGrowthBytes:536870912,installedMapBytes:100000000}};
try{
  await page.goto(origin,{waitUntil:'domcontentloaded',timeout:20000});
  const coldBegin=serverStartedAtMs||Date.now();
  const overviewBegin=Date.now();
  await page.getByRole('button',{name:'Explore maps',exact:true}).click();
  await page.locator('[data-map-ready="true"]').waitFor({timeout:15000});
  report.coldStartThroughReadyMs=Math.round(Date.now()-coldBegin);
  report.overviewFirstRenderMs=Date.now()-overviewBegin;
  const attribution=page.locator('.map-attribution');
  report.attributionVisible=await attribution.isVisible()&&
    (await attribution.innerText()).includes('OpenStreetMap contributors');
  const item=page.locator('.region-package').filter({has:page.getByRole('heading',{name:packageName,exact:true})});
  await item.waitFor({state:'visible',timeout:10000});
  const selectedButton=item.getByRole('button',{name:'Use as detailed layer',exact:true});
  await selectedButton.waitFor({state:'visible',timeout:10000});
  let regionalBegin=Date.now();
  await selectedButton.click();
  await page.getByText(`${packageName} detail ready offline.`,{exact:true}).waitFor({timeout:15000});
  report.regionalFirstRenderMs=Date.now()-regionalBegin;
  const canvas=page.locator('.map-canvas');
  await page.waitForTimeout(750);
  report.regionalRequests=responses.filter(r=>r.path===`/api/maps/regions/${packageId}/region.pmtiles`).length;
  report.regionalRangeResponses=responses.filter(r=>r.path===`/api/maps/regions/${packageId}/region.pmtiles`&&r.status===206).length;
  report.mapAssetPaths=[...new Set(responses.filter(r=>r.path.startsWith('/api/maps/assets/')).map(r=>r.path))];
  report.localFontsRequested=report.mapAssetPaths.some(path=>path.includes('/fonts/'));
  report.localSpritesRequested=report.mapAssetPaths.some(path=>path.includes('/sprites/'));
  const zooms=[];
  for(let i=0;i<3;i++){
    const before=await canvas.getAttribute('data-map-frame');
    await page.getByRole('button',{name:'Zoom in',exact:true}).click();
    await page.waitForFunction(previous=>{
      const node=document.querySelector('.map-canvas');
      return node?.dataset.mapIdle==='true'&&node?.dataset.mapFrame!==previous;
    },before,{timeout:5000});
    zooms.push(Number(await canvas.getAttribute('data-map-settle-ms')));
  }
  report.zoomSettleMs=zooms;
  await canvas.screenshot({path:output+'/regional-map.png'});
  report.keyboardPan=await checkKeyboardPan(page);
  await page.getByRole('button',{name:'Retry map',exact:true}).click();
  await page.getByText(`${packageName} detail ready offline.`,{exact:true}).waitFor({timeout:15000});
  report.retryPassed=true;
  await page.reload({waitUntil:'domcontentloaded'});
  await page.getByRole('button',{name:'Explore maps',exact:true}).click();
  await page.locator('[data-map-ready="true"]').waitFor({timeout:15000});
  const reloadedItem=page.locator('.region-package').filter({has:page.getByRole('heading',{name:packageName,exact:true})});
  regionalBegin=Date.now();
  await reloadedItem.getByRole('button',{name:'Use as detailed layer',exact:true}).click();
  await page.getByText(`${packageName} detail ready offline.`,{exact:true}).waitFor({timeout:15000});
  report.regionalReloadRenderMs=Date.now()-regionalBegin;
  report.externalRequests=externalRequests;
  report.pageErrors=pageErrors;
  report.failedRequests=requestFailures;
  report.apiResponses=responses;
  await sampleMemory();
  report.peakBrowserRssKiB=peakBrowserRssKiB;
  report.systemSamples=systemSamples;
  const swapBytes=value=>{const match=value.match(/used\s*=\s*([\d.]+)([KMG])/i);return match?Number(match[1])*({K:1024,M:1048576,G:1073741824}[match[2].toUpperCase()]):null;};
  report.swapGrowthBytes=swapBytes(systemSamples.at(-1).swap)-swapBytes(initialSwapValue);
  report.automatedPassed=report.coldStartThroughReadyMs<=report.budgets.coldStartThroughReadyMs&&
    report.overviewFirstRenderMs<=report.budgets.overviewFirstRenderMs&&
    report.regionalFirstRenderMs<=report.budgets.regionalFirstRenderMs&&
    report.regionalReloadRenderMs<=report.budgets.regionalReloadRenderMs&&
    Math.max(...zooms)<=report.budgets.warmZoomSettleMs&&
    report.peakBrowserRssKiB<=report.budgets.browserRssKiB&&
    report.swapGrowthBytes!==null&&report.swapGrowthBytes<=report.budgets.swapGrowthBytes&&
    report.regionalRequests>0&&report.regionalRangeResponses>0&&report.attributionVisible&&
    report.localFontsRequested&&report.localSpritesRequested&&
    report.keyboardPan&&report.retryPassed&&!externalRequests.length&&!pageErrors.length&&
    !requestFailures.length&&responses.every(response=>[200,206,304].includes(response.status));
  report.passed=report.automatedPassed;
}catch(error){
  report.error=String(error);report.passed=false;
  report.externalRequests=externalRequests;report.pageErrors=pageErrors;
  report.failedRequests=requestFailures;report.apiResponses=responses;
  try{report.panelText=await page.locator('.maps-panel').innerText({timeout:1000});}catch{}
}finally{
  clearInterval(sampler);await browser.close();
}
fs.writeFileSync(output+'/browser.json',JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({passed:report.passed,coldStartThroughReadyMs:report.coldStartThroughReadyMs,
  regionalFirstRenderMs:report.regionalFirstRenderMs,regionalReloadRenderMs:report.regionalReloadRenderMs,
  peakBrowserRssKiB:report.peakBrowserRssKiB,swapGrowthBytes:report.swapGrowthBytes,
  externalRequests:report.externalRequests?.length,error:report.error},null,2));
if(!report.passed)process.exitCode=1;

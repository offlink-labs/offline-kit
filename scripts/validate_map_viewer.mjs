// Run against a disposable MAP-01 server. No production content is modified.
import fs from 'node:fs';
import {execFileSync} from 'node:child_process';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const origin=process.env.MAP_TEST_ORIGIN || 'http://127.0.0.1:8767';
if(new URL(origin).hostname!=='127.0.0.1')throw new Error('Loopback test server required');
const output=process.env.MAP_TEST_OUTPUT || '/tmp/map01-browser-evidence';fs.mkdirSync(output,{recursive:true});
const runLabel=process.env.MAP_TEST_LABEL || 'unspecified';
const hardware=process.env.MAP_TEST_HARDWARE || 'unspecified';
const networkMode=process.env.MAP_TEST_NETWORK || 'not_recorded';
const coldStartMs=process.env.MAP_TEST_COLD_START_MS?Number(process.env.MAP_TEST_COLD_START_MS):null;
const serverStartedAtMs=process.env.MAP_TEST_SERVER_STARTED_AT_MS?Number(process.env.MAP_TEST_SERVER_STARTED_AT_MS):null;
const manualChecksPath=process.env.MAP_TEST_MANUAL_CHECKS;
if(runLabel==='m1-acceptance'&&(!/Apple M1/.test(hardware)||networkMode!=='wifi-disabled'))throw new Error('M1 acceptance requires MAP_TEST_HARDWARE="Apple M1 / 8 GiB" and MAP_TEST_NETWORK=wifi-disabled');
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
const cdp=await browser.newBrowserCDPSession();
let peakRssKiB=0;let peakSystemMemory={};
const systemSamples=[];
const cpuStart=(await cdp.send('SystemInfo.getProcessInfo')).processInfo.reduce((sum,p)=>sum+p.cpuTime,0);
function systemMemory(){const vm=execFileSync('vm_stat',[],{encoding:'utf8'});const pageSize=Number(vm.match(/page size of (\d+) bytes/)?.[1]||0);const pages=Object.fromEntries([...vm.matchAll(/^Pages (free|active|inactive|speculative|throttled|wired down|occupied by compressor):\s+(\d+)\.?/gm)].map(m=>[m[1],Number(m[2])]));const swap=execFileSync('sysctl',['-n','vm.swapusage'],{encoding:'utf8'}).trim();const pressure=execFileSync('memory_pressure',['-Q'],{encoding:'utf8'}).trim();const pressureLevel=Number(execFileSync('sysctl',['-n','kern.memorystatus_vm_pressure_level'],{encoding:'utf8'}).trim());const sample={at:new Date().toISOString(),pages,pageSize,swap,pressure,pressureLevel};systemSamples.push(sample);const score=(pages.active||0)+(pages.wired||0)+(pages['wired down']||0)+(pages['occupied by compressor']||0);if(!peakSystemMemory.score||score>peakSystemMemory.score)peakSystemMemory={score,...sample};return sample;}
async function memory(){const {processInfo}=await cdp.send('SystemInfo.getProcessInfo');const pids=processInfo.map(p=>p.id);const values=execFileSync('ps',['-o','rss=','-p',pids.join(',')],{encoding:'utf8'}).trim().split(/\s+/).map(Number);peakRssKiB=Math.max(peakRssKiB,values.reduce((a,b)=>a+b,0));systemMemory();}
const context=await browser.newContext({viewport:{width:1440,height:1000}});
const external=[],errors=[],mapResponses=[],failures=[];
await context.route('**/*',route=>{const u=new URL(route.request().url());if(u.origin!==origin){external.push(u.href);return route.abort();}return route.continue();});
const page=await context.newPage();page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});page.on('pageerror',e=>errors.push(String(e)));page.on('requestfailed',r=>{if(r.url().includes('/api/maps/')||r.url().includes('worker'))failures.push({url:r.url(),reason:r.failure()});});page.on('response',r=>{if(r.url().includes('/api/maps/'))mapResponses.push({path:new URL(r.url()).pathname,status:r.status()});});
const sample=setInterval(()=>memory().catch(()=>{}),1000);
const report={runLabel,hardware,networkMode,browser:browser.version(),network:'Browser route blocks every non-loopback origin, including worker requests; record physical network state separately',budgets:{coldStartMs:30000,firstRenderMs:5000,warmSettleMs:1000,reloadRenderMs:5000,browserRssKiB:1048576,packageBytes:100000000,swapGrowthBytes:536870912},coldStartMs,systemSamples};
try{
 systemMemory();
 await page.goto(origin);
 let start=Date.now();await page.getByRole('button',{name:'Explore maps',exact:true}).click();
 await page.locator('[data-map-ready="true"]').waitFor({timeout:15000});
 report.firstRenderMs=Date.now()-start;
 if(Number.isFinite(serverStartedAtMs))report.coldStartMs=Math.round(Date.now()-serverStartedAtMs);
 const canvas=page.locator('.map-canvas');const settles=[];
 for(let i=0;i<3;i++){
  const previous=await canvas.getAttribute('data-map-frame');
  await page.getByRole('button',{name:'Zoom in',exact:true}).click();
  await page.waitForFunction(previous=>{const e=document.querySelector('.map-canvas');return e?.getAttribute('data-map-idle')==='true'&&e?.getAttribute('data-map-frame')!==previous;},previous);
  settles.push(Number(await canvas.getAttribute('data-map-settle-ms')));
 }
 report.zoomSettleMs=settles;
 await page.locator('canvas').focus();const before=await canvas.getAttribute('data-map-frame');await page.keyboard.press('ArrowRight');
 await page.waitForFunction(previous=>document.querySelector('.map-canvas')?.getAttribute('data-map-frame')!==previous,before);
 report.keyboardPan=true;
 await page.getByRole('button',{name:'Retry map',exact:true}).click();await page.locator('[data-map-ready="true"]').waitFor();
 await page.locator('.maps-panel').screenshot({path:output+'/desktop.png'});
 await page.setViewportSize({width:320,height:850});await page.waitForTimeout(350);
 report.narrowOverflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
 await page.locator('.maps-panel').screenshot({path:output+'/narrow.png'});
 await page.setViewportSize({width:1440,height:1000});
 await page.reload();start=Date.now();await page.getByRole('button',{name:'Explore maps',exact:true}).click();await page.locator('[data-map-ready="true"]').waitFor();report.reloadRenderMs=Date.now()-start;
 report.packageBytes=(await (await page.request.get(origin+'/api/maps/status')).json()).bytes;
 report.externalRequests=external;report.pageErrors=errors;report.failedMapRequests=failures;report.mapResponses=mapResponses;
 await memory();report.peakBrowserRssKiB=peakRssKiB;report.browserCpuSeconds=(await cdp.send('SystemInfo.getProcessInfo')).processInfo.reduce((sum,p)=>sum+p.cpuTime,0)-cpuStart;report.peakSystemMemory=peakSystemMemory;report.finalSystemMemory=systemMemory();
 report.initialSystemMemory=systemSamples[0]||null;
 report.peakPressureLevelSample=systemSamples.reduce((peak,s)=>!peak||s.pressureLevel>peak.pressureLevel?s:peak,null);
 const swapBytes=s=>{const m=s?.match(/used\s*=\s*([\d.]+)([KMG])/i);return m?Number(m[1])*({K:1024,M:1048576,G:1073741824}[m[2].toUpperCase()]):null;};
 report.swapGrowthBytes=swapBytes(report.finalSystemMemory.swap)-swapBytes(report.systemSamples[0].swap);
 report.memoryPressurePercent=Number(report.finalSystemMemory.pressure.match(/System-wide memory free percentage:\s*(\d+)/)?.[1]??NaN);
 report.manualChecks=manualChecksPath?JSON.parse(fs.readFileSync(manualChecksPath,'utf8')):null;
 report.automatedPassed=report.firstRenderMs<=5000&&Math.max(...settles)<=1000&&report.reloadRenderMs<=5000&&peakRssKiB<=1048576&&report.packageBytes<=100000000&&report.swapGrowthBytes!==null&&report.swapGrowthBytes<=report.budgets.swapGrowthBytes&&!external.length&&!errors.length&&!failures.length&&!report.narrowOverflow&&mapResponses.every(r=>[200,206,304].includes(r.status));
 report.m1AcceptancePassed=runLabel==='m1-acceptance'&&/Apple M1/.test(hardware)&&networkMode==='wifi-disabled'&&coldStartMs!==null&&coldStartMs<=report.budgets.coldStartMs&&report.automatedPassed&&report.manualChecks?.passed===true;
 report.passed=runLabel==='m1-acceptance'?report.m1AcceptancePassed:report.automatedPassed;
} catch(error){report.error=String(error);report.passed=false;report.externalRequests=external;report.pageErrors=errors;report.failedMapRequests=failures;report.mapResponses=mapResponses;report.panelText=await page.locator('.maps-panel').innerText();}finally{clearInterval(sample);await browser.close();}
fs.writeFileSync(output+'/browser.json',JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({...report,mapResponses:report.mapResponses?.length},null,2));if(!report.passed)process.exitCode=1;

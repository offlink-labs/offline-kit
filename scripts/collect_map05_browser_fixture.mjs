// Read-only MAP-05 browser evidence. Requires a separately started loopback app.
import fs from 'node:fs';

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const origin=process.env.MAP05_TEST_ORIGIN||'http://127.0.0.1:8769';
const output=process.env.MAP05_TEST_OUTPUT;
if(!output||fs.existsSync(output))throw new Error('MAP05_TEST_OUTPUT must be a new JSON file');
const parsed=new URL(origin);
if(parsed.protocol!=='http:'||parsed.hostname!=='127.0.0.1'||parsed.pathname!=='/')
  throw new Error('MAP05_TEST_ORIGIN must be a 127.0.0.1 HTTP origin');
const externalRequests=[],failedRequests=[],apiResponses=[],pageErrors=[];
const report={kind:'MAP-05 browser evidence',at:new Date().toISOString(),origin,
  networkPolicy:'Non-loopback browser requests blocked and counted',
  dnsAttemptsVerified:false,physicalNetworkIsolationVerified:false,
  keyboardSearches:[],externalRequests,failedRequests,apiResponses,pageErrors};
let browser,page;
try{
  browser=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:['--enable-unsafe-swiftshader']});
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  await context.route('**/*',route=>{
    const url=new URL(route.request().url());
    if(url.origin!==origin){externalRequests.push(url.origin);return route.abort();}
    return route.continue();
  });
  page=await context.newPage();
  page.on('pageerror',error=>pageErrors.push(String(error)));
  page.on('requestfailed',request=>{
    const url=new URL(request.url());
    if(url.origin===origin)failedRequests.push({path:url.pathname,failure:request.failure()});
  });
  page.on('response',response=>{
    const url=new URL(response.url());
    if(url.origin===origin&&url.pathname.startsWith('/api/maps/search'))
      apiResponses.push({path:url.pathname,status:response.status()});
  });
  await page.goto(origin,{waitUntil:'domcontentloaded',timeout:20000});
  await page.getByRole('button',{name:'Explore maps',exact:true}).click();
  await page.locator('.map-search').waitFor({state:'visible'});
  await page.locator('.map-canvas').scrollIntoViewIfNeeded();
  await page.locator('.map-canvas canvas').first().waitFor({timeout:20000});
  report.overviewReportedReady=false;
  await page.locator('[data-map-ready="true"]').waitFor({timeout:30000});
  report.overviewReportedReady=true;
  for(const [scope,query,expected] of [
    ['global','Portugal','Portugal'],
    ['atlanta-demo','Example Garden','Example Garden'],
  ]){
    const entry={scope,query,passed:false};report.keyboardSearches.push(entry);
    await page.locator('#map-search-scope').selectOption(scope);
    const input=page.locator('#map-place-query');
    await input.fill(query);await input.press('Enter');
    const result=page.getByRole('list',{name:'Local place results'}).getByRole('button').first();
    await result.waitFor({state:'visible',timeout:10000});
    entry.firstResult=await result.innerText();
    await result.focus();await page.keyboard.press('Enter');
    await page.getByRole('status').filter({hasText:'Map centered on'}).waitFor({timeout:10000});
    entry.passed=entry.firstResult.includes(expected);
  }
  const archive=origin+'/api/maps/assets/world.pmtiles';
  let injectedFailures=0;
  await page.route(archive,route=>{
    injectedFailures++;
    return route.fulfill({status:503,body:'Simulated unavailable overview'});
  });
  const retry=page.getByRole('button',{name:'Retry map',exact:true});
  await retry.click();
  await page.locator('[data-map-ready="false"]').filter({hasText:'Map could not load completely'}).waitFor();
  await page.unroute(archive);
  await retry.click();
  await page.locator('[data-map-ready="true"]').waitFor({timeout:30000});
  report.simulatedArchiveFailure={injectedFailures,recoveredOnRetry:true};
  report.searchRequestFailures=failedRequests.filter(item=>item.path.startsWith('/api/maps/search'));
  report.browserChecksPassed=injectedFailures>0&&report.overviewReportedReady&&report.keyboardSearches.every(item=>item.passed)&&
    externalRequests.length===0&&report.searchRequestFailures.length===0&&pageErrors.length===0&&
    apiResponses.some(item=>item.path==='/api/maps/search'&&item.status===200)&&
    apiResponses.some(item=>item.path==='/api/maps/search/regions/atlanta-demo'&&item.status===200);
}catch(error){
  report.error=String(error);report.mapStatus=await page?.locator('[data-map-ready]').textContent({timeout:1000}).catch(()=>null);report.browserChecksPassed=false;
  try{report.searchPanelText=await page?.locator('.map-search').innerText({timeout:1000});}catch{}
}
finally{if(browser)await browser.close();}
fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify({browserChecksPassed:report.browserChecksPassed,externalRequests:externalRequests.length,
  keyboardSearches:report.keyboardSearches,error:report.error}));
if(!report.browserChecksPassed)process.exitCode=1;

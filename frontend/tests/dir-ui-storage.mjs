import {primary} from './dir-ui-primary.mjs';
// Run after a production build. Only built assets and synthetic API responses are accessible.
import assert from 'node:assert/strict';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {isAbsolute, join} from 'node:path';
import {preview} from 'vite';

const fixtures = JSON.parse(await readFile(new URL('../../tests/fixtures/dir-ui-observations.json', import.meta.url)));
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const output = process.env.STORAGE_CAPTURES;
if (output) {
  assert.ok(isAbsolute(output),'Supply a fresh absolute capture directory');
  await mkdir(output);
}
const server = await preview({preview:{host:'127.0.0.1', port:0}});
const entry = new URL(server.resolvedUrls.local[0]);
let browser;
try {
  browser = await chromium.launch({executablePath:process.env.CHROME_PATH});
  for (const [width, height] of [[1440,900],[390,844]]) {
    const page = await browser.newPage({viewport:{width,height}, reducedMotion:'reduce',
      serviceWorkers:'block', locale:'en-US', timezoneId:'UTC'});
    page.setDefaultTimeout(5000);
    const violations = [], writes = [];
    const settings = {auto_save:true, retention_days:90, display_name:null};
    // Disagree intentionally. None of the storage surfaces should use the legacy figures.
    const legacy = {free_bytes:19000000000, total_bytes:45000000000};
    const responses = {
      '/api/discover':{libraries:[],version:null,expires:null,compatible:0,unavailable:0},
      '/api/packs':{packs:[]},'/api/library/packs':{packs:[],documents:[],total:0,next_offset:null},
      '/api/maps/downloads/jobs':{jobs:[]},'/api/maps/regions/jobs':{jobs:[]},
      '/api/health':{status:'ready',model:'Fixture',model_available:false,...legacy},
      '/api/settings':settings,
      '/api/runtime':{model:'Test model',models:['Test model','Other model'],model_available:false,
        service_available:false,storage:legacy,catalog_status:'missing'},
      '/api/home':{settings,ready:[],recent:[]}, '/api/onboarding':{enabled:false},
      '/api/music/playback':{playback:null}, '/api/music/favorites':{items:[]}, '/api/music/history':{history_revision:1},
      '/api/session':{csrf_token:'fixture',workspace_size:1}
    };
    let delayed, pendingSession, delayedSize;
    let scans=0, sizeState='populated';
    let verifyCount = 0, state = 'ready';
    page.on('pageerror', error => violations.push(error.message));
    await page.route('**/*', route => {
      const request = route.request();
      const {origin,pathname,search} = new URL(request.url());
      if (origin === entry.origin && request.method() === 'GET') {
        if (pathname === '/' || pathname.startsWith('/assets/')) return route.continue();
        if (pathname==='/api/health' && state==='ended') return route.fulfill({status:503,json:{}});
        if (pathname==='/api/session' && state==='no-size') return route.fulfill({json:{csrf_token:'fixture'}});
        if (pathname==='/api/session' && state==='hold-save') {
          pendingSession=route;
          return;
        }
        if (Object.hasOwn(responses,pathname)) return route.fulfill({json:responses[pathname]});
        if (!search && ['/api/workspace/status','/api/workspace/verify'].includes(pathname)) {
          const scope = pathname.split('/').at(-1);
          if (scope === 'verify') verifyCount++;
          if (scope === 'verify' && state === 'delayed') {
            delayed = route;
            return;
          }
          if (state === 'failure') return route.fulfill({status:503,json:{code:'workspace_check_unavailable'}});
          if (state === 'unsupported') return route.fulfill({status:404,json:{}});
          return route.fulfill({json:{...fixtures[state==='no-size'?'ready':state],scope}});
        }
      }
      if (origin===entry.origin && pathname==='/api/workspace/size' && !search &&
          request.method()==='POST' && request.headers()['x-csrf-token']==='fixture' && !request.postData()) {
        scans++;
        if (sizeState==='delayed') {delayedSize=route;return;}
        const reading=fixtures[sizeState];
        const frames=[{request_id:reading.request_id,entries:0},{request_id:reading.request_id,entries:128},reading];
        return route.fulfill({contentType:'application/x-ndjson',body:frames.map(v=>JSON.stringify(v)+'\n').join('')});
      }
      if (origin === entry.origin && request.method() === 'PUT' && pathname === '/api/settings' &&
          request.headers()['x-csrf-token'] === 'fixture') {
        writes.push(request.postDataJSON());
        return route.fulfill({json:Object.assign(settings,writes.at(-1))});
      }
      violations.push(request.method()+' '+pathname);
      return route.abort();
    });
    const button = name => page.getByRole('button',{name,exact:true});
    const nav = page.locator('#main-navigation');
    const main = page.locator('main');
    const focus = id => page.waitForFunction(id => document.activeElement?.id === id, id);
    const enter = id => page.locator('#'+id).press('Enter');
    const back = button('Back to Settings');
    const verify = button('Verify workspace');
    const verifyFocused = async () => assert.ok(await verify.evaluate(el =>
      el === document.activeElement && el.matches(':focus-visible')), 'Verify must retain keyboard focus');
    const capture = async name => {
      if (!output) return;
      await page.locator('.brand-icon').evaluate(image=>image.decode());
      await page.evaluate(() => document.fonts.ready);
      const image = await page.screenshot({fullPage:true,animations:'disabled'});
      await writeFile(join(output,name+'-'+width+'.png'),image,{flag:'wx'});
    };
    const checkLayout = async () => {
      assert.deepEqual(violations,[]);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Overflow at '+width);
      assert.doesNotMatch(await main.innerText(), /[a-f0-9]{32}|\/Volumes\/|\/Users\//);
    };
    async function goSettings() {
      if (!await nav.isVisible()) await button('Menu').click();
      await nav.getByRole('button',{name:'Settings'}).click();
      await page.locator('#settings-storage').waitFor();
    }
    async function detail() {
      await focus('storage-heading');
      assert.equal(new URL(page.url()).hash,'#settings/storage');
      assert.equal(await nav.locator('[aria-current="page"]').textContent(),'Settings');
      assert.equal(await page.locator('#workspace-status').isVisible(),false);
      assert.equal(await main.getByRole('progressbar').count(),0);
      if (state==='unsupported') assert.equal(await button('Calculate').count(),0);
      assert.equal(await button('Open in Finder').count(),0);
      await checkLayout();
    }
    async function freshDetail(next) {
      state=next;
      await page.goto('about:blank');
      await page.goto(entry.href+'#settings/storage');
      await focus('storage-heading');
    }
    for (const [example,pattern] of Object.entries({
      disconnected:/Connect your workspace drive/,unselected:/Connect your workspace drive/,
      catalog_missing:/Catalog unavailable/,catalog_unsafe:/cannot be opened safely/,
      access_denied:/Access denied/,interrupted_activation:/recovery required/,
      capacity_unknown:/capacity unavailable/,failure:/Check the local service/,
      low_space:/Storage is low/,interrupted_download:/download is incomplete/,stale_plan:/Review the download plan/
    })) {
      await freshDetail(example);
      await main.getByRole('status').filter({hasText:pattern}).first().waitFor();
      const reading=fixtures[example];
      assert.equal(await main.getByRole('meter').count(),Number(Boolean(reading?.capacity)),example);
      assert.equal(await button('Review downloads').count(),Number(['low_space','interrupted_download','stale_plan'].includes(example)));
      assert.doesNotMatch(await main.innerText(),/No issues found/);
      await checkLayout();
      if (['disconnected','catalog_missing','interrupted_download'].includes(example)) await capture(example);
      if (['disconnected','unselected'].includes(example)) {
        state='ready';
        await button('Retry').press('Enter');
        await main.getByRole('meter').waitFor();
        assert.doesNotMatch(await main.innerText(),pattern);
      }
      if(example==='interrupted_download'){
        await button('Review downloads').press('Enter');
        await main.getByRole('heading',{name:'Download',exact:true}).waitFor();
        await main.getByText('No registered packs yet').waitFor();
        await checkLayout();
      }
    }
    state='ready';
    await page.goto('about:blank');
    await page.goto(entry.href);
    // Wait for the local shell before simulating loss of internet connectivity.
    await page.locator('.brand-icon').evaluate(image=>image.decode());
    await page.context().setOffline(true);
    await main.getByText('Internet · Offline').waitFor();
    await main.getByText(/Model unavailable/).waitFor();
    await main.locator('.drive-card').getByText(/282/).first().waitFor();
    await page.context().setOffline(false);
    await goSettings();
    for(const [from,to] of [['Light','Dark'],['Dark','High contrast'],['High contrast','Light']]){
      await button('Theme: '+from).click();
      await page.getByRole('option',{name:to,exact:true}).click();
      await button('Theme: '+to).waitFor();
      for(const label of ['Save name','Change memory','View storage'])await primary(button(label));
      await enter('settings-storage');
      await detail();
      await primary(verify);
      await page.keyboard.press('Tab');
      assert.ok(await verify.evaluate(el=>el.matches(':focus-visible') && getComputedStyle(el).outlineStyle!=='none'));
      const tree=await main.ariaSnapshot();
      assert.match(tree,/heading "Storage & Workspace" .*level=1/);
      assert.match(tree,/meter "Storage used"/);
      assert.match(tree,/button "Verify workspace"/);
      await capture('verify-'+to.toLowerCase().replace(' ','-'));
      // Browser zoom reduces the available layout viewport. Exercise the same reflow at half width.
      await page.setViewportSize({width:width/2,height:height/2});
      await checkLayout();
      await page.setViewportSize({width,height});
      await page.emulateMedia({forcedColors:'active'});
      assert.equal(await verify.evaluate(el=>getComputedStyle(el).forcedColorAdjust),'auto');
      await checkLayout();
      await page.emulateMedia({forcedColors:'none'});
      await back.press('Enter');
      await focus('settings-storage');
    }
    await button('Text size: 100%').click();
    await page.getByRole('option',{name:'200%',exact:true}).click();
    await button('Text size: 200%').waitFor();
    await enter('settings-storage');
    await detail();
    await checkLayout();
    await capture('text-200');
    await back.press('Enter');
    await button('Reset appearance').click();
    await button('Text size: 100%').waitFor();
    await page.goto('about:blank');
    await page.goto(entry.href);
    await page.locator('.drive-card').getByText(/282/).first().waitFor();
    // The earlier Books branch still has a seventh destination. Never add a storage tab.
    const destinations = ['Home','Chat','Search','Library','Download','Settings'];
    if (process.env.DIR_UI_BOOKS_BASELINE==='1') destinations.splice(4,0,'Books');
    assert.deepEqual(await nav.locator('button span').allTextContents(),destinations);
    await checkLayout();
    await capture('home');
    await enter('home-storage');
    await detail();
    const calc=button('Calculate');
    await calc.waitFor();
    assert.equal(scans,0);
    await capture('detail');
    const breakdown=page.locator('.storage-breakdown');
    for (const [example,expected] of [['populated','273 GB allocated'],['empty','0 B allocated'],
        ['partial','270 GB allocated'],['logical_only','logical size']]) {
      sizeState=example;
      await calc.click();
      await breakdown.getByText(expected,{exact:false}).first().waitFor();
      if(example==='partial')await breakdown.getByText('Unchecked',{exact:true}).waitFor();
      await checkLayout();
      await capture('size-'+example);
    }
    sizeState='delayed';
    const pendingSize=page.waitForRequest('**/api/workspace/size');
    await calc.click();
    await pendingSize;
    await breakdown.getByText(/Calculating/).waitFor();
    await capture('size-running');
    await button('Cancel').click();
    await breakdown.getByText('Calculation cancelled.').waitFor();
    await delayedSize.fulfill({contentType:'application/x-ndjson',body:'{"error":"invalidated"}\n'});
    await breakdown.getByText(/Previous estimate/).waitFor();
    assert.equal(scans,5);
    await capture('size-cancelled');
    await page.goBack();
    await focus('home-storage');
    await page.goForward();
    await detail();
    await back.click();
    await focus('view-title');
    if (!await page.locator('#drive-trigger').isVisible()) await button('Menu').click();
    await enter('drive-trigger');
    await page.locator('#workspace-status').getByText(/282/).first().waitFor();
    assert.match(await page.locator('#workspace-status').innerText(),/Last successful check.*2026/);
    await capture('drive');
    await page.keyboard.press('Escape');
    await focus('drive-trigger');
    await enter('drive-trigger');
    await enter('drive-storage');
    await detail();
    await page.goBack();
    await focus('drive-trigger');
    await goSettings();
    await page.locator('.storage-summary').getByText(/282/).first().waitFor();
    await capture('settings');
    await page.getByText('View diagnostics',{exact:true}).click();
    assert.ok(await page.locator('details[open]').count());
    await checkLayout();
    const refreshed = page.waitForResponse('**/api/runtime');
    await button('Refresh local status').click();
    await refreshed;
    for (const [name,choice] of [['Theme: Light','High contrast'],['Motion: Follow system','Reduce motion'],['Text size: 100%','125%']]) {
      await button(name).click();
      await page.getByRole('option',{name:choice,exact:true}).click();
    }
    await enter('settings-storage');
    await detail();
    await back.click();
    await focus('settings-storage');
    await button('Theme: High contrast').waitFor();
    await button('Reset appearance').click();
    await button('Theme: Light').waitFor();
    await page.locator('#display-name').fill('Draft');
    await page.locator('#retention').fill('45');
    await page.locator('#settings-storage').focus();
    const scroll = await page.evaluate(() => window.scrollY);
    await enter('settings-storage');
    await detail();
    assert.equal(verifyCount,0);
    await page.goBack();
    await focus('settings-storage');
    assert.ok(Math.abs(scroll - await page.evaluate(() => window.scrollY)) <= 2, 'Restore Settings scroll');
    await page.goForward();
    await detail();
    await verify.click();
    await main.getByText(/No issues found in checked locations/).first().waitFor();
    assert.equal(verifyCount,1);
    state = 'failure';
    await verify.press('Enter');
    await main.getByText(/Workspace check unavailable/).first().waitFor();
    await verifyFocused();
    assert.equal(verifyCount,2);
    assert.match(await main.innerText(),/stale/i);
    assert.doesNotMatch(await main.innerText(),/No issues found in checked locations/);
    state = 'ready';
    await page.keyboard.press('Enter');
    await main.getByText(/No issues found in checked locations/).first().waitFor();
    await verifyFocused();
    assert.equal(verifyCount,3);
    await back.click();
    await focus('settings-storage');
    assert.equal(await page.locator('#display-name').inputValue(),'Draft');
    assert.equal(await page.locator('#retention').inputValue(),'45');
    assert.deepEqual(writes,[]);
    state = 'delayed';
    await enter('settings-storage');
    await detail();
    const request = page.waitForRequest('**/api/workspace/verify');
    await verify.click();
    await request;
    await main.getByText('Checking workspace…').waitFor();
    await back.click();
    await focus('settings-storage');
    await delayed.fulfill({json:{...fixtures.workspace_changed,scope:'verify'}});
    state = 'ready';
    await enter('settings-storage');
    await detail();
    assert.match(await main.innerText(),/282/);
    assert.doesNotMatch(await main.innerText(),/Workspace changed/);
    await back.click();
    await focus('settings-storage');
    await button('Reset appearance').click();
    await page.getByText(/Appearance saved/).waitFor();
    for (const action of ['Change memory','Delete memory','Reset local settings','End browser session','Change model']) {
      if (action === 'Change model') await page.locator('#selected-model').selectOption('Other model');
      else await button(action).click();
      await page.getByRole('dialog').getByRole('button',{name:'Cancel'}).click();
    }
    assert.deepEqual(writes,[]);
    await button('Save name').click();
    await page.getByText('Display name saved.').waitFor();
    await page.locator('#auto-save').click();
    await page.getByText(/Auto-save disabled/).waitFor();
    assert.deepEqual(writes,[{display_name:'Draft'},{auto_save:false}]);
    await page.locator('#display-name').fill('Discard on replacement');
    await enter('settings-storage');
    await detail();
    await verify.click();
    await main.getByText('No issues found in checked locations.').waitFor();
    // Returning to a visible tab must recheck identity even after a successful verification.
    state = 'workspace_changed';
    await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
    await main.getByText(/reopen|changed|replacement/i).first().waitFor();
    assert.doesNotMatch(await main.innerText(),/282|Discard on replacement/);
    assert.equal(await main.getByRole('meter').count(),0);
    await back.click();
    await page.locator('#settings-storage').waitFor();
    assert.equal(await page.locator('input').evaluateAll(
      inputs => inputs.some(input => input.value === 'Discard on replacement')),false);
    await checkLayout();
    assert.equal(await page.locator('#display-name').count(),0);
    assert.equal(await button('Save name').count(),0);
    await main.getByText(/Reopen it to continue/).first().waitFor();
    state = 'unsupported';
    await page.addInitScript(() => {
      if (location.protocol === 'http:') sessionStorage.setItem('offlink.launcher.session','a'.repeat(43));
    });
    await page.goto('about:blank');
    await freshDetail('interrupted_download');
    await main.getByText(/download is incomplete/).waitFor();
    // Packaged sessions now have the signed chooser. Opening it must not
    // start an update or a job, and unsigned pack transfer stays unavailable.
    await button('Review downloads').press('Enter');
    await main.getByText('No verified packs available',{exact:true}).waitFor();
    await checkLayout();
    await freshDetail('unsupported');
    await detail();
    await main.getByText(/unsupported|unavailable|not available|not supported/i).first().waitFor();
    assert.equal(await verify.count(),0);
    state='ready';
    await button('Retry').press('Enter');
    await verify.waitFor();
    await main.getByRole('meter').waitFor();
    await freshDetail('no-size');
    await button('Retry storage check').waitFor();
    assert.equal(await calc.count(),0);
    const beforeProbe=scans;
    state='ready';
    await button('Retry storage check').press('Enter');
    await calc.waitFor();
    assert.equal(scans,beforeProbe);
    await goSettings();
    assert.equal(await button('End browser session').count(),0);
    await enter('settings-storage');
    await detail();
    await back.click();
    await focus('settings-storage');
    await checkLayout();
    // A new bearer in the same tab does not dispatch a storage event. A save
    // waiting on the old CSRF response must never use the replacement bearer.
    await page.locator('#display-name').fill('Do not carry over');
    state='hold-save';
    const sessionRequest=page.waitForRequest('**/api/session');
    await button('Save name').click();
    await sessionRequest;
    await page.evaluate(()=>sessionStorage.setItem('offlink.launcher.session','b'.repeat(43)));
    await pendingSession.fulfill({json:responses['/api/session']});
    await page.locator('#display-name').waitFor({state:'detached'});
    await main.getByRole('status').filter({hasText:'Workspace changed'}).first().waitFor();
    assert.deepEqual(writes,[{display_name:'Draft'},{auto_save:false}]);
    await checkLayout();
    state = 'ended';
    await page.goto('about:blank');
    await page.goto(entry.href+'#settings/storage');
    await main.getByText(/reopen/i).first().waitFor();
    assert.equal(await main.getByRole('meter').count(),0);
    assert.equal(await verify.count(),0);
    // Advance browser time with a real pending response. A late result must
    // never replace the timeout message or start another scan.
    await page.clock.install();
    await freshDetail('ready');
    await calc.waitFor();
    state='delayed';
    const slowVerify=page.waitForRequest('**/api/workspace/verify');
    await verify.press('Enter');
    await slowVerify;
    await main.getByText('Checking workspace…',{exact:true}).waitFor();
    const checking = button('Verifying workspace…');
    assert.ok(await checking.evaluate(el => el === document.activeElement && el.getAttribute('aria-disabled') === 'true'));
    const inFlight = verifyCount;
    await page.keyboard.press('Enter');
    await page.keyboard.press('Space');
    await page.clock.fastForward(15001);
    await main.getByText(/check timed out/i).waitFor();
    await verifyFocused();
    assert.equal(verifyCount,inFlight);
    await delayed.fulfill({json:{...fixtures.ready,scope:'verify'}});
    assert.doesNotMatch(await main.innerText(),/No issues found/);
    const retry = page.waitForRequest('**/api/workspace/verify');
    await page.keyboard.press('Enter');
    await retry;
    await checking.waitFor();
    await page.keyboard.press('Shift+Tab');
    assert.ok(await back.evaluate(el=>el===document.activeElement));
    await delayed.fulfill({json:{...fixtures.ready,scope:'verify'}});
    await main.getByText('No issues found in checked locations.').waitFor();
    assert.ok(await back.evaluate(el=>el===document.activeElement));
    state='ready';
    sizeState='delayed';
    const beforeTimeout=scans;
    const slowSize=page.waitForRequest('**/api/workspace/size');
    await calc.press('Enter');
    await slowSize;
    await page.clock.fastForward(35001);
    await breakdown.getByText(/Calculation timed out/).waitFor();
    await delayedSize.fulfill({contentType:'application/x-ndjson',body:'{"error":"invalidated"}\n'});
    await calc.waitFor();
    assert.equal(scans,beforeTimeout+1);
    sizeState='populated';
    await calc.press('Enter');
    await breakdown.getByText(/273 GB allocated/).waitFor();
    await checkLayout();
    await page.close();
    console.log('Storage navigation, session recovery and Settings controls passed at '+width+'px.');
  }
} finally {
  await browser?.close();
  await server.close();
}

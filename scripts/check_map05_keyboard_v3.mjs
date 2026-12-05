// Exercise a copied v2 installation through update, a fresh server, and rollback.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {startServer} from './map05_browser_server.mjs';

const [dataRoot, updateFile, output, target = 'm4-2026-11-11-v3'] = process.argv.slice(2);
if (!output) throw Error('Usage: node check_map05_keyboard_v3.mjs DATA_ROOT UPDATE_SQLITE NEW_REPORT [TARGET_EDITION]');
const repo = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const region = 'pt-lisbon-addresses';
const v2 = 'm4-2026-11-11-v2', v3 = 'm4-2026-11-11-v3';
const catalog = JSON.parse(await fs.readFile(path.join(repo, 'config/map-places.json')));
const base = catalog.packages.find(i => i.region === region && i.edition === v2);
const v4 = 'm4-2026-11-11-v4';
assert.ok([v3, v4].includes(target), 'Expected the Lisbon v3 or v4 edition');
const update = catalog.updates.find(i => i.region === region && i.edition === target);
const previous = catalog.updates.find(i => i.region === region && i.edition === v3);
const cases = [{query:'Largo da Boa Hora 15', id:region+':relation:1384328:address', name:'Largo da Boa Hora 15', match:'exact'}];
if (target === v4) cases.push(
  {query:'Seixal', id:region+':point:25619071', name:'Seixal', match:'exact'},
  {query:'Rossio', id:region+':way:1317749306:poi', name:'Praça Dom Pedro IV', match:'alias'},
  {query:'Oriente', id:region+':point:6297158592', name:'Lisboa - Oriente', match:'partial'}
);
const tmp = await fs.mkdtemp(path.join(os.tmpdir(), 'map05-keyboard-'));
const endpoint = '/api/maps/search/regions/' + region;
const report = {date: new Date().toISOString(), host: os.machine(), platform: os.release(),
  networkPolicy: 'Block requests outside the owned loopback origin and block service workers',
  confirmations: 'Playwright accepts native confirmation dialogs after checking their text',
  targetEdition:target, sourceHash: update.sha256, phases: [], externalAttempts: [], pageErrors: []};

async function tabTo(page, locator, phase, backwards = false) {
  await locator.waitFor({state:'visible',timeout:10000});
  for(let count=0; count<120; count++) {
    if(await locator.evaluate(el=>el===document.activeElement)) {
      phase.focus.push({tabs:count, ...(backwards ? {direction:'backward'} : {}), control:await locator.evaluate(el=>el.id||el.textContent.trim())});
      return;
    }
    await page.keyboard.press(backwards ? 'Shift+Tab' : 'Tab');
  }
  throw Error('Tab traversal failed to reach ' + locator);
}

let browser;
try {
  await fs.access(path.join(repo,'frontend/dist/index.html'));
  for (const [src,dst] of [
    ['maps/packages/global-overview','maps/packages/global-overview'],
    ['maps/packages/gazetteer','maps/packages/gazetteer'],[base.path,base.path]
  ]) await fs.cp(path.join(dataRoot,src),path.join(tmp,dst),{recursive:true});
  const imports = [[updateFile, update]];
  if (target === v4) imports.push([path.join(dataRoot, previous.path), previous]);
  for (const [file, item] of imports) {
    const dest = path.join(tmp,item.path.replace('/packages/','/imports/'));
    await fs.mkdir(path.dirname(dest),{recursive:true});
    await fs.copyFile(file,dest);
  }
  const {chromium} = await import(process.env.PLAYWRIGHT_MODULE||'playwright');
  browser = await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true});
  report.browser = browser.version();
  for (const action of ['update','rollback']) {
    const {origin,proc,done} = await startServer(repo, tmp);
    const phase = {action,serverPid:proc.pid,focus:[]};
    report.phases.push(phase);
    let context;
    try {
      context = await browser.newContext({serviceWorkers:'block'});
      await context.route('**/*', route=>{
        const url = new URL(route.request().url());
        if(url.origin===origin)return route.continue();
        report.externalAttempts.push(url.origin);return route.abort();
      });
      const page = await context.newPage();
      page.on('pageerror',err=>report.pageErrors.push(String(err)));
      await page.goto(origin);
      const button = name=>page.getByRole('button',{name,exact:true});
      await tabTo(page,button('Explore maps'),phase); await page.keyboard.press('Enter');
      await page.locator('[data-map-ready="true"]').waitFor({timeout:20000});
      const currentEdition = async()=> {
        const response = await fetch(origin+'/api/maps/search/regions');
        return (await response.json()).indexes.find(i=>i.region===region).edition;
      };
      phase.before = await currentEdition();
      assert.equal(phase.before,action==='update'?v2:target);
      const scope = page.getByLabel('Search scope');
      const mutate = async(candidate)=>{
        const label = action==='update'?'Review and update to '+candidate.edition:'Roll back to '+v2;
        await tabTo(page,button(label),phase);
        const changed = page.waitForResponse(r=>r.url()===origin+endpoint+'/'+action && r.request().method()==='POST');
        const dialogEvent = page.waitForEvent('dialog');
        const press = page.keyboard.press('Enter');
        const dialog = await dialogEvent;
        assert.equal(dialog.type(),'confirm');
        const expected = action==='update'?'Update ':'Roll back ';
        if (!dialog.message().startsWith(expected+region) || (action==='update'&&!dialog.message().includes(candidate.sha256))) {
          await dialog.dismiss(); throw Error('Unexpected confirmation');
        }
        await dialog.accept(); await press;
        assert.equal((await changed).status(),200);
        const next = action==='update'?'Roll back to '+v2:'Review and update to '+target;
        await button(next).waitFor({state:'visible'});
        await page.waitForFunction(()=>document.activeElement?.id==='map-search-scope', null, {timeout:3000});
        phase.after = await currentEdition();
        assert.equal(phase.after,action==='update'?candidate.edition:v2);
        phase.transitions.push(phase.after);
        phase.focus.push({tabs:0, control:'map-search-scope', after:action});
      };
      phase.transitions = [phase.before];
      if (action==='update') {
        if (target === v4) await mutate(previous);
        await mutate(update);
      } else await tabTo(page,scope,phase);
      await page.keyboard.type('Lisbon addresses');
      await page.waitForFunction(id=>document.querySelector('#map-search-scope')?.value===id, region, {timeout:3000});
      assert.equal(await scope.inputValue(),region);
      phase.selections = [];
      const input = page.getByLabel('Place name');
      for (const item of cases) {
        await tabTo(page,input,phase,phase.selections.length > 0);
        await page.keyboard.press('ControlOrMeta+a');
        await page.keyboard.type(item.query);
        assert.equal(await input.inputValue(),item.query);
        const searched = page.waitForResponse(r=>new URL(r.url()).pathname===endpoint);
        await page.keyboard.press('Enter');
        const response = await searched;
        assert.equal(response.status(), 200);
        const payload = await response.json();
        assert.equal(payload.edition,target);
        const first = payload.results[0];
        assert.equal(first.id,item.id);
        assert.equal(first.name,item.name);
        assert.equal(first.match,item.match);
        const result = page.getByRole('list',{name:'Local place results'}).getByRole('button').first();
        await tabTo(page,result,phase); await page.keyboard.press('Enter');
        const confirmation = page.getByRole('status').filter({hasText:'Map centered on '+item.name+'.'});
        await confirmation.waitFor({state:'visible'});
        phase.selections.push({query:item.query, id:first.id, name:first.name, match:first.match, status:await confirmation.innerText()});
        if (item.query === 'Seixal') {
          phase.seixalChoices = [];
          for (const [kind, id] of [['city','25619071'], ['neighbourhood','1113256115']]) {
            const row = payload.results.find(result=>result.id===region+':point:'+id);
            assert.equal(row.kind,kind);
            const name = 'Seixal, '+kind+', '+update.name;
            const choice = button(name);
            await tabTo(page,choice,phase);
            await page.keyboard.press('Enter');
            const coordinates = row.lat.toFixed(3)+', '+row.lon.toFixed(3);
            const centered = page.getByRole('status').filter({hasText:'Map centered on Seixal. Coordinates '+coordinates+'.'});
            await centered.waitFor({state:'visible'});
            phase.seixalChoices.push({id:row.id,accessibleName:name,status:await centered.innerText()});
          }
        }
      }
      if (target === v4) {
        await tabTo(page,input,phase,true);
        await page.keyboard.press('ControlOrMeta+a');
        await page.keyboard.press('Backspace');
        await page.keyboard.press('Enter');
        await page.getByText('Enter a place name or address.',{exact:true}).waitFor();
        const query = 'Rua Augusta 10';
        await page.keyboard.type(query);
        const searched = page.waitForResponse(r=>new URL(r.url()).pathname===endpoint);
        await page.keyboard.press('Enter');
        const response = await searched;
        assert.equal(response.status(),200);
        const payload = await response.json();
        assert.equal(payload.edition,target);
        assert.deepEqual(payload.results,[]);
        const expected = 'No results in '+update.name+' (edition '+target+').';
        const empty = page.getByText(expected,{exact:true});
        await empty.waitFor();
        assert.equal(await empty.getAttribute('role'),'status');
        phase.noResult = {query,status:await empty.innerText()};
      }
      if (target === v3) {
        const {id, status} = phase.selections[0];
        phase.selection = {id, status};
      }
      if(action==='rollback') await mutate();
    } finally { try {await context?.close();} finally {proc.kill('SIGTERM');await done;} }
  }
  assert.equal(report.externalAttempts.length,0); assert.equal(report.pageErrors.length,0);
  report.passed=true;
} catch(error) { report.error=String(error); report.passed=false; process.exitCode=1; }
finally {
  await browser?.close(); await fs.rm(tmp,{recursive:true,force:true});
  await fs.writeFile(output,JSON.stringify(report,null,2)+'\n',{flag:'wx'});
  console.log(JSON.stringify({passed:report.passed,error:report.error,output}));
}

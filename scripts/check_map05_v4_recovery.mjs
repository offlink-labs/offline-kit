// Delete or damage only the managed v4 copy created by the app in this temporary root.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {startServer} from './map05_browser_server.mjs';

const [dataRoot, v4File, output, mode] = process.argv.slice(2);
if (!output || (mode && mode !== '--catalog-status')) {
  throw Error('Usage: node check_map05_v4_recovery.mjs DATA_ROOT V4_SQLITE NEW_REPORT [--catalog-status]');
}
const repo = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const catalog = JSON.parse(await fs.readFile(path.join(repo, 'config/map-places.json')));
const region = 'pt-lisbon-addresses';
const endpoint = '/api/maps/search/regions/' + region;
const base = catalog.packages.find(item => item.region === region);
const update = catalog.updates.find(item => item.region === region && item.edition === 'm4-2026-11-11-v4');
const square = region + ':way:1317749306:poi';
const tmp = await fs.mkdtemp(path.join(os.tmpdir(), 'map05-v4-recovery-'));
const installed = path.join(tmp, update.path);
const staged = path.join(tmp, update.path.replace('/packages/', '/imports/'));
const report = {date: new Date().toISOString(), base: base.edition, baseSha256: base.sha256,
  update: update.edition, updateSha256: update.sha256, temporaryRoot: true,
  externalAttempts: [], pageErrors: [], scenarios: []};

async function digest(file) {
  return createHash('sha256').update(await fs.readFile(file)).digest('hex');
}

async function reviewUpdate(page) {
  const response = page.waitForResponse(r => new URL(r.url()).pathname === endpoint + '/update' && r.request().method() === 'POST');
  await page.getByRole('button', {name:'Review and update to '+update.edition, exact:true}).click();
  const dialog = page.getByRole('dialog', {name:'Update', exact:true});
  assert.ok((await dialog.locator('p').innerText()).includes(update.sha256));
  await dialog.getByRole('button', {name:'Update', exact:true}).click();
  assert.equal((await response).status(), 200);
  await page.getByRole('button', {name: 'Review and update to ' + update.edition, exact:true}).waitFor({state:'hidden'});
}

async function searchRossio(page, fallback, expectedRecovery = null) {
  await page.getByLabel('Search scope').selectOption(region);
  await page.getByLabel('Place name').fill('Rossio');
  const response = page.waitForResponse(r => new URL(r.url()).pathname === endpoint);
  await page.getByRole('button', {name:'Search offline', exact:true}).click();
  const found = await response;
  assert.equal(found.status(), 200);
  const {edition, recovery, results} = await found.json();
  assert.equal(edition, fallback ? base.edition : update.edition);
  assert.equal(recovery, expectedRecovery);
  assert.ok(results.length);
  const first = results[0];
  if (fallback) assert.ok(results.every(item => item.id !== square));
  else {
    assert.equal(first.id, square);
    assert.equal(first.name, 'Praça Dom Pedro IV');
    assert.equal(first.match, 'alias');
  }
  await page.getByRole('list', {name:'Local place results'}).getByRole('button').first().click();
  const selected = page.getByRole('status').filter({hasText:'Map centered on ' + first.name + '.'});
  await selected.waitFor();
  return {edition, recovery, firstId:first.id, name:first.name, match:first.match, selection:await selected.innerText()};
}

async function restartWithCatalog(fixture) {
  server.proc.kill('SIGTERM');
  await server.done;
  let regionalCatalog;
  if (fixture) {
    regionalCatalog = path.join(tmp, 'test-regional-catalog.json');
    await fs.writeFile(regionalCatalog, JSON.stringify(fixture));
  }
  server = await startServer(repo, tmp, {regionalCatalog});
}

async function regionStatus() {
  const response = await fetch(server.origin + '/api/maps/search/regions');
  assert.equal(response.status, 200);
  return (await response.json()).indexes.find(item => item.region === region);
}

async function rehearseCatalogStatus(openMaps) {
  // Only these two fields in local test catalogs are synthetic. The update goes
  // through the real browser dialog, pinned import and registry on every server.
  const oldDate = '2025-01-01';
  const staleCatalog = structuredClone(catalog);
  staleCatalog.packages.find(item => item.region === region).source_snapshot_date = oldDate;
  await restartWithCatalog(staleCatalog);
  const stale = {fault:'older published snapshot', injected:{edition:base.edition, source_snapshot_date:oldDate}};
  report.scenarios.push(stale);
  const row = page => page.locator('.map-search p').filter({hasText:base.edition}).filter({hasText:base.name});
  const stalePage = await openMaps();
  const old = await regionStatus();
  assert.equal(old.state, 'stale');
  assert.equal(old.edition, base.edition);
  assert.equal(old.latest_source_snapshot_date, update.source_snapshot_date);
  const notice = row(stalePage);
  await notice.waitFor();
  stale.notice = await notice.innerText();
  assert.ok(stale.notice.includes('stale') && stale.notice.includes(update.source_snapshot_date));
  stale.search = await searchRossio(stalePage, true);
  await reviewUpdate(stalePage);
  assert.equal((await regionStatus()).state, 'verified');
  stale.afterUpdate = await searchRossio(stalePage, false);
  await stalePage.close();

  const incompatibleCatalog = structuredClone(catalog);
  incompatibleCatalog.updates.find(item => item.edition === update.edition && item.region === region).schema_version = 99;
  await restartWithCatalog(incompatibleCatalog);
  const incompatible = {fault:'unsupported selected schema', injected:{edition:update.edition, schema_version:99}};
  report.scenarios.push(incompatible);
  const fallbackPage = await openMaps();
  const status = await regionStatus();
  assert.equal(status.recovery, 'incompatible_schema');
  assert.equal(status.edition, base.edition);
  assert.equal(status.selected_edition, update.edition);
  const warning = row(fallbackPage);
  await warning.waitFor();
  incompatible.notice = await warning.innerText();
  assert.match(incompatible.notice, /incompatible/i);
  assert.ok(incompatible.notice.includes(update.edition));
  incompatible.fallback = await searchRossio(fallbackPage, true, 'incompatible_schema');
  assert.equal(await fallbackPage.getByRole('button', {name:'Review and update to ' + update.edition, exact:true}).count(), 0);
  const refused = await fallbackPage.evaluate(async ({endpoint, edition, sha256}) => {
    const session = await fetch('/api/session', {cache:'no-store'});
    if (!session.ok) throw Error('Local write confirmation is unavailable');
    const {csrf_token} = await session.json();
    const response = await fetch(endpoint + '/update', {method:'POST', headers:{'Content-Type':'application/json','X-CSRF-Token':csrf_token},
      body:JSON.stringify({edition, sha256, consent:true})});
    return {status:response.status, detail:(await response.json()).detail};
  }, {endpoint, edition:update.edition, sha256:update.sha256});
  incompatible.blockedUpdate = refused;
  assert.equal(refused.status, 409);
  const rollback = fallbackPage.getByRole('button', {name:'Roll back to ' + base.edition, exact:true});
  const response = fallbackPage.waitForResponse(r => new URL(r.url()).pathname === endpoint + '/rollback');
  await rollback.click();
  const dialog = fallbackPage.getByRole('dialog', {name:'Roll back', exact:true});
  assert.ok((await dialog.locator('p').innerText()).startsWith('Roll back '+region));
  await dialog.getByRole('button', {name:'Roll back', exact:true}).click();
  assert.equal((await response).status(), 200);
  await rollback.waitFor({state:'hidden'});
  assert.equal((await regionStatus()).recovery, null);
  incompatible.afterRollback = await searchRossio(fallbackPage, true);
  await fallbackPage.close();

  const noFallbackCatalog = structuredClone(catalog);
  noFallbackCatalog.packages.find(item => item.region === region).schema_version = 99;
  await restartWithCatalog(noFallbackCatalog);
  const noFallback = {fault:'unsupported base without fallback', injected:{edition:base.edition, schema_version:99}};
  report.scenarios.push(noFallback);
  const blockedPage = await openMaps();
  const unavailable = await regionStatus();
  assert.equal(unavailable.state, 'incompatible');
  assert.equal(unavailable.edition, base.edition);
  const blockedRow = row(blockedPage);
  await blockedRow.waitFor();
  noFallback.notice = await blockedRow.innerText();
  assert.ok(noFallback.notice.includes('A compatible index is required for search.'));
  const option = blockedPage.locator('#map-search-scope option[value="' + region + '"]');
  noFallback.disabledSearchScope = await option.isDisabled();
  assert.ok(noFallback.disabledSearchScope);
  const blockedSearch = await fetch(server.origin + endpoint + '?q=Rossio');
  noFallback.searchStatus = blockedSearch.status;
  assert.equal(blockedSearch.status, 409);
  await reviewUpdate(blockedPage);
  noFallback.afterUpdate = await searchRossio(blockedPage, false);
  assert.equal(await blockedPage.getByRole('button', {name:'Roll back to ' + base.edition, exact:true}).count(), 0);
  assert.equal(await digest(installed), update.sha256);
  await blockedPage.close();

  // Start the real catalog once more and verify the persisted restored selection.
  await restartWithCatalog(null);
  const restoredPage = await openMaps();
  report.restoredCatalogSearch = await searchRossio(restoredPage, false);
  await restoredPage.close();
}

let browser, server;
try {
  for (const relative of ['maps/packages/global-overview', 'maps/packages/gazetteer', base.path]) {
    await fs.cp(path.join(dataRoot, relative), path.join(tmp, relative), {recursive:true, dereference:true});
  }
  await fs.mkdir(path.dirname(staged), {recursive:true});
  await fs.copyFile(v4File, staged);
  assert.equal(await digest(staged), update.sha256);
  server = await startServer(repo, tmp);
  const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
  browser = await chromium.launch({executablePath:process.env.CHROME_PATH, headless:true});
  report.browser = browser.version();
  const viewport = {width: Number(process.env.MAP05_VIEWPORT_WIDTH || 1280), height: 1000};
  report.viewport = viewport;
  const context = await browser.newContext({serviceWorkers:'block', viewport});
  await context.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === server.origin) return route.continue();
    report.externalAttempts.push(url.origin);
    return route.abort();
  });
  async function openMaps() {
    const page = await context.newPage();
    page.on('pageerror', error => report.pageErrors.push(String(error)));
    await page.goto(server.origin);
    await page.getByRole('button', {name:'Explore maps', exact:true}).click();
    await page.locator('[data-map-ready="true"]').waitFor();
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'Maps fits viewport');
    await page.locator('#map-search-scope').focus();
    await page.keyboard.press('Tab');
    assert(await page.evaluate(() => document.activeElement?.getClientRects().length > 0), 'Keyboard focus remains visible');
    return page;
  }
  if (mode === '--catalog-status') {
    await rehearseCatalogStatus(openMaps);
  } else {
    const initial = await openMaps();
    await reviewUpdate(initial);
    report.initialSearch = await searchRossio(initial, false);
    await initial.close();
    for (const fault of ['missing', 'same-size corruption']) {
      const entry = {fault};
      report.scenarios.push(entry);
      assert.equal(await digest(installed), update.sha256);
      if (fault === 'missing') {
        await fs.unlink(installed);
      } else {
        const copy = await fs.open(installed, 'r+');
        try {
          const byte = Buffer.alloc(1);
          assert.equal((await copy.read(byte, 0, 1, 0)).bytesRead, 1);
          byte[0] ^= 1;
          assert.equal((await copy.write(byte, 0, 1, 0)).bytesWritten, 1);
        } finally {await copy.close();}
        assert.equal((await fs.stat(installed)).size, update.bytes);
        entry.damagedSha256 = await digest(installed);
        assert.notEqual(entry.damagedSha256, update.sha256);
      }
      const page = await openMaps();
      const warning = page.locator('.map-search p').filter({hasText:'Recovered using previous edition'});
      await warning.waitFor();
      entry.visibleFallback = await warning.innerText();
      assert.ok(entry.visibleFallback.split('Recovered using previous edition')[0].includes(base.edition));
      entry.fallbackSearch = await searchRossio(page, true, 'updated_index_unavailable');
      await page.getByLabel('Place name').fill('NoSuchAddress12345');
      await page.getByRole('button', {name:'Search offline', exact:true}).click();
      const empty = page.getByText('No results in ' + base.name + ' (edition ' + base.edition + ').', {exact:true});
      await empty.waitFor();
      entry.fallbackEmptyResult = await empty.innerText();
      await reviewUpdate(page);
      await warning.waitFor({state:'hidden'});
      entry.restoredSearch = await searchRossio(page, false);
      entry.restoredSha256 = await digest(installed);
      assert.equal(entry.restoredSha256, update.sha256);
      await page.close();
    }
  }
  report.finalBaseSha256 = await digest(path.join(tmp, base.path));
  report.finalImportSha256 = await digest(staged);
  assert.equal(report.finalBaseSha256, base.sha256);
  assert.equal(report.finalImportSha256, update.sha256);
  assert.deepEqual(report.externalAttempts, []);
  assert.deepEqual(report.pageErrors, []);
  report.passed = true;
} catch (error) {
  report.error = String(error);
  report.passed = false;
  process.exitCode = 1;
} finally {
  await browser?.close();
  if (server) {server.proc.kill('SIGTERM'); await server.done;}
  await fs.rm(tmp, {recursive:true, force:true});
  await fs.writeFile(output, JSON.stringify(report, null, 2) + '\n', {flag:'wx'});
  console.log(JSON.stringify({passed:report.passed, error:report.error, output}));
}

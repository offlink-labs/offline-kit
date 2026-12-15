// Run from frontend after building the isolated screen-review entry.
// Only the synthetic fixture is served. Supply a new output directory.
import assert from 'node:assert/strict';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {isAbsolute, join} from 'node:path';
import {preview} from 'vite';

const fixtures = JSON.parse(await readFile(new URL('../../tests/fixtures/dir-ui-observations.json', import.meta.url), 'utf8'));
const output = process.argv[2];
assert.ok(output && isAbsolute(output), 'Supply a fresh absolute baseline directory');
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
await mkdir(output);
const server = await preview({mode: 'screen-review', preview: {host: '127.0.0.1', port: 0}});
const entry = new URL('screen-review.html', server.resolvedUrls.local[0]);
let browser;
try {
  browser = await chromium.launch({executablePath: process.env.CHROME_PATH});
  for (const [width, height] of [[1440, 900], [390, 844]]) {
    const page = await browser.newPage({viewport: {width, height}, reducedMotion: 'reduce',
      serviceWorkers: 'block', locale: 'en-US', timezoneId: 'UTC'});
    page.setDefaultTimeout(5000);
    const violations = [];
    page.on('pageerror', () => violations.push('page error'));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin === entry.origin && route.request().method() === 'GET' &&
          (url.pathname === entry.pathname || url.pathname.startsWith('/assets/'))) return route.continue();
      violations.push('unexpected request');
      return route.abort();
    });
    await page.goto(entry.href);
    // Remove only the review harness toolbar, keeping the production app intact.
    await page.addStyleTag({content: '.screen-review-controls { display:none !important }'});
    const button = name => page.getByRole('button', {name, exact: true});
    const nav = page.getByRole('navigation', {name: 'Main navigation'});
    async function openMenu() {
      if (!await nav.isVisible()) await button('Menu').click();
    }
    async function go(name) {
      await openMenu();
      await nav.getByRole('button', {name, exact: true}).click();
    }
    async function capture(name, ready) {
      await ready.waitFor();
      await page.mouse.move(0, 0);
      await page.evaluate(async () => {
        await document.fonts.ready;
        window.scrollTo({top: 0, behavior: 'instant'});
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      });
      assert.deepEqual(violations, [], name);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        name + ' has page overflow at ' + width);
      const image = await page.screenshot({fullPage: true, animations: 'disabled'});
      await writeFile(join(output, name + '-' + width + '.png'), image, {flag: 'wx'});
    }
    await capture('home', page.getByText('Field notes', {exact: true}).first());
    await openMenu();
    await button('Drive status').click();
    await capture('drive', page.locator('#workspace-status'));
    await page.keyboard.press('Escape');
    await go('Settings');
    await capture('settings', page.locator('.settings-storage'));
    await go('Library');
    await button('Card view').click();
    await capture('cards', page.locator('.library-card#catalog-item-1'));
    await button('Table view').click();
    await capture('table', page.locator('table #catalog-item-1'));
    await button('Card view').click();
    await page.locator('.library-card#catalog-item-1').click();
    await capture('details', page.locator('.catalog-detail .detail-heading'));
    await go('Download');
    const pack = page.locator('#download-pack-reference');
    await capture('download', pack);
    await pack.click();
    await capture('plan', page.locator('.download-plan-summary'));
    await page.goto("about:blank");
    // Re-enter the review entry so its initial hash selects the comparison.
    await page.goto(entry.href + "#dir-ui");
    const picker = page.getByRole('combobox', {name: 'Review state'});
    await picker.waitFor();
    const detail = page.getByRole('region', {name: 'Storage detail'});
    const cases = await picker.locator('option').evaluateAll(options => options.map(o => o.value));
    assert.deepEqual(cases, Object.keys(fixtures));
    for (const state of cases) {
      await picker.selectOption(state);
      if (['populated', 'empty', 'partial', 'disconnected'].includes(state)) {
        const expected = {populated: '273 GB estimated', empty: '0 GB estimated',
          partial: '270 GB estimated', disconnected: 'Connect your workspace drive.'};
        await capture(state, detail.getByText(expected[state], {exact: true}));
      }
      const observation = fixtures[state];
      const summary = page.getByRole('region', {name: 'Settings summary'});
      assert.equal(await summary.locator('meter').count(), observation.capacity ? 1 : 0, state);
      assert.equal(await detail.locator('.dir-warning').count(), observation.issues.length ? 1 : 0, state);
      assert.equal(await page.locator('progress').count(), 0, 'No implicit calculation');
      assert.doesNotMatch(await page.locator('main').innerText(), /[a-f0-9]{32}|\/Volumes\/|\/Users\//);
      if (state === 'logical_only') {
        await detail.getByText('273 GB logical size', {exact:true}).waitFor();
        assert.equal(await detail.locator('.dir-strip').count(), 0);
      }
      if (state === 'catalog_missing') await detail.getByText('282 GB free', {exact:true}).waitFor();
      if (state === 'capacity_unknown') await detail.getByText('Storage unavailable', {exact:true}).waitFor();
      if (observation.connection !== 'connected') {
        assert.doesNotMatch(await page.locator('main').innerText(), /\d GB|OFFLINE-KIT/);
        assert.equal(await page.locator('meter').count(), 0);
      }
      if (state === 'partial') await detail.getByText('Unchecked', {exact: true}).waitFor();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), state);
    }
    await picker.selectOption('ready');
    await button('Calculate').click();
    await detail.getByRole('progressbar').waitFor();
    await picker.selectOption('workspace_changed');
    assert.equal(await page.locator('progress').count(), 0);
    assert.doesNotMatch(await page.locator('main').innerText(), /Calculating|\d GB|OFFLINE-KIT/);
    await picker.selectOption('populated');
    await button('View storage →').press('Enter');
    assert.ok(await detail.locator('h2').evaluate(el => document.activeElement === el));
    await button('← Back to Settings').press('Enter');
    assert.ok(await button('View storage →').evaluate(el => document.activeElement === el));
    await button('Calculate').click();
    await button('Cancel').click();
    await detail.getByText('Calculation cancelled.', {exact: true}).waitFor();
    assert.deepEqual(violations, []);
    await page.close();
    console.log('Captured eight baselines and four comparisons at ' + width + 'px.');
  }
} finally {
  await browser?.close();
  await server.close();
}

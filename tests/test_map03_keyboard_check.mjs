// Isolated DOM fixture: no acceptance server, SSD writes, or network requests.
import assert from 'node:assert/strict';
import {checkKeyboardPan} from '../scripts/map03_keyboard_check.mjs';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({executablePath: process.env.CHROME_PATH, headless: true});
try {
  const page = await browser.newPage();
  await page.route('**/*', route => route.abort());
  await page.setContent(`<button id="previous">Previous control</button>
    <div class="map-canvas" data-map-frame="1" data-map-idle="true">
      <div class="maplibregl-canvas-container"><canvas class="maplibregl-canvas" tabindex="0"></canvas></div>
    </div>`);
  await page.evaluate(() => {
    document.querySelector('.maplibregl-canvas-container').addEventListener('keydown', event => {
      if (event.key !== 'ArrowRight') return;
      const wrapper = document.querySelector('.map-canvas');
      wrapper.dataset.mapIdle = 'false';
      setTimeout(() => { wrapper.dataset.mapFrame = '2'; wrapper.dataset.mapIdle = 'true'; }, 25);
    });
  });
  await page.locator('#previous').focus();
  await page.locator('.map-canvas').focus();
  await page.keyboard.press('ArrowRight');
  assert.equal(await page.locator('.map-canvas').getAttribute('data-map-frame'), '1');
  assert.equal(await checkKeyboardPan(page), true);
  assert.equal(await page.locator('.map-canvas').getAttribute('data-map-frame'), '2');
  assert.equal(await page.locator('canvas').evaluate(n => n === document.activeElement), true);
  console.log('PASS: wrapper focus does not deliver pan; inner-canvas focus delivers ArrowRight and awaits idle.');
} finally {
  await browser.close();
}

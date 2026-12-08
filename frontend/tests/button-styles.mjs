import assert from 'node:assert/strict';
import {preview} from 'vite';

const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const screens = {
  Home: 'Your offline workspace',
  Chat: 'Chat',
  Search: 'Search your kit',
  Library: 'Your offline library',
  Download: 'Download',
  Settings: 'Settings',
};

async function checkButtons(page, label) {
  const styles = await page.locator('[data-brand="offlink"] button:visible').evaluateAll(buttons =>
    buttons.map(button => {
      const css = getComputedStyle(button);
      return {
        name: button.getAttribute('aria-label') || button.textContent.trim(),
        reply: Boolean(button.closest('.chat-message')),
        corners: [css.borderTopLeftRadius, css.borderTopRightRadius, css.borderBottomRightRadius, css.borderBottomLeftRadius],
        margins: [css.marginTop, css.marginBottom],
      };
    })
  );
  assert.ok(await page.locator('main button:visible').count(), label + ' has no screen buttons');
  for (const {name, reply, corners, margins} of styles) {
    if (reply && name === 'Open Music') {
      assert.deepEqual(corners, Array(4).fill('999px'), label + ' / Open Music corners');
    }
    if (name === 'Save name') assert.notDeepEqual(corners, Array(4).fill('999px'), label + ' / Save name corners');
    const spacing = reply ? '16px' : '8px';
    assert.deepEqual(margins, [spacing, spacing], label + ' / ' + name + ' vertical margins');
  }
}

const server = await preview({mode: 'screen-review', preview: {host: '127.0.0.1', port: 0}});
let browser;
try {
  browser = await chromium.launch({executablePath: process.env.CHROME_PATH});
  for (const [width, height] of [[1440, 900], [390, 844]]) {
    const page = await browser.newPage({viewport: {width, height}});
    page.setDefaultTimeout(10000);
    await page.goto(new URL('screen-review.html', server.resolvedUrls.local[0]).href);
    for (const [screen, heading] of Object.entries(screens)) {
      const nav = page.getByRole('navigation', {name: 'Main navigation'});
      if (!await nav.isVisible()) await page.getByRole('button', {name: 'Menu', exact: true}).click();
      await nav.getByRole('button', {name: screen, exact: true}).click();
      await page.getByRole('heading', {name: heading, exact: true, level: 1}).waitFor();
      if (screen === 'Chat') {
        const history = page.getByRole('button', {name: /Saved conversations/});
        if (await history.isVisible()) await history.press('Enter');
        await page.getByRole('button', {name: 'Synthetic saved conversation with a long title for responsive review', exact: true}).press('Enter');
        await page.locator('.chat-message').getByRole('button', {name: 'Open Music', exact: true}).waitFor();
      }
      await checkButtons(page, width + 'px ' + screen);
    }
    await page.close();
    console.log('Passed all six screens, including Open Music, at ' + width + 'px.');
  }
} finally {
  await browser?.close();
  await server.close();
}

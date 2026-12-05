// MapLibre keyboard handlers belong to its inner canvas container, not our wrapper.
export async function checkKeyboardPan(page) {
  const wrapper = page.locator('.map-canvas');
  const target = wrapper.locator('canvas.maplibregl-canvas');
  await target.focus();
  if (!await target.evaluate(node => document.activeElement === node)) {
    throw new Error('MapLibre canvas did not receive keyboard focus');
  }
  const frame = await wrapper.getAttribute('data-map-frame');
  await target.press('ArrowRight');
  await page.waitForFunction(previous => {
    const node = document.querySelector('.map-canvas');
    return node?.dataset.mapIdle === 'true' && node?.dataset.mapFrame !== previous;
  }, frame, {timeout: 5000});
  return true;
}

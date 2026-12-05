/* Injected only into a disposable measurement server, never the packaged UI. */
(() => {
  const originalFetch = window.fetch.bind(window);
  const results = [];
  let phase = null;
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  async function waitFor(test, timeout = 120000) {
    const until = performance.now() + timeout;
    while (performance.now() < until) {
      const value = test();
      if (value) return value;
      await sleep(50);
    }
    throw new Error('UI wait timed out');
  }
  window.fetch = async (...args) => {
    const url = new URL(typeof args[0] === 'string' ? args[0] : args[0].url, location.href);
    if (url.origin !== location.origin) throw new Error('Non-local fetch blocked');
    const label = phase;
    const measured = label && ((label === 'search' && url.pathname === '/api/catalog' && url.searchParams.get('q') === 'lantern') || (label.startsWith('chat') && url.pathname === '/api/chat'));
    const start = performance.now();
    const response = await originalFetch(...args);
    if (measured) {
      const data = await response.clone().json();
      results.push({phase: label, seconds: (performance.now() - start) / 1000,
        status: response.status, no_store: response.headers.get('cache-control') === 'no-store',
        valid: label === 'search' ? data.items?.some(item => item.path === 'knowledge/rehearsal.txt') === true :
          typeof data.answer === 'string' && /\bamber\b/i.test(data.answer) &&
          Array.isArray(data.citations) && data.citations.some(c => JSON.stringify(c).includes('knowledge/rehearsal.txt'))});
    }
    return response;
  };
  function fill(element, value) {
    const prototype = element.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, 'value').set.call(element, value);
    element.dispatchEvent(new Event('input', {bubbles: true}));
  }
  function button(selector, text) {
    return [...document.querySelectorAll(selector)].find(el => el.textContent.trim() === text && !el.disabled);
  }
  async function run() {
    const banner = document.createElement('div');
    banner.setAttribute('role', 'status');
    banner.textContent = 'M1 measurement running — keep Safari visible and do not interact until finished.';
    document.body.prepend(banner);
    let passed = false;
    try {
      (await waitFor(() => button('nav button', 'Search'))).click();
      const input = await waitFor(() => document.getElementById('catalog-query'));
      await sleep(2000);
      fill(input, 'lantern');
      await sleep(100);
      phase = 'search';
      document.querySelector('.catalog-search').requestSubmit();
      await waitFor(() => results.some(r => r.phase === phase));
      await waitFor(() => document.querySelector('.search-result'));
      phase = null;
      button('nav button', 'Chat').click();
      await waitFor(() => document.querySelector('.chat-new'));
      for (let i = 0; i < 4; i++) {
        (await waitFor(() => button('.chat-new', 'New chat'))).click();
        await sleep(100);
        fill(document.getElementById('chat-prompt'), 'rehearsal lantern color');
        const send = await waitFor(() => button('.chat-composer button', 'Send'));
        phase = `chat_${i}`;
        const started = performance.now();
        send.click();
        await waitFor(() => results.some(r => r.phase === phase));
        await waitFor(() => document.querySelector('.from-assistant .chat-citations') && /amber/i.test(document.querySelector('.from-assistant').textContent));
        results.find(r => r.phase === phase).rendered_seconds = (performance.now() - started) / 1000;
        phase = null;
        await sleep(1200);
      }
      passed = results.length === 5 && results.every(r => r.status === 200 && r.valid && r.no_store);
    } catch (_) { /* Only fixed status and measurements leave this synthetic page. */ }
    await originalFetch('/measurement/result', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Measurement-Token': TOKEN},
      body: JSON.stringify({passed, results, safari: /Version\/[\d.]+.*Safari\//.test(navigator.userAgent),
        safari_version: navigator.userAgent.match(/Version\/([\d.]+)/)?.[1] || null})});
    banner.textContent = passed ? 'Measurement complete. Return to Terminal for the report path. You may close this tab.' : 'Measurement incomplete. Return to Terminal for the report path.';
  }
  window.addEventListener('DOMContentLoaded', () => void run(), {once: true});
})();

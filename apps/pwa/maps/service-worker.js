// The build embeds a digest-pinned inventory. Large PMTiles live only in OPFS.
const inventory = self.MAP_ASSETS;
const prefix = 'offlink-map04:' + self.registration.scope + ':';
const urls = new Map(inventory.map(([path, hash]) => [new URL(path, self.registration.scope).href, hash]));

// A database per scope holds versioned shell records. Only the activated
// worker prunes old versions, after its replacement is fully installed.
const dbReady = new Promise((resolve, reject) => {
  const request = indexedDB.open(prefix + 'viewer', 1);
  request.onupgradeneeded = () => request.result.createObjectStore('assets');
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});
async function transaction(mode, action) {
  const db = await dbReady;
  return new Promise((resolve, reject) => {
    const tx = db.transaction('assets', mode);
    const request = action(tx.objectStore('assets'));
    tx.oncomplete = () => resolve(request?.result);
    tx.onabort = () => reject(tx.error || Error('Offline storage unavailable.'));
  });
}
const recordKey = url => self.MAP_VERSION + '/' + url;
async function stored(url) {
  const asset = await transaction('readonly', store => store.get(recordKey(url)));
  return asset && new Response(asset.bytes, {headers:{'Content-Type':asset.type}});
}
const keys = async () => new Set(await transaction('readonly', store => store.getAllKeys()));
async function prepare() {
  const existing = await keys();
  const pending = [...urls].filter(([url]) => !existing.has(recordKey(url)));
  async function copy() {
    while (pending.length) {
      const [url, hash] = pending.pop();
      const response = await fetch(url, {cache:'no-store', redirect:'error'});
      if (!response.ok) throw Error('Required viewer file unavailable.');
      const bytes = await response.arrayBuffer();
      const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
      if (btoa(String.fromCharCode(...digest)) !== hash) throw Error('Viewer checksum mismatch.');
      const asset = {bytes, type:response.headers.get('Content-Type') || 'application/octet-stream'};
      await transaction('readwrite', store => store.put(asset, recordKey(url)));
    }
  }
  await Promise.all(Array.from({length:8}, copy));
  if (!await complete()) throw Error('Incomplete offline viewer.');
}
self.addEventListener('install', e => e.waitUntil(prepare()));
self.addEventListener('activate', e => e.waitUntil((async () => {
  const stale = [...await keys()].filter(key => !key.startsWith(self.MAP_VERSION + '/'));
  await transaction('readwrite', store => { for (const key of stale) store.delete(key); });
  for (const name of await caches.keys()) if (name.startsWith(prefix)) await caches.delete(name);
  await self.clients.claim();
})()));
self.addEventListener('message', e => e.waitUntil((async () => {
  try {
    if (e.data === 'repair') await prepare();
    e.ports[0].postMessage(await complete());
  } catch { e.ports[0].postMessage(false); }
})()));
async function complete() {
  const existing = await keys();
  return [...urls.keys()].every(url => existing.has(recordKey(url)));
}
function recovery() {
  const body = '<title>Recover offline maps</title><h1>Viewer files are missing</h1><p>Reconnect to the original viewer host to restore its files.</p><form method="post" action="./repair-viewer"><button>Restore viewer files</button></form>';
  return new Response(body, {headers:{'Content-Type':'text/html; charset=UTF-8'}});
}
self.addEventListener('fetch', e => {
  if (e.request.method === 'POST' && e.request.url === new URL('repair-viewer', self.registration.scope).href) {
    if (e.request.headers.get('Origin') !== new URL(self.registration.scope).origin) {
      e.respondWith(new Response('Unrecognized origin',{status:403}));
    } else e.respondWith(prepare().then(() => Response.redirect(new URL('index.html',self.registration.scope))).catch(recovery));
    return;
  }
  if (e.request.mode === 'navigate' && (e.request.url === self.registration.scope || e.request.url === new URL('index.html', self.registration.scope).href)) {
    e.respondWith((async () => await complete() ? stored(new URL('index.html',self.registration.scope).href) : recovery())());
    return;
  }
  const url = e.request.url === self.registration.scope ? new URL('index.html', self.registration.scope).href : e.request.url;
  e.respondWith((async () => (urls.has(url) && await stored(url))
    || new Response('Required offline asset unavailable. Prepare the viewer again.', {status:503}))());
});

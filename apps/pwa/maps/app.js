import * as gl from './lib/maplibre-gl.mjs';
import {installMap, openMap, removeMap} from './storage.js';
const $ = id => document.getElementById(id);
const report = text => { $('status').textContent = text; };
const base = new URL('./', location.href);
const packs = await (await fetch(new URL('packages.json', base))).json();
let map, controller, renderTimer;
const current = () => packs[$('packs').selectedIndex];
for (const pack of packs) $('packs').add(new Option(pack.name));
function details() {
  const pack = current();
  $('source').value = '';
  $('details').textContent = pack.edition + ' · ' + pack.bytes.toLocaleString() + ' bytes · ' + pack.license + ' · Bounds (west, south, east, north): ' + pack.bounds.join(', ');
}
$('packs').onchange = details;
details();
gl.setWorkerUrl(new URL('lib/maplibre-gl-worker.mjs', base).href);
gl.setWorkerCount(1);

async function check(worker, action) {
  return new Promise((resolve, reject) => {
    const channel = new MessageChannel();
    const timer = setTimeout(() => { channel.port1.close(); reject(Error('Viewer preparation timed out. Retry while connected.')); }, 180000);
    channel.port1.onmessage = e => { clearTimeout(timer); channel.port1.close(); resolve(e.data); };
    worker.postMessage(action, [channel.port2]);
  });
}
async function setup() {
  let registration = await navigator.serviceWorker.register('./worker.js', {scope:'./'});
  const worker = registration.installing || registration.waiting || registration.active;
  if (!worker) throw Error('Viewer worker unavailable.');
  if (worker.state === 'installing') await new Promise((resolve,reject) => {
    worker.addEventListener('statechange', () => {
      if (worker.state === 'redundant') reject(Error('Viewer preparation failed. Check free space and reconnect to retry.'));
      if (worker.state === 'installed' || worker.state === 'activated') resolve();
    });
  });
  registration = await navigator.serviceWorker.ready;
  if (!await check(registration.active, 'repair')) throw Error('Missing viewer files. Reconnect and prepare again.');
  if (!navigator.serviceWorker.controller) { location.reload(); return; }
  document.querySelector('fieldset').disabled = false;
  report('Offline viewer prepared. Choose a map file or open a saved copy.');
}
function closeMap() { $('map').hidden = true; clearTimeout(renderTimer); if (map) { map.remove(); map = undefined; gl.removeProtocol('pmtiles'); } }
async function show(pack) {
  closeMap();
  if (!await check(navigator.serviceWorker.controller, 'check')) throw Error('Missing viewer files. Prepare the viewer again.');
  const file = await openMap(pack);
  const protocol = new pmtiles.Protocol();
  const source = new pmtiles.FileSource(file);
  protocol.add(new pmtiles.PMTiles(source));
  const key = 'pmtiles://' + source.getKey();
  gl.addProtocol('pmtiles', protocol.tile);
  const flavor = basemaps.namedFlavor('light');
  $('map').hidden = false;
  $('map').scrollIntoView({block:'center'});
  report('Rendering ' + pack.name + '…');
  map = new gl.Map({container:'map',style:{version:8,
    glyphs:base + 'fonts/{fontstack}/{range}.pbf',sprite:base + 'sprites/v4/light',
    sources:{map:{type:'vector',url:key}},layers:basemaps.layers('map',flavor,{lang:'en'})},
    center:[0,20],zoom:1,maxZoom:pack.max_zoom,fadeDuration:0,maxTileCacheSize:32,attributionControl:false,
    transformRequest(url) {
      if (url !== key && !url.startsWith(key + '/') && !url.startsWith(base + 'fonts/') && !url.startsWith(base + 'sprites/'))
        throw Error('Map dependency outside the offline package.');
      return {url};
    }});
  if (pack.id !== 'world') map.fitBounds(pack.bounds,{padding:12,duration:0});
  map.addControl(new gl.NavigationControl());
  map.getCanvas().setAttribute('aria-label',pack.name + '. Use arrow keys to pan and plus or minus to zoom.');
  let failed = false;
  renderTimer = setTimeout(() => { if (!failed) report('Map is taking longer to render. Reopen the saved map to retry.'); }, 30000);
  map.on('error', e => { failed = true; report('Map unavailable. ' + e.error.message); });
  // A foreground frame with visible vector data is ready even while the
  // renderer schedules subsequent frames for placement and transitions.
  const viewer = map;
  const ready = () => {
    if (failed || viewer !== map || !viewer.isStyleLoaded() || !viewer.areTilesLoaded()
        || !viewer.queryRenderedFeatures().length) return;
    clearTimeout(renderTimer);
    viewer.off('render', ready);
    report(pack.name + ' ready offline.');
  };
  viewer.on('render', ready);
  viewer.triggerRepaint();
}
function run(action) {
  return async () => {
    const field = document.querySelector('fieldset');
    const previous = field.disabled;
    field.disabled = true;
    $('prepare').disabled = true;
    try { await action(); }
    catch (e) { report(e.name === 'NotFoundError' ? 'Saved copy unavailable. Select the original file and save it again.' : e.message); }
    finally { if (!previous) field.disabled = false; $('prepare').disabled = false; }
  };
}
$('prepare').onclick = run(setup);
$('open').onclick = run(() => { report('Verifying saved copy…'); return show(current()); });
$('save').onclick = run(async () => {
  const file = $('source').files[0];
  if (!file) throw Error('Choose the PMTiles file for this edition.');
  controller = new AbortController();
  $('cancel').hidden = false;
  try {
    report('Verifying selected map…');
    await installMap(current(),file,controller.signal,bytes => report('Copying ' + bytes.toLocaleString() + ' bytes…'));
    $('source').value = '';
    const persistent = await navigator.storage.persist?.().catch(() => false);
    report('Saved and verified. ' + (persistent ? 'Persistent storage granted.' : 'The browser may reclaim this space.'));
  } finally { controller = undefined; $('cancel').hidden = true; }
});
$('cancel').onclick = () => controller?.abort();
$('remove').onclick = run(async () => {
  if (!confirm('Remove the saved copy of ' + current().name + ' from this device?')) return;
  closeMap();
  await removeMap(current());
  report('Saved copy removed.');
});
$('footprint').textContent = 'Viewer download about 20 MB. Map copies use additional space.';
if (!navigator.storage?.getDirectory || !navigator.locks || !navigator.serviceWorker || !globalThis.FileSystemFileHandle?.prototype.createWritable) {
  $('prepare').disabled = true;
  report('This browser lacks the storage support required for phone maps.');
} else if (navigator.serviceWorker.controller && await check(navigator.serviceWorker.controller,'check')) {
  document.querySelector('fieldset').disabled = false;
  report('Offline viewer available.');
}

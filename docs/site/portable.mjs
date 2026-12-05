// Convert Starlight's HTTP routes and ES modules into a relocatable file:// manual.
import { cp, mkdir, readdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { parse, serialize } from 'parse5';
import { rolldown } from 'rolldown';

const [dist, output] = process.argv.slice(2);
const base = '/docs/';
await mkdir(output, { recursive: true });
await cp(path.join(dist, '_astro'), path.join(output, '_astro'), { recursive: true });

function* walk(node) {
  yield node;
  for (const child of node.childNodes ?? []) yield* walk(child);
}
function plain(node) {
  return [...walk(node)].filter(n => n.nodeName === '#text').map(n => n.value).join(' ').replace(/\s+/g, ' ').trim();
}
const routes = new Map();
for (const file of await readdir(dist, { recursive: true })) {
  if (file.endsWith('index.html')) {
    const slug = path.dirname(file);
    routes.set(base + (slug === '.' ? '' : slug + '/'), slug === '.' ? 'index.html' : slug + '.html');
  }
}
const searchIndex = [];
for (const [route, local] of routes) {
  const page = parse(await readFile(path.join(dist, route.slice(base.length), 'index.html'), 'utf8'));
  const nodes = [...walk(page)];
  const imports = [];
  const modules = new Map();
  for (const node of nodes) {
    const attr = key => node.attrs?.find(a => a.name === key);
    if (node.tagName === 'script' && attr('type')?.value === 'module') {
      const src = attr('src')?.value;
      const id = 'inline:' + imports.length;
      if (!src) modules.set(id, node.childNodes.map(n => n.value).join(''));
      imports.push(src ? path.join(dist, src.slice(base.length)) : id);
      node.parentNode.childNodes.splice(node.parentNode.childNodes.indexOf(node), 1);
      continue;
    }
    for (const key of ['src', 'href']) {
      const a = attr(key);
      if (!a?.value.startsWith(base)) continue;
      const url = new URL(a.value, 'https://manual.invalid');
      a.value = (routes.get(url.pathname) ?? url.pathname.slice(base.length)) + url.search + url.hash;
    }
  }
  // A single classic deferred bundle preserves module execution order and shared imports.
  const entry = 'volume-entry';
  modules.set(entry, imports.map(id => 'import ' + JSON.stringify(id)).join(';'));
  const bundle = await rolldown({ input: entry, plugins: [{
    name: 'volume-page', resolveId(id) { if (modules.has(id)) return id; },
    load(id) { return modules.get(id); },
  }] });
  const script = '_astro/' + local.replace('.html', '-volume.js');
  try { await bundle.write({ file: path.join(output, script), format: 'iife', codeSplitting: false, minify: true }); }
  finally { await bundle.close(); }
  const html = serialize(page).replace('</body>', '<script defer src="' + script + '"></script></body>');
  await writeFile(path.join(output, local), html);
  searchIndex.push({ href: local, title: plain(nodes.find(n => n.tagName === 'h1')),
    text: plain(nodes.find(n => n.tagName === 'main')) });
}
await writeFile(path.join(output, 'searchindex.js'), 'window.manualSearchIndex = ' + JSON.stringify(searchIndex) + ';\n');
for (const file of await readdir(dist, { withFileTypes: true })) {
  if (file.isFile() && !file.name.endsWith('.html')) await cp(path.join(dist, file.name), path.join(output, file.name));
}

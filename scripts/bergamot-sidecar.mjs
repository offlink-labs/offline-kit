import {createReadStream} from 'node:fs';
import {readFile, realpath} from 'node:fs/promises';
import {createInterface} from 'node:readline';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import {pathToFileURL} from 'node:url';
import path from 'node:path';

const [packageRoot, modelRoot, manifestPath] = process.argv.slice(2);
if (!packageRoot || !modelRoot || !manifestPath) throw new Error('Expected package, model, and asset-manifest paths');
const manifest = JSON.parse(await readFile(manifestPath, 'utf8'));
const packageFile = path.join(packageRoot, 'translator.js');
const {LatencyOptimisedTranslator, TranslatorBacking} = await import(pathToFileURL(packageFile));
const supported = new Set(['en-es', 'es-en']);
for (const pair of Object.keys(manifest.pairs ?? {})) {
  if (!supported.has(pair)) throw new Error(`Unsupported pair in manifest: ${pair}`);
}

const resolvedRoot = path.resolve(modelRoot);
const asArrayBuffer = buffer => buffer.buffer.slice(buffer.byteOffset, buffer.byteOffset + buffer.byteLength);
const sha256 = buffer => createHash('sha256').update(buffer).digest('hex');
const isWord = value => !!value && /[\p{L}\p{N}]/u.test(value);
const pointBefore = (text, index) => {
  if (!index) return '';
  let start = index - 1;
  const code = text.charCodeAt(start);
  if (code >= 0xdc00 && code <= 0xdfff && start > 0) {
    const previous = text.charCodeAt(start - 1);
    if (previous >= 0xd800 && previous <= 0xdbff) start -= 1;
  }
  return String.fromCodePoint(text.codePointAt(start));
};
const pointAt = (text, index) => index < text.length ? String.fromCodePoint(text.codePointAt(index)) : '';

function protectTerms(text, terms) {
  if (!Array.isArray(terms) || terms.length > 50) throw new Error('Glossary must contain at most 50 terms');
  const unique = new Set();
  const ordered = [...terms].sort((left, right) => right.source.length - left.source.length);
  const protectedTerms = [];
  let protectedText = text;
  for (const entry of ordered) {
    if (!entry || typeof entry.source !== 'string' || typeof entry.target !== 'string' ||
        !entry.source.trim() || !entry.target.trim() || Buffer.byteLength(entry.source) > 256 ||
        Buffer.byteLength(entry.target) > 256) throw new Error('Invalid glossary term');
    const key = entry.source.toLowerCase();
    if (unique.has(key)) throw new Error(`Duplicate glossary source term: ${entry.source}`);
    unique.add(key);
    const escaped = entry.source.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const pattern = new RegExp(escaped, 'giu');
    const firstPoint = Array.from(entry.source)[0];
    const lastPoint = Array.from(entry.source).at(-1);
    const next = protectedText.replace(pattern, (match, offset) => {
      const before = pointBefore(protectedText, offset);
      const after = pointAt(protectedText, offset + match.length);
      if ((isWord(firstPoint) && isWord(before)) || (isWord(lastPoint) && isWord(after))) return match;
      const markerIndex = protectedTerms.length;
      let marker = `ZXQTERM${markerIndex}QXZ`;
      let collision = 0;
      while (text.includes(marker) || protectedTerms.some(term => term.marker === marker)) {
        marker = `ZXQTERM${markerIndex}X${++collision}QXZ`;
      }
      protectedTerms.push({marker, source: entry.source, target: entry.target});
      return marker;
    });
    protectedText = next;
  }
  return {text: protectedText, terms: protectedTerms};
}

function restoreTerms(text, protectedTerms) {
  for (const {marker, target} of protectedTerms) {
    const count = text.split(marker).length - 1;
    if (count !== 1) throw new Error('Bergamot changed or dropped a protected glossary marker; translation withheld');
    text = text.replace(marker, target);
  }
  const applied = new Map();
  for (const {source, target} of protectedTerms) {
    const key = `${source}\u0000${target}`;
    const item = applied.get(key) ?? {source, target, count: 0};
    item.count += 1;
    applied.set(key, item);
  }
  return {text, appliedTerms: [...applied.values()]};
}

class LocalBacking extends TranslatorBacking {
  loadModelRegistery() {
    return Promise.resolve(Object.keys(manifest.pairs).map(pair => ({
      from: pair.slice(0, 2), to: pair.slice(3, 5), files: {},
    })));
  }
  async fetch() { throw new Error('Remote model fetching is disabled'); }
  async loadTranslationModel({from, to}) {
    const pair = `${from}-${to}`;
    const files = manifest.pairs[pair];
    if (!files) throw new Error(`Model pair ${pair} is not provisioned`);
    const buffers = {};
    for (const [role, entry] of Object.entries(files)) {
      const lexicalPath = path.resolve(resolvedRoot, entry.file);
      if (!lexicalPath.startsWith(`${resolvedRoot}${path.sep}`)) throw new Error('Model path escapes configured root');
      const filename = await realpath(lexicalPath);
      if (!filename.startsWith(`${resolvedRoot}${path.sep}`)) throw new Error('Model symlink escapes configured root');
      const compressed = await readFile(filename);
      if (sha256(compressed) !== entry.sha256) throw new Error(`SHA-256 check failed for ${entry.file}`);
      const unpacked = gunzipSync(compressed);
      if (entry.uncompressed_sha256 && sha256(unpacked) !== entry.uncompressed_sha256) {
        throw new Error(`Decompressed SHA-256 check failed for ${entry.file}`);
      }
      buffers[role] = asArrayBuffer(unpacked);
    }
    return {model: buffers.model, shortlist: buffers.shortlist, vocabs: [buffers.vocab]};
  }
}

globalThis.fetch = async () => { throw new Error('Network access is disabled in the Bergamot sidecar'); };
const backing = new LocalBacking({pivotLanguage: null, downloadTimeout: 0});
const translator = new LatencyOptimisedTranslator({pivotLanguage: null, downloadTimeout: 0}, backing);
const input = createInterface({input: createReadStream('/dev/stdin'), crlfDelay: Infinity});
for await (const line of input) {
  let request;
  try {
    if (Buffer.byteLength(line, 'utf8') > 256_000) throw new Error('Request exceeds size limit');
    request = JSON.parse(line);
    if (request.command === 'close') break;
    if (!request || typeof request.id !== 'string' || typeof request.from !== 'string' ||
        typeof request.to !== 'string' || typeof request.text !== 'string' || !request.text.trim()) {
      throw new Error('Invalid translation request');
    }
    if (Buffer.byteLength(request.text, 'utf8') > 250_000) throw new Error('Text exceeds size limit');
    const pair = `${request.from}-${request.to}`;
    if (!supported.has(pair) || !manifest.pairs[pair]) throw new Error(`Unsupported or unprovisioned pair ${pair}`);
    const protectedInput = protectTerms(request.text, request.terms ?? []);
    const result = await translator.translate({from: request.from, to: request.to, text: protectedInput.text, html: false});
    const restored = restoreTerms(result.target.text, protectedInput.terms);
    process.stdout.write(`${JSON.stringify({id: request.id, text: restored.text, applied_terms: restored.appliedTerms})}\n`);
  } catch (error) {
    process.stdout.write(`${JSON.stringify({id: request?.id ?? null, error: String(error?.message ?? error)})}\n`);
  }
}
await translator.delete();

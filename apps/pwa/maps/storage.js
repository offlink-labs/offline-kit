// Only product-pinned packages are accepted. The current candidates are under
// 44 MB, so WebCrypto can hash one bounded archive at a time.
const limit = 100_000_000;
const directory = async () => (await navigator.storage.getDirectory())
  .getDirectoryHandle('offlink-map04-v1', {create: true});

function key(pack) {
  if (!/^[a-f0-9]{64}$/.test(pack.sha256) || !Number.isSafeInteger(pack.bytes)
      || pack.bytes < 127 || pack.bytes > limit) throw Error('Unsupported map manifest.');
  return pack.sha256 + '.pmtiles';
}

async function verify(file, pack) {
  if (file.size !== pack.bytes) throw Error('File size differs from the selected edition.');
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', await file.arrayBuffer()));
  if (Array.from(digest, b => b.toString(16).padStart(2, '0')).join('') !== pack.sha256)
    throw Error('Checksum mismatch. Select the original map file and retry.');
}

export async function openMap(pack) {
  const handle = await (await directory()).getFileHandle(key(pack));
  const snapshot = await handle.getFile();
  await verify(snapshot, pack);
  return snapshot;
}

export async function installMap(pack, source, signal, progress) {
  return navigator.locks.request('offlink-map04-write', {signal}, async () => {
    const name = key(pack);
    if (source.size !== pack.bytes) throw Error('File size differs from the selected edition.');
    await verify(source, pack);
    signal.throwIfAborted();
    const dir = await directory();
    try {
      await openMap(pack);
      return; // Verified duplicate.
    } catch (error) {
      if (error.name !== 'NotFoundError' && error.name !== 'Error') throw error;
    }
    const {usage, quota} = await navigator.storage.estimate();
    if (quota !== undefined && usage !== undefined && quota - usage < pack.bytes)
      throw Error('Insufficient available browser storage.');
    // The source File is an immutable snapshot. Writes become visible on close.
    const handle = await dir.getFileHandle(name, {create: true});
    let writer;
    try {
      writer = await handle.createWritable();
      for (let pos = 0; pos < source.size; pos += 1024 * 1024) {
        signal.throwIfAborted();
        const chunk = source.slice(pos, pos + 1024 * 1024);
        await writer.write(chunk);
        progress(pos + chunk.size);
      }
      signal.throwIfAborted();
      await writer.close();
      writer = undefined;
      await openMap(pack);
    } catch (error) {
      if (writer) await writer.abort().catch(() => {});
      await dir.removeEntry(name);
      throw error;
    }
  });
}

export async function removeMap(pack) {
  await navigator.locks.request('offlink-map04-write', async () => {
    try { await (await directory()).removeEntry(key(pack)); }
    catch (error) { if (error.name !== 'NotFoundError') throw error; }
  });
}

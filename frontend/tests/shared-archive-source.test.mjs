import assert from 'node:assert/strict';
import {test} from 'node:test';
import {SharedArchiveSource} from '../src/sharedArchiveSource.ts';

function fixture() {
  const calls = [];
  const source = new SharedArchiveSource({
    getKey: () => 'overview',
    getBytes(offset, length, signal, etag) {
      const deferred = Promise.withResolvers();
      calls.push({offset, length, signal, etag, ...deferred});
      signal.addEventListener('abort', () => deferred.reject(signal.reason), {once: true});
      return deferred.promise;
    },
  });
  return {source, calls};
}

test('four Valencia reads share one fetch while two zoom consumers cancel', async () => {
  const {source, calls} = fixture();
  const controllers = Array.from({length: 4}, () => new AbortController());
  const results = Promise.allSettled(controllers.map(({signal}) =>
    source.getBytes(7204364, 55481, signal, 'edition')));
  controllers[1].abort();
  controllers[3].abort();
  assert.equal(calls.length, 1);
  assert.equal(calls[0].signal.aborted, false);
  calls[0].resolve({data: Uint8Array.of(7).buffer, etag: 'edition'});
  const [first, cancelled, second, alsoCancelled] = await results;
  assert.equal(cancelled.reason.name, 'AbortError');
  assert.equal(alsoCancelled.reason.name, 'AbortError');
  assert.equal(first.value.etag, 'edition');
  structuredClone(first.value.data, {transfer: [first.value.data]});
  assert.deepEqual([...new Uint8Array(second.value.data)], [7]);
});

test('abandoning the last consumer cancels the fetch and permits immediate retry', async () => {
  const {source, calls} = fixture();
  const controller = new AbortController();
  const cancelled = assert.rejects(source.getBytes(1, 2, controller.signal), {name: 'AbortError'});
  controller.abort();
  assert.equal(calls[0].signal.aborted, true);
  const retry = source.getBytes(1, 2);
  await cancelled;
  assert.equal(calls.length, 2);
  calls[1].resolve({data: new ArrayBuffer(2)});
  assert.equal((await retry).data.byteLength, 2);
});

test('range and edition boundaries are independent and failures are retriable', async () => {
  const {source, calls} = fixture();
  const results = Promise.allSettled([[1, 2, 'a'], [1, 2, 'b'], [2, 2, 'a'], [1, 3, 'a']]
    .map(([start, size, tag]) => source.getBytes(start, size, undefined, tag)));
  assert.equal(calls.length, 4);
  calls.forEach(call => call.reject(new Error('archive unavailable')));
  assert.ok((await results).every(result => result.reason.message === 'archive unavailable'));
  const retry = source.getBytes(1, 2, undefined, 'a');
  assert.equal(calls.length, 5);
  calls[4].resolve({data: new ArrayBuffer(2)});
  await retry;
});

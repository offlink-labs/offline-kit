import type {RangeResponse, Source} from 'pmtiles';

type PendingRead = {
  controller: AbortController;
  response: Promise<RangeResponse>;
  readers: number;
};

/** Overzoomed vector tiles can request identical archive bytes concurrently. */
export class SharedArchiveSource implements Source {
  private readonly pending = new Map<string, PendingRead>();
  private readonly source: Source;

  constructor(source: Source) {
    this.source = source;
  }

  getKey() {
    return this.source.getKey();
  }

  async getBytes(offset: number, length: number, signal?: AbortSignal, etag?: string) {
    signal?.throwIfAborted();
    const key = JSON.stringify([offset, length, etag]);
    let read = this.pending.get(key);
    if (!read) {
      const controller = new AbortController();
      read = {controller, readers: 0, response: this.source.getBytes(offset, length, controller.signal, etag)};
      this.pending.set(key, read);
    }
    const active = read;
    active.readers++;
    const release = () => {
      if (--active.readers === 0 && this.pending.get(key) === active) {
        this.pending.delete(key);
        if (signal?.aborted) active.controller.abort();
      }
    };
    signal?.addEventListener('abort', release, {once: true});
    try {
      const response = await active.response;
      signal?.throwIfAborted();
      // Workers may transfer their buffers. Give each consumer its own bytes.
      return {...response, data: response.data.slice(0)};
    } finally {
      signal?.removeEventListener('abort', release);
      if (!signal?.aborted) release();
    }
  }
}

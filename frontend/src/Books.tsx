import {lazy, Suspense, useEffect, useRef, useState} from 'react';
import {Button, SearchForm, SearchInput} from '../../packages/ui/src/primitives';
import {Icon} from './Home';
import {hasLauncherSession, localApi} from './localApi';
import './books.css';

const Reader = lazy(() => import('./Reader'));

type Book = {
  id: number;
  title: string;
  authors: string[];
  format: string;
  chapter: string | null;
  fraction: number | null;
  cover_available: boolean;
};
type Shelf = {items: Book[]; resume: Book | null; next_offset: number | null};
type ReaderItem = {id: number; name: string; path: string | null; authors?: string[]; handoffs: {app: string; available: boolean}[]; locate_available: boolean};
type ImportResult = {name: string; detail: string};
type IndexJob = {id: string; state: string; error?: string};

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await localApi(url, {cache: 'no-store', ...options});
  if (!response.ok) {
    const result = await response.json().catch(() => null);
    throw new Error(typeof result?.detail === 'string' ? result.detail : 'The local books request failed.');
  }
  return response.json();
}

function Cover({book}: {book: Book}) {
  const [image, setImage] = useState('');
  useEffect(() => {
    setImage('');
    if (!book.cover_available) return;
    const controller = new AbortController();
    let source: string | undefined;
    void localApi(`/api/items/${book.id}/book-cover`, {signal: controller.signal, cache: 'no-store'})
      .then(response => response.ok ? response.blob() : null)
      .then(blob => {
        if (blob && !controller.signal.aborted) {
          source = URL.createObjectURL(blob);
          setImage(source);
        }
      }).catch(() => {});
    return () => {
      controller.abort();
      if (source) URL.revokeObjectURL(source);
    };
  }, [book.id, book.cover_available]);
  return <div className="books-cover" aria-hidden="true">{image
    ? <img src={image} alt="" onError={() => setImage('')}/>
    : <><Icon name="read"/><span>{book.format}</span></>}</div>;
}

export function Books({onLibrary,onFiles}: {onLibrary: () => void; onFiles: () => void}) {
  const [query, setQuery] = useState('');
  const [submitted, setSubmitted] = useState('');
  const [inProgress, setInProgress] = useState(false);
  const [page, setPage] = useState(0);
  const [revision, setRevision] = useState(0);
  const [shelf, setShelf] = useState<Shelf | null>(null);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [loading, setLoading] = useState(true);
  const [opening, setOpening] = useState(false);
  const [reading, setReading] = useState<ReaderItem | null>(null);
  const [importStatus, setImportStatus] = useState('');
  const [importResults, setImportResults] = useState<ImportResult[]>([]);
  const [importPhase, setImportPhase] = useState<'copy' | 'index' | null>(null);
  const [indexRetry, setIndexRetry] = useState(false);
  const copySummary = useRef('');
  const picker = useRef<HTMLInputElement>(null);
  const copy = useRef<AbortController | null>(null);
  const importLifetime = useRef<AbortController | null>(null);
  const readerTrigger = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    const lifetime = new AbortController();
    importLifetime.current = lifetime;
    return () => {lifetime.abort(); copy.current?.abort();};
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    const params = new URLSearchParams({q: submitted, in_progress: String(inProgress), offset: String(page)});
    void request<Shelf>(`/api/books?${params}`, {signal: controller.signal}).then(next => {
      if (!controller.signal.aborted) setShelf(next);
    }).catch(reason => {
      if (!controller.signal.aborted) setError(String(reason.message));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [submitted, inProgress, page, revision]);

  async function open(book: Book, trigger: HTMLButtonElement) {
    readerTrigger.current = trigger;
    setOpening(true);
    setActionError('');
    try {
      const detail = await request<ReaderItem>(`/api/items/${book.id}`);
      setReading({...detail, name: book.title, authors: book.authors});
    } catch (reason) {
      setActionError(reason instanceof Error ? reason.message : 'This book could not be opened.');
    } finally {
      setOpening(false);
    }
  }

  async function refreshIndex() {
    const signal = importLifetime.current?.signal;
    if (signal?.aborted) return;
    setImportPhase('index');
    setIndexRetry(false);
    setImportStatus(`${copySummary.current} Updating the shelf…`);
    try {
      const {csrf_token} = await request<{csrf_token: string}>('/api/session', {signal});
      let job = await request<IndexJob>('/api/jobs/index?fresh=true', {
        method: 'POST', signal, headers: {'X-CSRF-Token': csrf_token, 'Content-Type': 'application/json'},
        body: JSON.stringify({confirm: true}),
      });
      for (let attempt = 0; attempt < 600 && !['completed', 'failed', 'cancelled'].includes(job.state); attempt++) {
        await new Promise(resolve => window.setTimeout(resolve, 1000));
        job = await request<IndexJob>(`/api/jobs/${encodeURIComponent(job.id)}`, {signal});
      }
      if (job.state !== 'completed') throw new Error(job.error || 'The index update did not finish.');
      setImportStatus('Books shelf updated.');
      setQuery(''); setSubmitted(''); setInProgress(false); setPage(0);
      setRevision(value => value + 1);
    } catch (reason) {
      if (signal?.aborted) return;
      setImportStatus(`${copySummary.current} ${reason instanceof Error ? reason.message : 'The shelf could not be updated.'}`);
      setIndexRetry(true);
    } finally {
      if (!signal?.aborted) setImportPhase(null);
    }
  }

  async function importBooks(files: File[]) {
    if (!files.length || copy.current || importPhase) return;
    const controller = new AbortController();
    copy.current = controller;
    setImportPhase('copy');
    setImportResults([]);
    setImportStatus('Preparing to copy books…');
    const {signal} = controller;
    let copied = 0;
    let finalStatus = '';
    try {
      const {csrf_token} = await request<{csrf_token: string}>('/api/session', {signal});
      for (const [index, file] of files.entries()) {
        let detail: string;
        if (signal.aborted) detail = 'Cancelled before copying.';
        else if (!/\.(epub|mobi)$/i.test(file.name)) detail = 'Choose an EPUB or MOBI file.';
        else if (!file.size || file.size > 32 * 1024 * 1024) detail = 'Choose a non-empty file up to 32 MiB.';
        else {
          setImportStatus(`Copying ${index + 1} of ${files.length}…`);
          try {
            await request('/api/books/import', {method: 'PUT', signal, headers: {
              'Content-Type': 'application/octet-stream', 'X-CSRF-Token': csrf_token, 'X-File-Name': encodeURIComponent(file.name),
            }, body: file});
            copied++;
            detail = 'Copied to the SSD.';
          } catch (reason) {
            detail = signal.aborted ? 'Copy cancelled. The server may already have finished writing this file.'
              : reason instanceof Error ? reason.message : 'The file could not be copied.';
          }
        }
        setImportResults(previous => [...previous, {name: file.name, detail}]);
      }
    } catch (reason) {
      finalStatus = reason instanceof Error ? reason.message : 'Could not start the import.';
      setImportResults(files.map(file => ({name: file.name, detail: signal.aborted ? 'Cancelled before copying.' : 'Copy could not start.'})));
    } finally {
      copy.current = null;
    }
    if (importLifetime.current?.signal.aborted) return;
    if (copied || signal.aborted) {
      copySummary.current = signal.aborted ? 'Import cancelled.' : 'Files copied to the SSD.';
      await refreshIndex();
    }
    else {
      setImportStatus(finalStatus || 'No files were copied.');
      setImportPhase(null);
    }
  }

  function closeReader() {
    setReading(null);
    setRevision(value => value + 1);
    if (readerTrigger.current?.isConnected) readerTrigger.current.focus();
    else document.getElementById('view-title')?.focus();
  }

  async function handoff(item: ReaderItem, action: 'open' | 'locate', body: object) {
    const {csrf_token} = await request<{csrf_token: string}>('/api/session');
    await request(`/api/items/${item.id}/${action}`, {
      method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf_token}, body: JSON.stringify(body),
    });
  }

  const resume = shelf?.resume;
  const resumePercent = resume?.fraction == null ? null : Math.round(resume.fraction * 100);
  const packaged = hasLauncherSession();
  return <section className="books-view" aria-labelledby="view-title">
    <header className="books-header">
      <h1 id="view-title" tabIndex={-1}>Books</h1>
      <div className="books-header-actions">
        <Button variant="pill" onClick={onFiles}>Browse files</Button>
        <Button variant="signature" disabled={importPhase !== null} onClick={() => picker.current?.click()}>Import books</Button>
      </div>
      <input ref={picker} type="file" hidden multiple accept=".epub,.mobi" aria-label="Choose ebooks" onChange={event => {
        void importBooks(Array.from(event.currentTarget.files || []));
        event.currentTarget.value = '';
      }}/>
    </header>
    {importStatus && <section className="books-import" aria-label="Import results">
      <p role="status">{importStatus}</p>
      {importResults.length > 0 && <ul>{importResults.map(({name, detail}, index) => <li key={index}><strong>{name}</strong> <span>{detail}</span></li>)}</ul>}
      {importPhase === 'copy' && <Button onClick={() => copy.current?.abort()}>Cancel import</Button>}
      {indexRetry && <Button disabled={importPhase !== null} onClick={() => void refreshIndex()}>Retry indexing</Button>}
    </section>}
    {resume && !error && <section className="books-resume" aria-labelledby="books-resume-title">
      <h2 id="books-resume-title">Continue reading</h2>
      <div className="books-resume-card">
        <Cover book={resume}/>
        <div className="books-resume-details">
          <h3>{resume.title}</h3>
          {resume.authors.length > 0 && <p>{resume.authors.join(', ')}</p>}
          {(resume.chapter || resumePercent !== null) && <p className="books-progress-label">
            {[resume.chapter, resumePercent === null ? null : `${resumePercent}%`].filter(Boolean).join(' · ')}
          </p>}
          {resumePercent !== null && <progress aria-label="Reading progress" value={resumePercent} max={100}/>}
          <Button variant="signature" disabled={opening} onClick={event => void open(resume, event.currentTarget)}>Resume reading</Button>
        </div>
      </div>
    </section>}
    {actionError && <p role="alert">{actionError}</p>}
    <section aria-labelledby="books-shelf-title" aria-busy={loading}>
      <div className="books-shelf-heading">
        <h2 id="books-shelf-title">Your books</h2>
        <SearchForm className="books-search" onSubmit={event => {event.preventDefault(); setPage(0); setSubmitted(query.trim());}}>
          <SearchInput aria-label="Search books" placeholder="Search books" maxLength={200} value={query} onChange={e => setQuery(e.target.value)}/>
          <Button type="submit" variant="unstyled" className="books-search-submit" aria-label="Search books"><Icon name="search"/></Button>
        </SearchForm>
        <div className="books-filters" role="group" aria-label="Reading status">
          <Button variant="secondary" aria-pressed={!inProgress} onClick={() => {setPage(0); setInProgress(false);}}>All books</Button>
          <Button variant="secondary" aria-pressed={inProgress} onClick={() => {setPage(0); setInProgress(true);}}>In progress</Button>
        </div>
      </div>
      {loading && !shelf ? <p role="status">Loading books…</p> : error ? <div role="alert"><p>{error}</p><Button onClick={() => setRevision(value => value + 1)}>Retry</Button></div>
        : shelf?.items.length ? <ul className="books-grid">{shelf.items.map(book => <li key={book.id}>
          <Button className="books-card" variant="unstyled" disabled={opening} onClick={event => void open(book, event.currentTarget)} aria-label={`Read ${book.title}`}>
            <Cover book={book}/>
            <span className="books-card-details"><strong>{book.title}</strong>
              {book.authors.length > 0 && <span>{book.authors.join(', ')}</span>}
            </span>
          </Button>
        </li>)}</ul> : <div className="books-empty"><p>{submitted ? 'No books match your search.' : inProgress ? 'No books are in progress.' : 'No EPUB or MOBI books are indexed yet.'}</p>
          {submitted || inProgress ? <Button onClick={() => {setQuery(''); setSubmitted(''); setInProgress(false); setPage(0);}}>Show all books</Button>
            : <Button onClick={onLibrary}>Browse Library</Button>}</div>}
      {!loading && !error && (page > 0 || shelf?.next_offset != null) && <nav className="books-pagination" aria-label="Books pages">
        <Button disabled={!page} onClick={() => setPage(value => Math.max(0, value - 24))}>Previous page</Button>
        <Button disabled={shelf?.next_offset == null} onClick={() => setPage(value => shelf?.next_offset ?? value)}>Next page</Button>
      </nav>}
    </section>
    {reading && <Suspense fallback={<p role="status">Loading reader…</p>}>
      <Reader item={reading} returnLabel="Back to Books" onClose={closeReader}
        onFallback={() => handoff(reading, 'open', {app: 'calibre'})} onLocate={() => handoff(reading, 'locate', {confirm: true})}
        locateAvailable={reading.locate_available} externalActions={!packaged}/>
    </Suspense>}
  </section>;
}

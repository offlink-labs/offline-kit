# EPUB/MOBI reader contract and evidence

[Read a book](../knowledge/search.md#read-a-book) covers controls, saved progress
and recovery. This page retains implementation contracts and dated validation.

The full-screen reader keeps the catalog mounted. Returning restores its filters,
selected item, scroll position and focus.

## Offline delivery and source integrity

`frontend/vendor/foliate-js/PROVENANCE.json` pins revision
`78914aef4466eb960965702401634c2cb348e9b1`, the downloaded archive checksum,
vendored-file checksums and license sources. The source archive was 3,802,286
bytes. Foliate-js, zip.js 2.8.22 and fflate 0.8.2 notices are included in the
static bundle as `reader-notices.txt`. PDF.js is excluded from the reader build.
The build verifies vendored hashes before bundling. No runtime CDN or install
step is needed. `npm run build` builds the isolated renderer before the UI;
production builds continue through `scripts/build_ui.py` and its existing
Picomatch restrictions. The build review now binds the renderer build script,
engine and provenance manifest in addition to the existing inputs. No package
versions or glob restrictions changed.

The API only accepts catalog IDs, validates the mounted root and safe file
identity, limits transfer to 32 MiB, and rejects changed files. EPUB archives
are capped at 5,000 entries, 16 MiB per entry and 128 MiB declared expanded size.
These are defensive limits, not a guarantee against every malformed book.
Source files are read only. EPUB/MOBI reading does not add full-text catalog
indexing; the reader's search is scoped to the currently open book.

## Isolation

The authenticated UI passes book bytes by postMessage to a sandboxed iframe on
the other loopback hostname (`localhost` versus `127.0.0.1`, same port).
This separate origin permits foliate-js to access its own nested book frames
without sharing the parent app's origin. This implementation targets the
existing HTTP loopback deployment, not LAN or arbitrary HTTPS reverse proxies.

`/reader` exposes only the immutable renderer shell without authentication and
never grants a browser session. Book and state endpoints still require the
normal authenticated session; state writes additionally require same-origin
CSRF confirmation. The renderer cannot fetch app APIs: its CSP allows only
blob connections. CSP allows only the exact hashed engine script, blocks
remote assets, forms and plugins, and restricts ancestors to the loopback UI.
The parent checks both message source and renderer origin. Book scripts,
active embeds, forms, event handlers and remote resource attributes are removed
before rendering; CSP and the sandbox provide additional containment.

## Saved reading state

Progress, bookmarks and per-book appearance settings live in the existing
SSD-local `runtime/ui/state.sqlite`, never browser localStorage or the ebook.
State is keyed by a hash of path and file identity/version; moving or replacing
a book starts fresh rather than applying potentially stale positions.
The global memory-retention period applies (90 days by default); Delete memory
also removes reading state, with this listed in its confirmation. Reading
state is independent of the Auto-save conversations toggle. Returning to the
library waits for pending saves; failures offer retry or explicit close
without saving. An abrupt browser/process termination can lose the most recent
unsaved position (writes are debounced by 600 ms).

## Validation — 2026-11-24

- 12 reader API tests passed on a disposable SSD fixture.
- 9 UI-memory, 10 browser-session and 11 Picomatch guard tests passed.
- Clean offline dependency install, TypeScript and production build passed
  through the guarded build runner; no prohibited glob calls observed.
- Chromium browser flow passed with only original synthetic EPUB/MOBI books:
  reading, chapter navigation, keyboard paging, search, bookmarks, resume,
  appearance persistence, mobile layout, preserved category, Calibre fallback,
  Preview handoff and damaged-book recovery. External requests were intercepted;
  none occurred. Reader API access and access to the parent document were blocked.
- External app launches used test doubles. Actual Calibre/Preview launch behavior
  continues to use the existing signed-app handoff implementation.
- Broader web tests: all 45 now pass. Import assertions use the category-specific
  destinations; changed-mount assertions check the earlier session-validation
  rejection without weakening fail-closed behavior.
- Actual Safari 26.4 passed 11 reading-flow checks using the SSD production
  Python runtime and a disposable test page. See [Safari evidence](evidence/reader-safari/README.md).
  Real-world large, fixed-layout, encrypted-font and complex MOBI books remain
  unverified; the passing samples are synthetic reflowable books.

The final Chromium flow also passed against the SSD production Python runtime.
That runtime lacks the optional `httpx2` test dependency, so TestClient unit
checks used the host test environment; the production runtime was exercised
through the real HTTP/browser fixture. The local UI bundle was updated from
the verified clean offline build, the prior bundle backed up under
`runtime/reader-deployment-backups/`, and the loopback web service restarted.
Live health, Read catalog and UI smoke checks passed. No books were imported,
modified or downloaded for this deployment. No host reader apps were installed.

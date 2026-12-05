# Music architecture and data contracts

The catalog, local delivery APIs, persistent player and personal library are implemented. See [catalog behavior](CATALOG.md) and [release acceptance](RELEASE_ACCEPTANCE.md) for the verified scope.

## Existing integration points

| Existing source | Reuse and required adaptation |
|---|---|
| `frontend/src/App.tsx` | Conditional views and keyed Catalog remounts require playback to live above those lifetimes. |
| `frontend/src/Home.tsx`, `Catalog.tsx`, `Workspace.tsx` | Listen entry, Music category, Add files, item actions and index controls. |
| `packages/ui/src/`, `frontend/src/workspace-shell.css` | Shared tokens/components and responsive shell; add reserved player space. |
| `packages/contracts/category-formats.json` | Existing `knowledge/music` directory and extension lists; align import/discovery, but keep codec capability separate. |
| `src/offline_kit/web.py` | FastAPI registration, local authentication/origin/write checks, guarded `_item_file`, import and catalog endpoints. |
| `scripts/index.py` | SQLite migrations, FTS5, relative paths, size/mtime checks and hashes. Missing-file deletion and duplicate suppression need music-specific reconciliation. |
| `src/offline_kit/ui_memory.py` | Existing `runtime/ui/state.sqlite`, SSD-local state and mount checks. Extend ownership deliberately without inheriting chat retention accidentally. |
| `src/offline_kit/product/bridge.py`, `docs/product/SHARED_CONTRACTS.md` | Existing library/item identity and revision conventions; reconcile before defining track IDs. |

Implemented additions: `src/offline_kit/music.py` for service/API registration and `frontend/src/music/` for provider, player, queue, views and initial typed API contracts. Move shared cross-platform contracts into the existing contracts package when that scope is implemented. Avoid placing all logic in `web.py` or `Catalog.tsx`. Exact filenames are implementation decisions.

## Data ownership and stable identity

Use the existing `index/catalog.sqlite` for derived tracks, artists, albums, artist credits, artwork references and music metadata FTS. Use the existing product identity registry for durable music identity mapping/tombstones, and the existing UI-state database for playlists, favorites, history and playback state. No third database or separate service is needed.

MUSIC-01 selected the existing product-bridge identity registry and atomic persistence contract; the first slice reuses its UUIDs for the same music library. The resulting canonical reference includes library identity and an opaque track ID. Never persist absolute mount paths as identity or rely solely on the rebuildable integer `files.id`.

| Logical entity | Required invariants |
|---|---|
| Durable track identity | Library/root identity + normalized relative location maps to opaque track ID; survives derived catalog rebuild; retains missing entries. |
| Derived track | Canonical track ID, relative path, size, nanosecond mtime, optional hash, metadata, codec/container, duration and availability. |
| Artist/credits | Multiple artists with explicit role and order; normalized search name separate from display name. |
| Album | Deterministic grouping using album title, album artist and release/folder evidence; title alone cannot merge unrelated releases. Record exact rule and fixtures before implementation. |
| Artwork | Content hash, derived SQLite blob, MIME and dimensions; bound encoded bytes and decoded dimensions. |
| Playlist/item | Playlist ID and independently identified ordered items; repeated track IDs allowed. |
| Favorite/history | Idempotent favorite; history event/session key prevents retries from counting twice. |
| Playback state | Queue-item IDs and track IDs, active item, position, volume, shuffle traversal/history and repeat mode. |

Use foreign keys within each database where suitable, parameterized queries and bounded transactions. Cross-store references require application reconciliation, not assumed cross-database foreign keys. Never cascade-delete user state when derived metadata disappears.

Record schema versions and migration/recovery behavior using existing conventions. Persist durable identity before deriving catalog references; make replay/reconciliation idempotent after interruption. A rebuilt catalog resolves existing identity instead of minting replacement IDs. Failed reconciliation reports unavailable/unresolved references while preserving personal state. Test failure between writes to each store and backup/restore of the related stores together.

## Scan and import

Extend the approved music root and shared import workflow. Validate actual format independently of extension. Skip temporary/hidden staging files and unsafe symlinks; prevent traversal and loops. Use size and high-resolution mtime for incremental work; hash when required for changed content or rename reconciliation. Never merge copies by tags or hash alone. A rename retains identity only with a unique, confident match; ambiguity is reported.

The general index currently deletes absent rows and suppresses duplicates. Music must retain durable missing-track references, expose intentional copies and avoid inheriting those policies unintentionally. General reindexing must not break playlists. A failed, canceled or inaccessible-root scan cannot mark the library empty. Mark tracks missing only after successful enumeration of the relevant accessible root.

Run bounded background batches with one scan owner per library, job ID, progress, cancel and bounded errors. A scan generation/checkpoint separates partial work from successful missing-file reconciliation. Preserve existing catalog usability during scans and coordinate SQLite writers with the general indexer.

Extract tags locally; prefer embedded artwork, then safe local covers, then a placeholder. The kit uses macOS audio tools and bounded container readers. Installed FFmpeg tools are optional. Import stages temporary files, checks space/collisions, copies rather than moves, and finalizes atomically where supported. Cancellation cleans only owned temporary files.

## API and delivery

Follow existing same-origin authentication, CSRF/write checks, response/error conventions and loopback binding. New logical operations belong under `/api/music`; do not introduce permissive CORS, arbitrary filesystem parameters or external listeners.

| Operation | Contract |
|---|---|
| Tracks/albums/artists and detail | Stable IDs, bounded pagination, validated query/sort/filter; reuse existing pagination defaults unless a measured need justifies change. |
| Music search | Categorized metadata results referencing canonical track/album/artist IDs. |
| Global catalog search | Merge/project music metadata matches into canonical results without duplicate music/document entries; keep document RAG unaffected. |
| Track audio GET/HEAD | Ordinary 200, single-range 206, unsatisfiable 416 with `Content-Range: bytes */size`; suffix/open-ended ranges and correct MIME/length. Explicitly document multi-range behavior. |
| Artwork GET | Validated cached local image addressed by ID, never arbitrary path. |
| Scan start/status/cancel | Job ID, bounded progress/errors; coalesce or reject concurrent requests. |
| Import | Extend approved picker/upload workflow; per-file outcomes and cancellation. |
| Playlists/favorites/history/state | Validated bounded payloads, atomic playlist membership updates, repeated items, idempotency and explicit deletion semantics. |

Preserve descriptor-based, no-follow file access and root identity checks throughout streaming. A path check followed by an unguarded path reopen is insufficient. Reuse framework range behavior only if it preserves those guarantees; otherwise implement a tested range response over the safely opened handle. Stream bounded chunks, close handles on cancellation, and never buffer a whole audio file. Distinguish unknown ID, missing source, unavailable root, unsupported codec and read/decode failure. Metadata responses must not expose arbitrary absolute paths.

Do not put private queue/history/catalog metadata in service-worker caches. Playback/state endpoints follow existing sensitive-state no-store conventions. Review authentication for media-element GET/HEAD requests explicitly; do not weaken session protection to make playback work.

## Playback ownership

One application-level provider owns one audio element per app instance. Mount it outside conditional view rendering and Catalog keys. Views dispatch commands; UI follows actual media events. Persist on meaningful changes and throttled checkpoints, not every `timeupdate`. Restoring state never calls play automatically. Optional Media Session handlers route through the same service.

Cross-tab playback coordination is not promised by this initial scope. Define write-conflict behavior for multiple browser instances before enabling shared playback-state writes; a second instance must not silently corrupt playlist updates. At minimum use revision/conflict checks for ordered playlist replacement.

## Drive lifecycle

Existing server and UI-state guards pin a mounted root identity and reject changed mounts. Relative paths alone do not provide reconnection. Separate durable library identity from transient mount identity.

On removal: stop failed playback, retain in-memory queue/last observed position and loaded metadata, and preserve persisted state. Writes can fail because UI state is on the same SSD; disclose that the last checkpoint may precede removal. Do not claim exact restoration after abrupt process loss.

On reconnect: validate the approved library identity and path safety before reopening either store or audio. Reject an unexpected/replacement drive. A different absolute mount path must retain track/playlist identity. MUSIC-01 must choose and document either a controlled root rebind or a verified relaunch flow; never weaken existing mount guards. Both paths require an explicit Resume action and a real remount acceptance test. If relaunch is required, the UI must say so; seamless recovery cannot be claimed.

# MUSIC-01 discovery and integration decisions

Date: 2026-11-25. Discovery complete for the authorized first vertical slice. Full alpha acceptance remains open.

## Integration baseline

Use the existing `/Volumes/OFFLINE-KIT/offline-kit` checkout on `codex/epub-mobi-reader`, baseline commit `659682aa1b3a93ab438fb03d55de943f28a2e7f2`. It contains the reviewed UI, reader/repository changes and this specification, with substantial existing uncommitted work. This is an integration working tree, not a clean release snapshot. Preserve those changes; no branch switch, reset, commit, push or publication was performed for this slice.

The [approved concept](design/README.md) is now stored with the specification. Existing `packages/ui/src/primitives.tsx`, `Dropdown.tsx`, `offlink-tokens.css` and `frontend/src/workspace-shell.css` supply the visual components. The actual first slice uses placeholders when no artwork exists.

## Concrete decisions

| Area | Decision and rationale |
|---|---|
| Runtime | Existing React/TypeScript/Vite frontend and Python/FastAPI application; no new process, listener in production, or runtime dependency. |
| Content | `knowledge/music/`, shared Add files endpoint and existing copy/no-overwrite semantics. First slice accepts individual/multiple files; folder-picker import is deferred. Nested files copied directly into the music directory are discovered. |
| Durable identity | Reuse `metadata/product/identities.json`, its checkpoint, root lock, schema and atomic writer from `product/bridge.py`. A `knowledge/music` library holds UUID track IDs keyed by source ID when registered, otherwise relative path. This supersedes the proposed UI-database identity mapping: there is one product identity authority. |
| Derived catalog | Add `music_schema` version 1, `music_tracks` and a separate `music_fts` to `index/catalog.sqlite`. Reuse `scripts.index.db_connect`; generic file/chunk/FTS semantics remain unchanged. Metadata can be rebuilt from source plus durable identities. |
| Copies and renames | Copies at different paths receive distinct IDs. No automatic rename inference in this slice; the old path stays unavailable and the new path is distinct. Confident/manual rename reconciliation is a remaining MUSIC-02 gate. Same path after remount retains identity. |
| Albums | In the first slice, group by normalized parent-relative folder, using its name as album fallback. Top-level files use Unknown Album. Later tagged grouping must include album artist and release/folder disambiguation; title alone never merges releases. |
| Artist/tag scope | Unknown Artist and filename titles until the tag parser milestone. The initial verified playback format is uncompressed PCM WAV; other recognized formats remain cataloged with an explicit unsupported state and Library → All VLC fallback. No broad codec support claim. |
| Search | Dedicated music FTS queried through `/api/music/tracks?q=…`; Search renders a Music result group with explicit Play and context actions. `music_results=true` excludes already mapped music files from the generic `/api/catalog` result group. Default generic catalog behavior and Library → All file actions remain available. No audio bytes/metadata in document bodies or RAG. |
| Playback | `MusicProvider` wraps view lifetimes in `App.tsx`. One HTML audio element, actual media events, seek, pause/resume, previous/next and independently identified queue entries. No browser durable state. This slice's queue is session-only; navigation keeps it, reload clears it without autoplay. |
| Drive recovery | Fail closed on identity change. Reconnect and relaunch the service using the same approved library at its current path; do not automatically rebind mounts. Relative paths and the persisted registry retain IDs after relaunch. Reopen/select a song explicitly. Controlled hot rebind is deferred. |
| Personal state roadmap | Later playlists/favorites/history/playback state use existing `runtime/ui/state.sqlite`. Revision checks protect playlist replacement; queue items have their own IDs. Keep identity metadata separate from user-deletable activity. |

## Migration and consistency contract

Music migration version 1 is additive and idempotent. It creates derived music tables without changing `files`, deleting source content or changing generic index CLI behavior. A future unsupported music version fails closed. Durable registry entries are persisted before the derived transaction. If interrupted between stores, a later scan reuses the saved IDs. The derived transaction atomically upserts discovered tracks, reconciles missing availability and refreshes music FTS. Canceled, failed or inaccessible-root scans do not purge records; missing roots are not empty successful scans.

The identity registry retains tombstones and is limited by the existing 10,000-item-per-library product contract. Back up identity metadata alongside source content. Catalog deletion alone is recoverable through scanning; loss of both registry generations cannot promise identity restoration. An orphan checkpoint blocks automatic ID recreation. Existing export for the same `knowledge/music` library reuses the same IDs; exporting a different content root remains a distinct library under the existing contract.

Personal music state is not implemented in this slice. For the later migration, persist playlists/favorites until explicit deletion; listening history follows the global retention period and Clear listening history/Delete memory; Delete memory also clears resumable playback, while preserving playlists/favorites and durable identity. Reset settings must not erase collections. Update the owning privacy contract and controls together before enabling those writes. Queue snapshots must validate canonical IDs, finite positions and bounded membership; no autoplay after restoration.

## Implemented API contracts

All routes inherit existing browser-session, Host/Origin and no-store protections. Writes require the same-origin CSRF token. IDs, not arbitrary paths, identify playable files.

| Route | Behavior |
|---|---|
| `GET /api/music/tracks` | Optional `q` ≤200 characters, `offset` 0–10,000, `limit` 1–48 (default 24). Returns `items` and nullable `next_offset`. Includes unavailable records. |
| `GET /api/music/tracks/{id}` | Canonical metadata; 404 for unknown ID. |
| `GET /api/music/scan` | Current in-process job: ID, state, done count and bounded errors. No implicit scan. |
| `POST /api/music/scan` | 202 starts a background scan; 409 for concurrent scan. Limit 10,000 discovered files. |
| `POST /api/music/scan/cancel` | Cooperative cancellation; previous catalog is preserved. |
| `GET/HEAD /api/music/tracks/{id}/audio` | Guarded descriptor, regular same-device file, unchanged size/mtime. 200/full, 206/single range, 416/invalid or multi-range; suffix/open-ended ranges supported. 404 missing, 409 changed, 415 unsupported. Streaming reads at most 64 KiB per chunk and closes handles on completion/disconnect. |
| `PUT /api/library/files` | Existing import; `X-Library-Category: Music`, encoded filename and raw bytes; does not overwrite. |
| `GET /api/catalog?music_results=true` | Generic result group excludes mapped music paths; client combines it with canonical music results. Default false preserves existing clients. |

Track fields: `track_id`, `library_id`, `title`, `artist`, `album`, `album_id`, nullable `duration_ms`, `mime`, `playable`, `available`, `reason`. Actual decoder errors remain possible and must be shown by the player; a recognized extension is not a playback guarantee.

## Validation and known baseline failures

Before changes: `python3 -m unittest discover -s tests -v` ran 607 tests, with two failures and three errors. They were:

- Dependency audit: pre-existing `frontend/package.json` review binding mismatch.
- Regional maps: authentication expectation returned 200 instead of 401.
- Google Drive: local OAuth callback could not bind inside the sandbox.
- Map viewer remount: fixture expected a `ready` field absent from the response.
- UI recovery: fixture expected a `status` field absent from the response.

Baseline `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter` and the installed TypeScript compiler's `--noEmit` check passed. `make ui-build` passed using the existing verified offline build workflow; no dependency was added and no online install was performed. The full build's separate mitigation gate passed despite the older dependency-audit binding failure above.

See [slice acceptance evidence](SLICE_ACCEPTANCE.md) for post-change results and remaining release gates. Tests use a temporary fake SSD and original generated tones. Loopback fixture serving and the installed headless browser required sandbox escalation; no live app server was restarted or personal library scanned.

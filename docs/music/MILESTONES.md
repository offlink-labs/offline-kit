# Music milestones and acceptance

Updated 2026-11-25. The Music feature is implemented in the local integration checkout. Development verification and target-device release acceptance are tracked separately below. See the [release record](RELEASE_ACCEPTANCE.md) for reproduction steps.

| ID | Status | Verification |
|---|---|---|
| MUSIC-01 | Verified | [Discovery and baseline](DISCOVERY.md) records integration, identity, migration, privacy and recovery decisions. |
| MUSIC-02 | Verified | [Catalog checks](CATALOG.md) cover identity, incremental scans, format metadata, covers and recovery after an interrupted catalog transaction. |
| MUSIC-03 | Verified | Authenticated catalog, artwork and audio tests cover request bounds, byte ranges and unsafe paths. The [128 MiB streaming check](evidence/catalog-performance.json) verified the source hash and a 64 KiB maximum chunk. |
| MUSIC-04 | Verified on development Mac | Browser transport tests exercise playback, seek, reorder, shuffle, repeat, navigation and paused restoration. |
| MUSIC-05 | Verified in Chromium | [Browser checks](evidence/ui-acceptance.json) cover all five views, keyboard navigation, responsive layout, contrast and reduced motion. Assistive-technology observation remains a release check. |
| MUSIC-06 | Verified | Personal-library tests exercise conflicts, deduplication, retention, deletion and restoration after a catalog rebuild. [Browser checks](evidence/ui-acceptance.json) cover the user actions. |
| MUSIC-07 | Verified on development Mac | Import, search, native VLC handoff and [welcome sample](WELCOME_SAMPLE.md) checks pass. The [native disk-image test](evidence/remount.json) rejected replacement media and restored the original library at another mount point. Physical SSD handling on the M1 remains a release check. |
| MUSIC-08 | In progress | [Release acceptance](RELEASE_ACCEPTANCE.md) records development performance, codec, regression and integration checks. The user deferred final acceptance on the 8 GB M1 until that machine is available. |

## Acceptance matrix

| Scenario | Required evidence |
|---|---|
| Offline cold start | Network disabled, locally served assets, browse/search/play/seek licensed sample; request tracing shows no external music requests. |
| Navigation continuity | Play audio then visit Chat, Search, Library reader and Maps; same audio instance continues without restart or overlapping controls. |
| Import/discovery | File and nested folder copies, collisions, insufficient space and cancellation; originals unchanged; unchanged rescan creates no duplicates. |
| Identity/rebuild | Rebuild derived catalog, rename uniquely matched file, retain identical copies and ambiguous matches; stable playlist/favorite references. |
| Scan failures | Corrupt file, inaccessible root, enumeration error and interruption; no mass disappearance or state deletion. |
| Cross-store interruption | Fail between durable-identity and derived writes; replay converges without new IDs or lost state; related backup restore reconciles. |
| SSD removal/remount | Preserve loaded UI/queue, reject replacement drive, reconnect at different path via selected recovery flow, explicit resume only. |
| Range/security | GET/HEAD/200/206/416, suffix/open-ended ranges, declared multi-range behavior, invalid IDs, traversal/encoded traversal/symlink attempts and unauthorized origins. |
| Personal library | Repeated playlist/queue tracks, reorder without restarting active item, idempotent favorite/history, conflict handling and restart without autoplay. |
| Search | Tag-only song/album/artist matches in music/global search; one canonical reference; no audio metadata leakage into document RAG. |
| Accessibility | Keyboard controls/reordering, focus restore, labels, bounded announcements, supported themes, zoom and narrow layout. |
| Integrity/regression | Original audio checksums unchanged; existing indexing/import/search/reader/maps/chat and VLC handoff behavior preserved. |

Use tiny generated tones and synthetic metadata with documented provenance: tagged/untagged/corrupt files, multiple artists, same-title unrelated albums, multidisc order, artwork limits, Unicode filenames, unsafe symlinks and repeated playlist entries. Do not use commercial recordings. Development-only fixture-generation tools do not become runtime requirements.

## Format and performance gates

Target P0 formats: MP3, M4A/AAC, FLAC and PCM WAV. P1: Ogg Vorbis and Opus. AIFF/ALAC remain later compatibility candidates. Reconcile extension lists (including Opus) separately from codec support. Record exact container/codec/browser/OS combinations tested. Unsupported or DRM-protected files get a clear state; no DRM bypass or transcoding. Existing VLC compatibility is not browser playback evidence.

Acceptance targets include supported indexed audio starts under one second; warm metadata search p95 under 200 ms across 10,000 synthetic tracks; 10,000-record browsing does not freeze the UI; delivery never holds a complete audio file in memory. Report cold search separately, scan throughput on real-file fixtures, and memory on a representative large file. Record hardware, OS/browser, SSD, dataset, run count and measurement method. Missing hardware evidence leaves the gate open.

## Validation commands and release documentation

Before implementation, record the actual baseline using the repository's prescribed checks, including `python3 -m unittest discover -s tests -v`, `bash -n bootstrap.sh`, `make plan` and `make content-plan PROFILE=starter`, with fixtures/fake SSD where required. Run relevant focused tests and the documented frontend build after implementation; do not run destructive fixture work against user content. Exact commands and observed results belong in milestone evidence.

Release documentation must explain Add music/direct copy/scan, verified codecs, playback and queue semantics, playlists, privacy/history controls, VLC fallback, disconnected use and recovery. Include actual architecture/migrations, dependency licenses, sample attribution and acceptance results. P1 omissions require explicit release exceptions. No alpha-ready claim while critical security/data-loss defects or required hardware gates remain open.

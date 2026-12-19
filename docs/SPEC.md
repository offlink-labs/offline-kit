# OFFLINE-KIT — Product and Technical Specification

**Mapping amendment — accepted 2026-11-15:** [Maps requirements](maps/PRODUCT_SPEC.md) and [MAP gates](maps/MILESTONES.md) define the accepted future mapping scope. This amendment does not mark those capabilities implemented or change historical M4 acceptance.


**Status:** Proposed contract for spec-driven development  
**Version:** 1.0 / 2026-11-10  
**Repository:** `arelis-offlink/offline-kit-v0-20261124`  
**Primary platform:** MacBook Air M1, 8 GB unified memory, macOS 14+, external 500 GB SanDisk USB-C SSD  
**Canonical mount point:** `/Volumes/OFFLINE-KIT`

## 1. Mission and success criteria

OFFLINE-KIT is a reproducible, portable, offline-first workstation and searchable reference library. The Mac runs applications; the encrypted removable SSD stores project source, datasets, downloaded AI model weights, offline reference packs, content metadata, search indices and staged installers. The same resources should eventually be accessible from a Raspberry Pi/iPhone client without redesigning the content catalog.

**End-to-end success:**
1. Online setup downloads a selected small content profile directly onto the SSD, with no cloud accounts required for local use.
2. The machine is disconnected from all networks; `make offline-test`, `make search`, local chat, Python project execution and viewing downloaded documentation still work.
3. Repeating setup and syncing performs only needed work; an interrupted transfer can resume safely; no source content or user project is deleted or silently overwritten.
4. The catalog supports exact search and incremental updates for added, modified, moved and removed content, with inspectable provenance.
5. Rebuilding from a clean Mac is described honestly. Offline re-provisioning on a new Mac only succeeds if all signed installers, dependencies and platform-specific assets have been staged.

## 2. Scope and boundaries

**In scope, phased:** macOS bootstrap; offline Python and small Ollama models; manifest and profile-driven content acquisition; archive metadata and extraction adapters; local SQLite FTS search; offline citation/provenance; opt-in semantic retrieval; Git registry and safe management; a localhost FastAPI service serving a React + TypeScript browser UI built with Vite; integrity verification and test automation; curated knowledge sources across programming, general reference, medical, survival, travel/consular, translation, maps, OSS repos, and legally obtained entertainment.

**Out of scope for MVP:** native Ubuntu, cross-platform booting, universal binary portability, automatic 500 GB library mirroring, offline cloud model access, unauthorized paywall/DRM downloads, automatically trusted medical advice, autonomous Git merges/pushes, a production multi-user server, or full-text extraction from arbitrary formats.

**Core principles:**
- Offline by default for reading/searching/inference. Network operations must be explicit, visible and cancellable.
- Read-only planning before downloading and a bounded transfer budget with a useful estimate.
- The manifest and catalog store provenance and licenses; user-selected/third-party material is never treated as executable instructions.
- Downloads are atomic: .part staging, validation, then replace; preserve known-good destination on failure.
- No unreviewed remote-script execution; no hidden `curl | bash` apart from explicitly approved audited bootstrapping.
- No Git `reset --hard`, automatic force-push, auto-stash, or silent merge resolution.
- Indexes and derived AI output are disposable and reproducible; original source files are authoritative.
- Credentials and user-sensitive files remain out of logs, Git and index.
- Don't claim a binary archive is semantically searchable unless its format adapter is implemented.

## 3. User stories

| ID | User story | Acceptance criterion |
|---|---|---|
| U01 | Preview curated library packs | List/plan run fully offline, show source, license, size estimate/cap, destination and current status |
| U02 | Download a small starter kit | `make content-install PROFILE=starter` downloads to SSD; skips current assets; respects quotas |
| U03 | Update content later | `make content-update` checks freshness and conditional HTTP metadata, preserves existing files on failure |
| U04 | Resume downloads | Interrupted transfers resume when server supports correct HTTP Range; otherwise restart safely |
| U05 | Know whether files are valid | `verify` checks recorded hash, upstream publisher checksum when available, and flags unauthenticated hash separately |
| U06 | Search knowledge when disconnected | `make search Q=...` returns source paths, snippets and metadata without network |
| U07 | Add/delete/move documents | Incremental indexing reflects changed content, with no stale or duplicate results |
| U08 | Find a GitHub codebase offline | Repos are cloned and indexed; no arbitrary code execution on clone |
| U09 | Safely sync Git repositories | Clean matching branches fast-forward only; dirty/diverged projects are skipped/reported |
| U10 | Work on personal projects | Explicit stage/commit/push/merge per project; no unattended pushes |
| U11 | Ask local LLM about documents | Optional grounded local retrieval, citations and source-date warnings; graceful resource fallback |
| U12 | View offline content from a browser | Local dashboard supports search, filtering, provenance, open file and status; no external dependencies |
| U13 | Reuse on another device | Mount-path and device limitations are documented; architecture-specific components replaceable |
| U14 | Control local UI memory | Account-free local chat/activity retention is configurable, deletion is explicit, and cited SSD sources are never deleted as conversation memory |

## 4. Logical architecture

```text
[Mac CLI / Makefile / localhost browser]
              |
      [Content Orchestrator] ---- [Git Repo Manager]
         |        |                  |
 [Source Registry] |            [repositories/]
         |     [Download Queue + State]
         |        |
         v        v
     [raw content on encrypted SSD]
                   |
          [Extractor Registry]
      text / PDF / HTML / archives
                   |
           [Canonical Catalog]
      SQLite metadata + FTS5 index
          /                 \
 [optional embeddings]  [optional graph / GIS adapters]
          \                 /
         [Search + RAG API]
                   |
            [Local Ollama]
```

Existing files: `bootstrap.sh`, `scripts/library.py`, `scripts/content.py`, `scripts/index.py`, `scripts/repos.py`, `config/library-packs.json`, `config/repositories.json`, `Makefile`. Preserve their user-facing commands unless a change is explicitly versioned and documented.

### 4.1 Local browser UI and API delivery (M6)

The Mac-first UI is a React + TypeScript single-page application built with
Vite. Keep frontend and FastAPI source in tracked repository paths; FastAPI
serves the verified compiled bundle and local API from the same loopback origin.
Node/npm are build-time tools only. Runtime assets are local and include no CDN,
remote image, remote telemetry, hosted-AI fallback, or cloud synchronization. The
precise build, package, API, app-handoff, CSRF, cache-control, and offline
requirements are normative in [UI technical architecture](ui/TECHNICAL_ARCHITECTURE.md).

### 4.2 SSD directory ownership

- `config/`: version-controlled declarative source registry, profiles and schemas.
- `scripts/` and `src/` (future): version-controlled tooling.
- `knowledge/`, `maps/`, `media/`, `models/`, `datasets/`, `repositories/`, `projects/`: original assets; root Git repo ignores them.
- `index/`: derived SQLite catalog, download state and optional vectors/graphs; rebuildable.
- `cache/`, `runtime/`, `logs/`, `installers/`, `python/`, `bin/`: local operational assets ignored by root Git. `cache/uv/` is the offline Python package cache; `python/` is the SSD-managed interpreter store; `bin/` holds SSD-local launch shims; `installers/` holds staged, verified host-tool artifacts and their metadata.

Repository storage and acquisition use the existing `knowledge/repos/`, `repositories/`, and `projects/` roots and Git registry. Do not introduce a second repository root or search index. Repository lifecycle metadata extends the existing SQLite catalog. The detailed acquisition, snapshot exclusion, provenance, starter-pack verification, and lifecycle contract is [Repository library contract](REPOSITORIES.md); its implementation and alpha acceptance gates are [REP-01–REP-08](REPOSITORY_IMPLEMENTATION_PLAN.md). These are accepted requirements, not evidence that the full repository track is complete.

The Library's **Apps** category is the single place to review configured Mac app paths and staged app installers. Keep installed applications in macOS Applications directories. Keep installer files in `installers/staged/`; the catalog may reference a safe staged file directly and must preserve any provisioning metadata. Do not use `knowledge/apps/` as a second installer directory or copy artifacts there. Showing an installer never implies that its app is installed, verified, or safe to execute. Existing files under a legacy `knowledge/apps/` directory are left untouched; migration must be explicit and must not delete or overwrite them.
- `tests/`, `docs/`, `frontend/`: version-controlled tests, implementation evidence, UI source and user guidance.

Never create a nested Git repo as an accidental submodule. Each personal project belongs to its own Git repo.

## 5. Source and content contract

Content sources are registered, not discovered by unrestricted crawling. Support plugin types incrementally:

1. `direct_https`: direct downloadable file with HTTP range/resume and conditional fetch.
2. `git`: allowlisted repository via existing Git manager.
3. `kiwix_zim`: explicit Kiwix catalog selection; versioned download; compressed search through native Kiwix where possible.
4. `structured_feed`: CSV/JSON API snapshot, with extraction timestamp and source URL.
5. `manual_import`: user-authorized local files and DRM-free media.

Proposed canonical manifest record (new schema version; provide migration from existing `schema_version:1` `files` registry):

```json
{
  "id": "python-docs-3.12",
  "pack": "programming",
  "connector": "direct_https",
  "source_url": "https://docs.python.org/3.12/archives/python-3.12-docs-html.zip",
  "source_page": "https://docs.python.org/3.12/download.html",
  "destination": "knowledge/programming/python-3.12-docs-html.zip",
  "format": "zip",
  "version": "3.12",
  "estimated_bytes": null,
  "max_bytes": 40000000,
  "refresh_days": 120,
  "license": "Python Software Foundation License",
  "publisher_sha256": null,
  "index_policy": "extract_text",
  "enabled_by_default": true
}
```

Do not fabricate a publisher checksum. Local hashes are integrity checks after download, **not** authenticity proofs. Use ETag/Last-Modified carefully; servers can ignore or change them.

**Per-asset state fields:** content_id; source_id; local_path; download_status; bytes; local_sha256; publisher_sha256_verified (boolean); ETag; Last-Modified; retrieved_at; checked_at; source_version; license; error_text (redacted); retry_count. Store network/cache state atomically on the SSD. Avoid putting auth tokens in metadata.

**Lifecycle:** PLANNED -> DOWNLOADING -> VERIFIED -> EXTRACTED (optional) -> INDEXED. ERROR/STALE can be entered from appropriate states. Deletion/withdrawal of a source must never silently erase local user content.

**Allowed extension workflow:** new source adapter + schema + tests + fixture + documentation + content-license review. No broad automated scraping or dynamic link-following by default.

## 6. Search and index contract

**Phase 1:** SQLite file metadata and FTS5; deterministic, no network. Each record: stable content_id, source_id, original relative path, MIME/type, size, mtime_ns, SHA256 when computed, indexed_at, source URL, version, license, verification date, extract adapter/version, parse status/error, and text chunks.

**Incremental rules:** fingerprint by `(path, size, mtime_ns)` for quick scan; compute hash for changed/ambiguous files; use source id+content hash for deduplication; update inserts/FTS transactionally; record deletes and moves; interrupted indexing must not partially corrupt the catalog. A scan should avoid re-reading unchanged large files.

**Exclude:** symlinks escaping SSD, `.git` internals, venvs, caches, credentials, embedded sensitive information if detectable; never index secrets. Document the limits of automatic secret detection.

**Extraction adapters:**
- MVP: Markdown, plaintext, Python/SQL/JS/TS/YAML/JSON and HTML with size caps.
- Next: PDF text extraction using a maintained local library; Office docs where relevant; compressed archives by safe extraction; ZIM via Kiwix; GIS via spatial/geographic adapter; image/audio only with opt-in OCR/transcription.
- Preserve source/section/page coordinates in text chunks. Never pretend a binary filename-only index is complete content search.

**Search API (target):**
- `GET /health`: readiness, mounted SSD, index status, offline services.
- `GET /search?q=...&limit=20&source=...`: ranked snippets with provenance.
- `GET /sources`: configured sources and freshness.
- `GET /files/{id}`: metadata and safe local open action; defend against traversal.
- `POST /index`: starts an explicit local incremental job with status/cancellation.
- `POST /ask`: optional local model + retrieved text with citations, no network fallback.

Use pagination and resource limits. Default HTTP bind is `127.0.0.1`, not `0.0.0.0`; later LAN access needs authentication and explicit opt-in.

### 6.1 UI privacy and retention

The browser UI is account-free, with no cloud sync, hosted authentication,
analytics, remote telemetry, or third-party credentials. Local diagnostics and
explicit, previewed support-report exports use the same privacy boundary. UI chat/activity persistence,
the one global 90-day default retention control, deletion semantics, SSD-local
storage boundary, redaction, and M7 backup exclusion rules are normative in
[UI_PRIVACY_AND_RETENTION.md](UI_PRIVACY_AND_RETENTION.md). Browser storage is
limited to non-sensitive presentation preferences and the packaged launcher
credential described in that contract. Browsers may persist that credential
for session restoration; browser close is not logout. A cited source file is never
conversation-owned content and must not be removed by conversation or memory
deletion.

## 7. Offline AI

Ollama stores models on SSD; prefer 1B–3B quantized models on an 8 GB M1. Tests must confirm inference without Wi-Fi, no cloud fallback and no egress from the app when offline. Local retrieval should cite file path, section/page when available, file date, and source URL (informational, not fetch-required). If the source is missing or uncertain, say so; don't invent an answer.

Embeddings and graph extraction are **optional adapters**, not prerequisites to fast keyword search. Graphify should be used selectively for code and technically useful relationships; not all downloaded Wikipedia articles or maps.

## 8. Source-specific policies

- **Programming:** official downloadable version-matched docs; preserve version/license.
- **Medical:** WHO/ICRC and reputable sources only; show publication date and limits; never use generated text to replace emergency care.
- **Travel/consular:** U.S. State Department and official local agencies; each emergency number/embassy record must include country, source URL, verified_at, and stale warning; refresh before travel.
- **Maps:** raw OSM PBF is GIS data, **not** ready-to-use navigation; provide explicit conversion/rendering tools; ODbL attribution.
- **Wikipedia:** choose Kiwix mini/nopic ZIM versions, not automatic full archive; use Kiwix's own indexed search when available.
- **Translation:** Argos or equivalent with explicitly downloaded compatible language-pair models and local runtime.
- **GitHub:** clean, fast-forward-only reference updates; private projects have explicit writes, no force pushes.
- **Media:** only user-owned/legally downloadable DRM-free files; no automated streaming extraction.

## 9. Reliability, security and nonfunctional targets

- Idempotent setup and downloads; safe resume; per-file cap plus per-job budget, disk-free-space checks and progress reporting.
- Verified files replace previous copies only on success; incomplete files use temporary names. Interrupted work must be recoverable.
- Never block offline use because a remote service is unavailable.
- Root and destination paths must be resolved and confined to the mounted SSD; reject symlink escapes and traversal; refuse work if volume not mounted.
- Local SQLite DB with schema migrations and backup; avoid cloud dependencies for critical operations.
- User-friendly logs, statuses, errors and source provenance; no credentials in logs.
- Performance target: typical unchanged incremental scan should avoid content re-extraction; test a 10,000-file fixture and record timings rather than assert unmeasured throughput.
- Drive remains encrypted at rest and is safely ejected only after services are stopped; support crash recovery.
- Test against macOS arm64, Python 3.12+, limited RAM and no-internet conditions.

## 10. Compatibility and migration

### 10.1 Portable runtime and offline reprovisioning

The runtime is Mac-first, not container-first. Docker is optional for development or CI and is not required for normal offline operation. It does not replace the need for a compatible macOS host or signed host-tool artifacts. `.env` files provide configuration only and must not be represented as a dependency-management or portability solution.

The SSD is the source of truth for mutable runtime assets: pinned Python interpreters and package caches, locked project definitions, locally downloaded model weights, source data, installers, catalog state and rebuildable indexes. The Mac supplies macOS, Command Line Tools, application execution and hardware integration. Git, `uv`, Ollama and any editor may need host installation; ordinary macOS applications are not assumed to be executable solely from removable storage.

An offline reprovisioning claim requires all of the following to be present and verified on the SSD:

1. A machine-readable provisioning manifest for each required host tool, Python interpreter/package set and model.
2. Compatible staged artifacts identifying version, upstream source, license, architecture, supported macOS range and publisher signature or checksum evidence where available.
3. Lockfiles for Python projects and cached artifacts sufficient for `uv sync --offline --frozen` (or an equivalent locked, offline install).
4. A launcher that derives and validates the SSD root, keeps runtime paths on the SSD and binds local services to loopback by default.
5. An offline validation that checks the staged host tools, locked Python environment, local model inference and local search without network access.

Virtual environments and derived indexes are rebuildable rather than portable guarantees: mount paths, macOS versions and CPU architecture can make a copied environment unsuitable. Preserve the lockfiles, cached packages and original assets instead. Runtime example configuration may be version controlled only when non-secret; actual `.env` values must be ignored and baseline local operation must not depend on secrets.

Continue supporting `make plan`, `make setup-online`, `make setup-offline`, `make doctor`, `make library-*`, `make content-*`, `make repos-*`, `make index`, `make search` and `make sync-local`. If reworking the registry or database, provide migration script, dry-run plan, reversible backup and compatibility tests.

The spec is normative for new work, but does **not** imply the full feature list is implemented in the current repository. Track each milestone in `docs/IMPLEMENTATION_PLAN.md` and update status only with test evidence.

## 11. Definition of done per feature

A feature is done only with: working code; documented CLI/API behavior; local unit and integration tests; offline test (when applicable); safe failure and cancellation behavior; source/license information; no accidental network activity in read-only commands; and updated README/manifest. PR descriptions must include specific test output and any unverified live-source assumptions.

## Accepted mapping scope — 2026-11-15

L1 provides a compact offline worldwide overview using Protomaps/PMTiles with MapLibre; L2 adds independently installed regional detail; L3 adds separately installed geographic search, routing and other intelligence. P0 covers the desktop viewer, local style/glyph/sprite dependencies, regional package lifecycle and SSD discovery. P1 covers search and validated phone support. GPS/routing and terrain/knowledge features are P2.

The existing FastAPI loopback service will serve validated map assets and bounded byte ranges. Installed packages use `maps/packages/`; user imports use an explicit scan of `maps/imports/`. No implicit network requests, coordinate/query transmission or automatic large downloads are allowed. Package removal preserves shared dependencies, global context and saved user data. See [package contract](maps/DATA_PACKAGES.md).

Phone-local maps require verified local copies of every required asset. Pi/desktop-connected maps are a separate mode whose availability depends on that host; LAN exposure requires the existing explicit authorization and authentication boundary. Phone storage, lifecycle and random-access feasibility must be proved before advertising support; native fallback remains an option.

M4 OSM PBF/GeoPackage assets, `config/map-regions.json`, `make maps-*` and travel commands remain supported. Replacing them requires a documented migration and validated recovery. Source snapshots, package sizes, licensing, device performance and renderer seam behavior remain implementation gates.

## Responsive frontend amendment — 2026-11-18

[RWD-01 through RWD-05](ui/RESPONSIVE_REVIEW.md) define the accepted responsive
UI requirements for U12/U13. P1 covers compact phone/tablet navigation, visible
connection status and viewport-adaptive Chat. P2 covers phone detail and download
flows; both slices are implemented with synthetic browser evidence. The [responsive contract](ui/ACCESSIBILITY_AND_RESPONSIVE.md)
is normative. Desktop responsiveness does not satisfy mobile PWA, physical-device,
LAN authentication or storage-feasibility gates.

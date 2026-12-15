# Technical architecture and migration decision

## Desktop custom maps · December 9, 2026

The React area selector submits WGS84 west, south, east, north to the loopback service. Authenticated, CSRF-protected POST requests under `/api/maps/custom/` handle `estimate`, `download` and `cancel`. GET `status` returns the latest local job. No external fetch runs on startup or during viewing.

The extractor tries the current UTC day and up to four earlier daily Protomaps builds on 404. It reads only the fixed HTTPS origin, requiring HTTP 206, exact ranges and lengths, a stable strong ETag and total size. Later reads use If-Match. It resolves Hilbert tile IDs through v3 root and leaf directories, deduplicates payloads, combines adjacent ranges, rewrites the local directory and header, and samples gzip vector payloads. The SHA-256 is computed locally and checked again by the existing import installer. It verifies the copy, without authenticating the entire remote planet.

One active area job shares map admission control. The server permits 2,048 addressed tiles, 64 leaf requests, 384 payload ranges and 256 MiB of tile payload per selection. The output retains zoom levels 0 through the selected maximum. Status and estimates are transient. Completed files and the registry persist. See [storage and recovery](CUSTOM_AREAS.md).

**Earlier baseline:** Accepted target architecture. Compatibility and performance remain unproven.

## Target components

- **Shared web view:** React + TypeScript + Vite (reuse repository frontend decisions where applicable), MapLibre GL JS, Protomaps basemap style, PMTiles protocol adapter.
- **Desktop:** existing FastAPI loopback service exposes verified asset and byte-range endpoints, download jobs and catalog metadata. Never serve untrusted arbitrary filesystem paths. Support HTTP Range 206, Content-Range, Accept-Ranges, validators and cancellation; test random tile seeks.
- **Source content:** OSM-derived PMTiles map tiles, globally simplified overview + separately built regions. Local font/glyph, sprite, stylesheet and font-licensing inventory are part of pack dependencies.
- **Metadata:** versioned manifest/registry; SQLite for package state and optional FTS/geometry indexes. Distinguish maps from search and routing datasets.
- **MAP-05 desktop search:** verified gazetteer and regional places SQLite packages with FTS5 and optional R-tree. A bounded loopback search API reads installed indexes only; it returns stable IDs, coordinates, administrative context, source/snapshot, match type and coverage. The Maps UI centers the selected result in MapLibre. Search query text and coordinates remain local.
- **Mobile:** shared product vocabulary and UI where feasible; browser/PWA or native bridge subject to device findings. Never assume iOS Safari can open encrypted APFS SSD files by path.
- **Pi:** a trusted LAN/loopback map server may make SSD-backed PMTiles available to iPhone, but this is not true offline phone-local mode and is explicitly labeled.

## Data flow

`catalog -> preview -> user consent -> staged download -> checksum/license validation -> atomic install -> register -> MapLibre render`. Removing a pack unregisters it before deleting bytes, preserves shared dependencies and saved pins, and leaves independent layers intact. Updates stage a new version and atomically swap only after verification; never delete the last good package early.

MAP-05 adds `reviewed source -> reproducible index build -> schema/integrity/hash validation -> consented package install -> registry capability check -> bounded local query -> map selection`. The gazetteer can work with the global map alone. A regional places index is independently managed and may declare a specific package dependency. Catalog metadata search, M4 CLI lookup and Maps geographic search keep separate APIs and readiness labels. Define the exact endpoint/schema and measured resource limits in the implementation slice before claiming acceptance; preserve compatibility with shared capability contracts.

## Layer precedence

1. Query installed packs by geometry + zoom support.
2. Choose highest-resolution compatible pack for the requested tile; fall back to global.
3. Enforce one canonical label/style scheme and deterministic tile precedence.
4. Avoid unnecessary duplicate coverage storage. Record known overlaps; do not claim automatic deduplication before tested.

Proof of concept must demonstrate PMTiles over HTTP ranges and proper rendering with the global and one regional package. Explore whether style/source switching creates visible boundary seams; define a deterministic fallback if so.

## Repo migration policy

The accepted direction adds a Maps module alongside the delivered M4 workflow. Preserve `config/map-regions.json`, QGIS/GDAL source workflow, GeoPackage/GeoJSON test evidence and CLI `make maps-*` as the current contract. M4 raw PBF/GeoPackage assets should be reusable as input or reference where licensing and quality permit, but cannot be served directly as Protomaps tiles without conversion/build processing.

UI, mobile and unified-product plans now reference the accepted direction. Each implementation slice must identify exact files affected, compatibility guarantees and regression checks. Future production code can live in a Maps module in existing frontend/backend, with independent package library and route adapters. Retire legacy workflows only after verified migration plus explicit decision.

## Security/robustness

Validate manifest schemas, file paths, file signatures, size caps and checksums. Never run map-provided executables. Bound range-request concurrency/memory/cache. Reject corrupt/incomplete packs. Keep network opt-in; don't transmit coordinates/search queries to cloud services. Document backup/export for saved locations. Explicitly separate source attribution from publisher authenticity: a local hash verifies transfer against a known value, not that source was trusted.

## Feasibility gates

MAP-01: prove all assets local, tile seeks, attribution, renderer performance.
MAP-02: prove mixed packs, seam behavior, metadata integrity, deletion and recovery.
MAP-04: confirm Safari/WebKit storage durability, local file access, app lifecycle, range behavior, storage eviction and fallback architecture on actual devices.
MAP-05: prove installed-index-only results, multilingual and boundary accuracy, ambiguous-name handling, update/removal recovery, query/resource bounds and no external requests on the target desktop. Phone-local search needs MAP-04 device evidence.
MAP-06: routing profile size/performance and licensing before inclusion.

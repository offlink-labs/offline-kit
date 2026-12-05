# Mobile architecture and desktop separation

Status: proposed architecture. Repository inspected at b6e4349b421d68e45c086d4390db20b25df0f1e3.

## Existing implementation

The desktop UI uses React, TypeScript, Vite, and CSS Modules in `frontend/`. Python/FastAPI and the Mac runtime live under `src/offline_kit/`. The desktop server runs on loopback and serves compiled assets. Its design and privacy contracts are in [technical architecture](../ui/TECHNICAL_ARCHITECTURE.md) and [privacy and retention](../UI_PRIVACY_AND_RETENTION.md).

## Shared product boundary

Both apps implement the [UP-00 domain contracts](../product/SHARED_CONTRACTS.md) for identity, provenance, metadata search, capability and operation states. FastAPI/SQLite and browser persistence remain separate adapters. Shared frontend tokens/components follow [unified UX](../product/UNIFIED_UX.md); extraction is a focused compatibility change. No default LAN or cloud dependency is introduced. State transfer is a separate explicit integration, not catalog synchronization.

## Proposed mobile stack

| Concern | Choice |
| --- | --- |
| Application | React + TypeScript + Vite in apps/pwa/ |
| Styles | CSS Modules and CSS custom properties |
| PWA installation | Web manifest and vite-plugin-pwa with Workbox generateSW initially |
| Catalog/preferences | IndexedDB with explicit schema migrations |
| Opt-in file copies | OPFS, subject to device validation |
| Catalog filtering | Bounded title, filename, type and tag search |
| SSD selection | File input and webkitdirectory where available |
| Media | Native browser audio/video with supported codecs |
| PDF | Lazy-loaded bundled reader, library selected during implementation |
| Sharing | Web Share files with canShare checks and Files/export fallback |
| Google Drive | Google Picker, Google Identity Services and Drive API |
| Hosting | Private disposable HTTPS probe origin in MOB-01; production static HTTPS origin chosen at MOB-02 |

Pin compatible dependencies and lockfiles when implementing. Follow the repository's Node/npm conventions after compatibility checks. Build assets include fonts, icons, and reader code needed offline.

## Code and delivery boundaries

- Keep the desktop package, lockfile, build output, server and launch commands scoped to their existing locations.
- Create an independently buildable mobile package and lockfile at apps/pwa/ in MOB-02.
- Keep mobile build output under apps/pwa/dist and give its service worker a scope confined to its deployment path.
- Use separate future mobile build/validation jobs. Desktop/shared-runtime changes invoke desktop checks. Shared contracts invoke both contract checks.
- The proposed schemas/mobile format is an export interchange contract. The desktop SQLite index and source registries retain their existing formats.
- Share pure types, catalog validation, and design tokens only after examining both consumers. Extract shared packages in a focused PR when code reuse is real.
- Mobile caching of user-selected files is an explicit mobile contract. It does not alter the desktop browser-storage restrictions.

## Data flow

A future Mac exporter produces a catalog for each approved existing content root, using paths relative to that root. The PWA validates each catalog and associates entries with user-selected File objects using the [selection boundary](storage-and-content.md#ssd-selection-boundary). Multiple roots remain independently bound libraries; selecting the SSD volume root is not required. OPFS holds explicitly saved phone copies. IndexedDB tracks catalog versions, source bindings, copy state, and positions. File selection authority is renewed whenever the browser loses it.

Google Drive has its own provider boundary. Drive IDs and OAuth state stay out of the SSD catalog. A later provider abstraction should support catalog enumeration, explicit read, export capabilities, and availability without assuming all providers allow writes.

## Offline and update behavior

Precache the app shell and core assets. Load optional readers on demand and show whether they are ready offline. Never cache large content automatically through service-worker catch-all rules. Request persistent storage and report the result, while handling quota failure and eviction. An offline readiness label must reflect verified required assets.

Prompt before activating updates. Finish or cancel active imports and preserve user state before reload. Version application caches and make metadata migrations recoverable. Host changes require an explicit migration plan because browser storage belongs to an origin.

## Privacy and file safety

Process selected files locally by default. Show destination and bytes before cloud uploads. Keep OAuth tokens out of catalogs, exports, logs, and static bundles. Use least-privilege per-file authorization and clear credentials on disconnect. Render untrusted HTML as text or sandboxed content, constrain file paths, and validate catalog sizes and records before allocation.

The implementation must never invoke arbitrary SSD code. Browser API availability is capability-detected and validated on real devices.

## Accepted Maps integration — 2026-11-15

Use the shared Maps vocabulary and compatible renderer components where validated. Phone-local PMTiles need a proven local random-access adapter and storage lifecycle; desktop HTTP Range endpoints alone do not establish that capability. MAP-04 evaluates Safari, Chrome and Home Screen contexts and selects a native bridge/MapLibre Native fallback if browser storage/access is unreliable.

An optional authenticated Pi/desktop service is a separately enabled connected mode, not a default LAN dependency. Reuse relevant MOB-01 findings and UPI capability contracts. See [map-specific mobile architecture](../maps/MOBILE_INTEGRATION.md).

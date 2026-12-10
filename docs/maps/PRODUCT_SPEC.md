# Maps product requirements

## Worldwide custom areas · Mac preview · December 9, 2026

A user can choose a custom rectangle without a catalog match, with an offline place lookup or with coordinates. The viewer must show the frame, approximate extent, detail level and provider disclosure before online access. Each size check binds one edition, bounds and detail level for 15 minutes. Changes invalidate the displayed offer. Only explicit download and install consent starts the tile transfer.

Acceptance requires local archive validation, space for both copies plus 20 MiB, preservation of existing maps on failure, a visible install result and a cold restart with external traffic denied. Exercise cities on different continents, coordinate-only selection, cancellation, edition drift, excessive bounds and offline zoom. Search is limited to the packaged place index and separately installed indexes. Worldwide coverage describes geographic selection, with the limits in [Custom areas](CUSTOM_AREAS.md). Routing, automatic updates and full-planet downloads are out of scope.

**Earlier baseline:** Accepted product requirements (2026-11-15).

## Vision

Provide a Protomaps-inspired map that feels native to OFFLINE-KIT's calm parchment UI: users see the world offline immediately and add detail and navigation only when useful. The same conceptual product serves desktop Mac/SSD, Pi-hosted browser sessions, and iPhone, with explicit platform-specific limits.

## User journeys

1. **Explore the world without a network.** Open Maps, pan and zoom at overview detail, inspect countries/major cities, and receive a truthful "detail not installed" state beyond supported zoom.
2. **Download region.** Search/browse regions, preview coverage/zoom/bytes/license/update date, select detail level, approve transfer, pause/retry/cancel when feasible, and receive verification before installed status.
3. **Travel offline.** Find a downloaded city or POI, identify coverage, optionally grant GPS permission, and use available waypoints/routing only when requisite indexes are installed.
4. **Manage storage.** See exact on-disk footprint and overlap, delete a region without deleting global context or saved pins, choose what resides on phone versus SSD, and reinstall later.
5. **Bring external content.** Discover valid local PMTiles and companion manifests in `maps/imports/` through a user-initiated scan, distinguish trusted published packs from user imports, validate metadata before using.
6. **Link knowledge.** From a mapped place open locally indexed Wikipedia/Kiwix content where place linkage exists; no network lookup unless explicitly requested.

## Requirements

- MAP-P01: Global overview is usable offline after first successful installation; phone installation is opt-in and space-aware.
- MAP-P02: Consistent MapLibre vector rendering with offline glyphs, sprites, style assets and tile data; no hidden CDN dependency.
- MAP-P03: Region selection by hierarchy and bounded area where data source permits; detail/zoom decisions and estimated storage before download.
- MAP-P04: Region overlays select highest-resolution installed data, avoid duplicate labels and expose precise boundaries; no misleading false detail in uncovered areas.
- MAP-P05: Download/update/delete are explicit, cancelable and resumable where technically supported; never silently use cellular data.
- MAP-P06: Package provenance, source date, license, SHA256, version, integrity status, platform/format compatibility and coverage are recorded.
- MAP-P07: Search is clearly scoped: global gazetteer != downloadable street address or POI index.
- MAP-P08: GPS, routing, terrain and knowledge overlays are separate options, with graceful unavailable states.
- MAP-P09: All content survives app restart; indexes can be rebuilt without losing saved locations; no user bookmarks removed by package deletion.
- MAP-P10: Accessible keyboard/touch UI, visible attribution, light/dark extensibility, honest progress and storage reporting.
- MAP-P11: No auto-networking, location capture, or external query leakage on baseline offline operation.

## Launch scope

P0: L1 map viewer, map styling, documented global package, L2 package manager, desktop SSD discovery.
P1: Local search, iPhone storage/sync feasibility and tested implementation.
P2: Offline routing, terrain, hiking trails, advanced place-aware knowledge.

## Success metrics (targets, not measured)

100% of MAP-01 test sessions work with Wi-Fi disabled and all required assets locally available; installing/removing a region leaves the worldwide overview intact; all displayed downloaded-state claims match verified files; every network operation is user initiated and testable; memory/CPU and tile-seek performance are measured on an 8GB Apple Silicon Mac and supported iPhone models before shipping.

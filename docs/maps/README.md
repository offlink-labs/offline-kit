# OFFLINE-KIT Maps — accepted product direction

**Mac preview, December 9, 2026.** [Download a custom area](CUSTOM_AREAS.md) from the world map. The [product requirements](PRODUCT_SPEC.md) and [architecture](ARCHITECTURE.md) describe selection, transfer limits and offline acceptance.

**2026-11-22 update:** MAP-02 technical acceptance is complete for the tested r7 full-detail 8 GB M1 workload with a 32-tile cache and 1.3 GiB RSS gate. [Sign-off and evidence](../evidence/maps/map02/TECHNICAL_ACCEPTANCE.md). Redistribution and product release approval remain separate; older pending technical-status statements below are historical for this scope.

**Status:** Accepted product direction; MAP-01 implementation awaits target-M1 acceptance. MAP-02 has a hardened lifecycle prototype and three real candidate extracts visibly rendered in desktop Chrome from a disposable local catalog. A disposable browser check confirmed worldwide overview fallback during missing/corrupt Atlanta detail and successful rendering after restoring the archive. Cloudflare R2 is configured under `maps.offlinklabs.com` but its bucket is empty. Final hash-specific counsel clearance, source/component notices, network-isolated acceptance, seam review and target-device performance evidence remain open. **Accepted:** 2026-11-15, by product-owner instruction following review of PR #34.
**Decision:** Adopt Protomaps/PMTiles and MapLibre as the target for worldwide offline maps with three independently installable capability layers. Acceptance establishes the product direction; MAP implementation, device validation and release gates remain pending.

## Relationship to the current system

The existing M4 QGIS/GDAL conversion, region registry, CLI queries and travel records remain the implemented map baseline. This directory governs the accepted future Maps requirements; the core, UI, mobile and unified-product planning docs now link to this direction. Historical acceptance records remain evidence of their original scope. Existing data and commands stay supported until a separately recorded migration decision after validation. No MAP milestone is complete.

Planning choices adopted with this update: use the existing SSD `maps/` root with separate package and import directories; discover imports through an explicit scan; expose Maps through the Library/Browse Maps category and Home map action initially. See [package lifecycle](DATA_PACKAGES.md) and [delivery gates](MILESTONES.md).

**Current:** M4 provides reviewed OSM region data, QGIS/GDAL conversion, CLI place queries, and travel references, not a seamless interactive worldwide navigation map.

**Target:** A first-class Maps experience on desktop and phone, with a beautiful global basemap, optional detailed regions, and separately installable geographic intelligence.

## Reading order

1. [Product direction & UX](PRODUCT_SPEC.md)
2. [Architecture and migration](ARCHITECTURE.md)
3. [Map packages and storage](DATA_PACKAGES.md)
4. [Offline search and routing](OFFLINE_SEARCH.md)
5. [Mobile integration](MOBILE_INTEGRATION.md)
6. [Design principles](MAP_DESIGN.md)
7. [Licensing and source integrity](LICENSING.md)
8. [MAP milestones & acceptance](MILESTONES.md)

## Three layers

- **L1 Global basemap:** small, always-available world context (desktop default; phone optional), using Protomaps PMTiles and MapLibre. Country/city context must remain visible without regional packs.
- **L2 Detailed regions:** explicit opt-in country/state/city packs, finer zoom, streets/POIs; installed, updated and removed independently.
- **L3 Geographic intelligence:** place/address/POI search, GPS, routing, waypoints, terrain, and knowledge links; each capability independently selectable and testable.

## Product integration

Treat Maps as a first-class destination within the current Browse/Library/Search/Download design direction, not a replacement for the document/repo/media/AI toolkit. Reuse manifests, provenance, storage quotas, and cross-device catalog concepts when compatible. MAP milestones are a separate future track; MOB/mobile and M4/current milestones keep their existing meaning. The software AGPLv3 plan remains unchanged; third-party data carries its own license.

## Non-goals for initial pivot

No satellite imagery, turn-by-turn instructions, world-sized street-level data by default, implicit internet requests, mandatory GPS permission, replacement of existing M4 commands, or promises of on-device iPhone SSD mount. This decision does not claim shipped Maps functionality.

## MAP-01 implementation review

The [offline desktop overview](MAP_01.md) is implemented for review with development-M5 evidence. Target 8 GB M1 acceptance remains pending; MAP-01 is not yet marked complete. MAP-02's candidates now have desktop-browser render evidence and an empty R2 bucket is configured under `maps.offlinklabs.com`, but the milestone remains incomplete pending legal clearance, notices and full offline/device acceptance; see [MAP-02 evidence](../evidence/maps/map02/README.md). Other MAP milestones remain future work.

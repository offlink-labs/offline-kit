# Geographic intelligence (Layer 3)

**Status:** Accepted future capability scope; implementation pending; the existing M4 text/place lookup must not be described as equivalent to geocoding or navigation.

## Modular capabilities

1. **Gazetteer P1 (MAP-05):** Local country/city names, aliases, language, centroid and administrative hierarchy. Global search is bounded to the installed index and works offline.
2. **Regional POI/address search P1:** Build/search a separately licensed index; SQLite FTS5 plus appropriate geometry/R-tree where applicable. Surface region availability, sources, match quality and last-update time; no fabricated address coverage.
3. **Position P2 (MAP-06):** Optional GPS/geolocation via user gesture, permission and device support. On a laptop without GPS, show unavailable/approximate honestly, never infer precision.
4. **Routing P2:** Evaluate Valhalla versus lightweight offline engines and dataset formats; supports pedestrian/driving initially only if graph and profile installed. No routing claim without route graph, offline engine and tested device performance. Routes must not imply real-time traffic or road closure updates.
5. **Terrain/outdoors P2:** optional contours/DEM/trails, with source licenses and safety limitations.
6. **Knowledge overlays P2:** Link places to local Kiwix/Wikipedia or user records through stable identifiers where available, without remote calls or unverified matching.

## MAP-05 desktop delivery contract

MAP-05 may start while MAP-04 phone work is open. First deliver a verified local country/city gazetteer; then add independently installed regional address/POI indexes. The global index stores stable place IDs, canonical and alternate names with language tags, coordinates, country and administrative hierarchy, source snapshot and attribution. Regional records store their source/type, names and aliases, coordinates or bounded geometry, region/package ID and snapshot. Select reviewed sources and record exact licenses, build recipes, hashes and coverage before distribution. An index's presence does not establish complete address coverage.

Search only installed, verified indexes. Return bounded, deterministic ranked results with a place ID, display name, type, coordinates, covered region, source/snapshot, and match explanation (exact name, alias or partial match). Give exact and locality-aware matches precedence; resolve ambiguous names by showing their administrative context rather than silently choosing a location. Use FTS5 for text matching; add an R-tree or equivalent only where spatial filtering needs it. Bound query length, result count, work and memory, and treat index content as untrusted data. Selecting a result centers the existing map and opens its detail; it does not imply routing or street detail beyond installed tiles.

The Maps search control distinguishes **Cities and countries** from **Addresses and places in installed regions**. Show installed coverage and index date before a query, and label each result's coverage and source. Missing, corrupt, incompatible or stale indexes produce an explicit status and recovery action. An empty result says which indexes were searched and never suggests that an uninstalled region was searched. Catalog search remains a separate metadata search; M4 CLI place lookup remains available but does not count as MAP-05 geocoding.

Desktop acceptance needs known-place and multilingual-alias fixtures, duplicate-name/administrative disambiguation, boundary and no-data cases, install/update/remove and corrupt-index recovery, keyboard/screen-reader interaction, and a network-blocked request trace. Set numeric accuracy, latency, peak memory and disk budgets on the target 8 GB M1 before measuring; record dataset editions, index sizes, methods and failures. Phone-local search is a separate MAP-04-dependent claim and needs actual-device storage/lifecycle evidence.

## UX fallback examples

- Global map only: "Street detail isn't downloaded for this area."
- Gazetteer only: "City and country search available; install this region for addresses and places."
- Routing graph absent: "Map available offline; directions not installed."
- GPS absent or denied: "Location unavailable; continue browsing without location access."
- Stale data: "Offline data snapshot from [date]; verify conditions independently."

## Privacy

No location history by default, no background location tracking, no third-party geocoding calls, no automatic external search. Saved places and route history require explicit user action, local export and deletion controls. Provide clear attribution and limitations for emergency/hiking use.

## Acceptance principles

Measure search accuracy against known fixtures, multilingual aliases, boundary cases, and no-data regions. Confirm no network transmissions by blocking the network and inspecting requests. Bench routing CPU/RAM and graph storage on target devices before milestone acceptance.

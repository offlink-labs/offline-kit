# Third-party rights, attribution and integrity

**Status:** Preliminary counsel guidance recorded 2026-11-19; final hash-specific
written release approval and complete source-notice review remain pending.

## MAP-02 preliminary counsel guidance (2026-11-19)

The project owner relayed counsel's preliminary guidance: keep PMTiles for now;
continue with free, public regional downloads independent of app purchase; and
treat each regional archive as a **likely ODbL 1.0 Derivative Database** for
planning until counsel confirms the exact classification. This is a working
posture, not a final legal ruling or redistribution clearance.

Counsel recommends review of these exact archives, ODbL notices and
attribution, the complete source/component inventory for the pinned build,
and whether the full archive plus documented source/extraction recipe meets
the applicable ODbL §4.6 offer. Do not impose app terms or technical controls
that prohibit copying or redistribution of the map data unless counsel
confirms the arrangement preserves recipients' rights. Do not publish the
candidates or populate the production catalog before written hash-specific
approval.

The owner specified `offlinklabs.com` as the package service domain and
confirmed free public downloads independent of app purchase, with intended
user markets worldwide. Cloudflare R2 bucket `offlinklabs-map-packages`
(Eastern North America) is connected to active custom domain
`maps.offlinklabs.com`; Cloudflare DNS contains the R2 record. The bucket is
empty, so no archive or package URL is published. The Public Development URL
is disabled. CORS allows unauthenticated `GET`/`HEAD` from any origin and
permits `Range` requests for browser-based PMTiles reads; no authentication or
rate controls are configured. Cloudflare DNSSEC is active after the DS record
was entered at the Squarespace registrar on 2026-11-20. The object path
convention remains to be finalized. See the
[counsel brief](MAP_02_COUNSEL_BRIEF.md).

## Provisional MAP-02 package classification

For release planning, treat each distributed regional `.pmtiles` archive that
contains OSM-derived vector tiles as an **ODbL 1.0 Derivative Database**. This
is the working classification, now aligned with counsel's preliminary
guidance, but is not final counsel approval or permission to distribute the
current candidates. The files are queryable
vector-tile datasets; PMTiles readers retrieve individual tiles by coordinate,
and the PMTiles CLI can output individual tiles or create further extracts.
OSMF's Produced Work guideline says a published result intended to enable
extraction of the original data should be treated as a database. Protomaps
classifies its upstream basemap archive as an ODbL Produced Work; that is
relevant source guidance, but does not by itself resolve the classification
of the regional archives distributed by this project.

Before external hosting or catalog publication, obtain counsel's final written
decision against the exact pinned build, tile contents, intended use, and
archive hashes. Under the provisional Derivative Database posture, counsel
should specify the required license/notices, recipient rights, and whether the
archive itself plus the documented source and extraction recipe satisfies
the §4.6 access offer or an additional file/method offer is required. Retain
the exact source edition/snapshot, extraction command and bounds/zoom
parameters, tool version, source/output checksums and all component notices.
Preserve Natural Earth and other component terms separately where applicable.
If counsel changes the classification to Produced Work or another category,
record the rationale and resulting obligations. The production catalog stays
empty until written clearance, source-notice review, configured stable hosting
and the remaining MAP-02 acceptance gates are complete.

References: [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/),
[OSMF Produced Work guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline),
[Protomaps download guidance](https://docs.protomaps.com/basemaps/downloads),
[PMTiles concepts](https://docs.protomaps.com/pmtiles/), and
[PMTiles CLI](https://docs.protomaps.com/pmtiles/cli).

- OFFLINE-KIT original application source continues under its existing AGPLv3 plan; the accepted mapping direction does not relicense existing code.
- Protomaps code, basemap style assets, MapLibre libraries, OpenStreetMap data and derived tiles can have *different* license obligations. Confirm exact version/license and bundled asset rights before shipping. Protomaps implementation commonly uses BSD-3-Clause, map design elements may be CC0, and OSM-derived extracts implicate ODbL attribution/share-alike conditions. Do not assume all components or styles share one license.
- Display required OpenStreetMap/other source attributions in every map state, including fully offline mode; retain provenance in package manifests.
- For MAP-02 regional OSM-derived vector archives, use the provisional Derivative Database classification above for release planning. Counsel must confirm applicability, ODbL obligations, public use, notice and distribution requirements against the exact pinned build and package.
- Record publisher URL, source edition, extract date, build pipeline, content checksum, verified publisher signatures/checksums if available and commercial redistribution conditions before enabling source in a production download catalog.
- Never package unlicensed satellite imagery, proprietary POI APIs, restricted fonts, or incompatible third-party routing datasets.
- Hardware bracelet CAD remains a separate proprietary design matter; it is not covered by this Maps roadmap.

Upstream references to check at implementation time:
- https://protomaps.com/
- https://github.com/protomaps
- https://maplibre.org/
- https://www.openstreetmap.org/copyright
- https://opendatacommons.org/licenses/odbl/

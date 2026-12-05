# MAP-02 notice preparation — DRAFT / NOT APPROVED FOR DISTRIBUTION

Prepared from repository evidence and locally inspected candidate metadata.
This directory is a review packet, not a final license grant or legal opinion.
Do not publish these drafts as completed release notices.

## Concrete review packet — 2026-11-22

The [release-candidate packet](release-candidate/README.md) now contains per-archive notices, source and extraction records, official ODbL/CC-BY license texts, recipient/access terms and hashed planned notice locations. Exact build inputs and counsel approval remain unresolved; the completion gate stays false. Earlier preparation notes below are retained as history.

## Confirmed engineering context

- Free worldwide public downloads, independent of an app purchase.
- Planned host: Cloudflare R2, `maps.offlinklabs.com`, bucket
  `offlinklabs-map-packages`. Publication remains blocked.
- Exact candidates, hashes, bounds and zoom limits:
  `docs/evidence/maps/map02/release-plan.json`.
- Source: `https://build.protomaps.com/20261116.pmtiles`, schema 4.15.2,
  OSM replication timestamp `2026-11-16T04:00:00Z`.
- Source BLAKE3 recorded in the counsel brief:
  `a5b3a6ea7a0fdafb8469aa2c5801c82fbeac73adf69087dc521ca15b9f5add3b`.
- Tool: official PMTiles CLI 1.31.2. Release archive checksum recorded in brief:
  `40528f7f616fcbf91207cd48c8fc023d213f6d86c0cbf1f748732803d1880f3d`.

## Draft display attribution

“© OpenStreetMap contributors · Protomaps · Natural Earth. OSM data: ODbL 1.0.”

This is the existing starting line, not a complete approved component notice.
Reference links already recorded in project evidence:

- OpenStreetMap copyright: https://www.openstreetmap.org/copyright
- ODbL 1.0: https://opendatacommons.org/licenses/odbl/1-0/
- Protomaps data inventory: https://github.com/protomaps/basemaps/blob/main/LICENSE_DATA.md
- Natural Earth terms: https://www.naturalearthdata.com/about/terms-of-use/

Links alone are not asserted to satisfy offline notice or database-access duties.
No license text was fetched or reconstructed from memory for this preparation.

## Component inventory requiring confirmation

| Component | Local evidence | Unresolved work |
| --- | --- | --- |
| OpenStreetMap | All archives describe OSM-derived basemap layers | Final classification, exact notices, source/access obligation |
| Natural Earth | All archive descriptions name Natural Earth | Identify exact release/components used in this build |
| OSM-derived water/earth | Mentioned in previously reviewed upstream inventory | Pin build inputs, versions and notice requirements |
| ESA WorldCover landcover | Mentioned in upstream inventory, not enumerated by these archives | Confirm inclusion/version and exact attribution/license text |
| Tilezen country minzoom | Mentioned in upstream inventory | Confirm inclusion and applicable notice |
| Tangram POI icons | Default-style assets, distinct from regional tile data | Verify exact sprite build and software/artwork notices |
| Fonts, renderer, PMTiles software | Viewer dependencies, distinct from regional archive license | Carry existing pinned viewer/software/font notices into app bundle |

The upstream `main` inventory is not pinned to build 20261116. Archive metadata
reports layers `boundaries`, `buildings`, `earth`, `landcover`, `landuse`, `places`,
`pois`, `roads`, `water`, but cannot prove their full source/license inventory.
Do not treat a Planetiler metadata commit as a verified basemap source commit.

## Exact extraction commands (documentation only; do not run during M1 testing)

```bash
pmtiles extract https://build.protomaps.com/20261116.pmtiles atlanta.pmtiles --bbox=-85.3,33.0,-83.1,34.8 --maxzoom=12
pmtiles extract https://build.protomaps.com/20261116.pmtiles valencia.pmtiles --bbox=-1.8,37.8,0.8,40.9 --maxzoom=12
pmtiles extract https://build.protomaps.com/20261116.pmtiles portugal.pmtiles --bbox=-31.3,30.0,-6.0,42.2 --maxzoom=11
```

These document the recorded extraction parameters. Exact reproduction also
requires the same source bytes and tool; a dated URL alone does not prove that
its bytes remain immutable. Recompute SHA-256 and compare to the release plan.
Do not distribute a rebuilt archive under an existing digest/approval.

## Finalization checklist

1. Attach counsel's written decision for each exact hash: classification,
   permitted distribution, mandatory notices and any data/method access offer.
2. Pin the exact build input inventory and collect the authoritative license
   text/attribution for each included component, preserving provenance/hashes.
3. Decide whether these archives plus this recipe fulfill the required access
   offer; if not, identify additional data, delivery location and duration.
4. Approve recipient terms preserving permitted map-data use, copying and
   redistribution. Keep the app's software license separate from data licensing.
5. Produce approved per-release NOTICE, license texts and source/access files;
   record their hashes and immutable public URLs alongside archive metadata.
6. Verify offline in-app notices and public unauthenticated access before release.

All six checklist items are pending finalization; local preparation is not
counsel approval. The private M1 test package is not a public map release.

## Locally collected supporting material

`local-materials.json` records the local source path and SHA-256 of existing
map runtime, sprite, PMTiles, Protomaps, MapLibre/style-spec and glyph notices
copied into `local-materials/`. These are preserved source texts, not newly
authored licenses. The existing aggregate runtime notice was prepared for
MAP-01; its completeness against the present dependency lock still requires
review. The three `*-archive-metadata.json` files are fresh local CLI exports
from the exact candidate files. They support the recorded schema/layer facts;
they do not establish a complete data-source inventory or authorize release.

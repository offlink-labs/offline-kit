# Bundled map data notices

This notice accompanies the Offline Kit worldwide overview and gazetteer. These
datasets retain their own terms; the application's AGPL license does not replace
them. Keep this notice with redistributed map data.

## Worldwide overview

© OpenStreetMap contributors. The OpenStreetMap-derived data in `world.pmtiles`
is available under the Open Data Commons Open Database License, version 1.0:

https://opendatacommons.org/licenses/odbl/1-0/

Attribution and contributor information:
https://www.openstreetmap.org/copyright

The overview is a Protomaps basemap derived from OpenStreetMap and Natural Earth.
The pinned source is https://build.protomaps.com/20261206.pmtiles, with source
snapshot `2026-12-06T04:00:00Z`. Offline Kit extracts zoom levels 0–5 using:

```sh
pmtiles 1.31.2 extract https://build.protomaps.com/20261206.pmtiles world.pmtiles --maxzoom=5
```

`config/map-viewer.json` in the kit records the source, edition, extraction
recipe, asset revision and exact size/SHA-256 for each bundled overview asset.
In the kit archive this notice is also placed beside
`maps/packages/global-overview/world.pmtiles`.

When redistributing the database or adaptations, retain attribution and license
information and review the ODbL's share-alike and access requirements. Do not
describe the database as licensed solely under the application's software
license. When sharing rendered maps, retain visible OpenStreetMap attribution.
The license text controls; this summary is not a blanket clearance for every
possible redistribution.

## Natural Earth

Natural Earth's map data is public domain:
https://www.naturalearthdata.com/about/terms-of-use/

The bundled city/country index at
`maps/packages/gazetteer/natural-earth-5.1.2-5.1.1/places.sqlite` is derived from
Natural Earth populated places and country data. `config/map-gazetteer.json`
records the exact source URLs, hashes, edition, database hash and coverage.
The index does not contain complete addresses or points of interest.

## Glyphs, sprites and renderer software

Noto glyphs retain the SIL Open Font License 1.1 and copyright notice in the
overview's `fonts/OFL.txt`. Preserve that file with the glyphs.

Sprites retain the Mapzen MIT notice in
`frontend/dist/assets/licenses/Map-sprites-LICENSE.txt`. The overview's
`scripts/LICENSE.md` is a Protomaps software notice, not a license for the OSM
database. Renderer and other software notices are separately bundled under
`frontend/dist/assets/licenses/`; see the kit's `THIRD_PARTY_NOTICES.md`.

These notices concern the bundled artifacts. Optional custom map downloads and
later replacements require review of their own source, edition and terms.

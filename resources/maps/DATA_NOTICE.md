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

The Protomaps overview includes OpenStreetMap, Natural Earth and Daylight landcover.
The pinned source is https://build.protomaps.com/20261206.pmtiles, with source
snapshot `2026-12-06T04:00:00Z`. Offline Kit extracts zoom levels 0–5 using
`go-pmtiles` version `1.31.2`. The executable is named `pmtiles`; the version is
not a command argument:

```sh
pmtiles extract https://build.protomaps.com/20261206.pmtiles world.pmtiles --maxzoom=5
```

`config/map-viewer.json` in the kit records the source, edition, extraction
recipe, asset revision and exact size/SHA-256 for each bundled overview asset.
In the kit archive this notice is also placed beside
`maps/packages/global-overview/world.pmtiles`.

### Obtain the bundled machine-readable map

The complete `world.pmtiles` file delivered by this kit is already included at
`maps/packages/global-overview/world.pmtiles`. It is 15,057,755 bytes, SHA-256:

`3ee47d0c5a3daa80fae7d41994d88b4981e3458295425cc640b81771f053ec67`

To extract that file and its accompanying notice from the kit archive without
opening the app or using a network connection:

```sh
tar -xzf offline-kit-alpha6-rc2.tar.gz \
  offline-kit/maps/packages/global-overview/world.pmtiles \
  offline-kit/maps/packages/global-overview/NOTICE.md
shasum -a 256 offline-kit/maps/packages/global-overview/world.pmtiles
```

This is the complete bundled zoom-0–5 overview, not the full OpenStreetMap
planet database or the upstream zoom-0–15 archive. Its historical source URL
identifies provenance, not a promise of permanent upstream availability. On
2026-12-15 a bounded range request to that source returned HTTP 404. Retain the
bundled copy and its notice; do not replace the pinned source with a newer
snapshot while claiming the same checksum or edition.

When redistributing the database or adaptations, retain attribution and license
information and review the ODbL's share-alike and access requirements. Do not
describe the database as licensed solely under the application's software
license. When sharing rendered maps, retain visible OpenStreetMap attribution.
The license text controls; this summary is not a blanket clearance for every
possible redistribution.

## Worldwide landcover

© ESA WorldCover project 2020 / Contains modified Copernicus Sentinel data (2020) processed by ESA WorldCover consortium.

[WorldCover 2020 v100](https://doi.org/10.5281/zenodo.5571936) is licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
[Daylight Map Distribution](https://daylightmap.org/2023/10/11/landcover.html)
vectorized the data. Protomaps remapped classes, simplified polygons and
generated vector tiles. Offline Kit extracted zooms 0–5.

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

# MAP-02 regional archive licensing review

**Prepared:** 2026-11-20  
**For:** Project counsel  
**Purpose:** Request a written distribution decision for the exact regional
PMTiles candidates listed below. This is an engineering fact packet, not a
legal opinion or clearance to publish.

## Preliminary guidance received (2026-11-19)

The project owner relayed counsel's preliminary recommendation to keep
PMTiles, continue with free public downloads independent of an app purchase,
and treat the regional files as **likely ODbL Derivative Databases** for
planning until counsel confirms their classification. Counsel recommends
reviewing these exact hashes, retaining required ODbL notices and attribution,
determining whether the archive plus source/extraction recipe meets §4.6,
avoiding app terms that restrict copying or redistribution of map data, and
finalizing the exact source/component inventory. This is expressly preliminary
guidance, not the final written, hash-specific release approval requested
below. Counsel's preliminary note reports that the ZIP hashes match the
manifest; an independent local verification also confirmed each archive's
size and SHA-256 match the manifest.

## Final written decision requested

For each archive SHA-256 below, please document:

1. Whether the archive is an ODbL Derivative Database, a Produced Work from
   the original OSM database, a Produced Work from a Derivative Database, a
   part of a Collective Database, or another category. Please explain how the
   source build's classification and the regional extraction affect the
   result.
2. Whether the exact archive may be distributed through the proposed app and
   HTTPS package host worldwide. The intended audience is the general public;
   map-package downloads are free and independent of app purchase or
   subscription. Please identify any country-specific conditions or limits.
3. Required package, app and download-page licensing, attribution and source
   notices, and the form and location of any machine-readable database or
   alteration/method offer. In particular, please assess ODbL sections 4.2,
   4.3, 4.4, 4.6, 4.7 and 4.8 as they apply to this delivery design.
4. Whether the local install/viewer workflow, any account or host access
   controls, and any app terms impose restrictions inconsistent with the
   recipients' applicable ODbL rights. The app currently requires explicit
   user action to install a package and stores it locally on the user's
   mounted data volume; the complete archive is available to the local
   application for tile reads.
5. The source/component notices that must ship with each exact build, and
   whether any component needs a separate review or exclusion.
6. The exact release conditions that must be met before these candidates may
   be copied to stable hosting or added to the production catalog.

Please return a short written disposition tied to each package ID and hash.
If a candidate is not approved, specify whether it can be remedied by a
notice, license, alternate offer, rebuild, component removal or other change.

## Candidate archives

These are rectangular proof-of-size extracts, not exact administrative
boundary clips. The product coverage definitions and extent checks are in
[MAP-02 evidence](../evidence/maps/map02/README.md). The actual bounds must be
disclosed to users if a package is later released.

| Candidate / proposed coverage | Edition | Bounds (W,S,E,N) | Zoom | Bytes | SHA-256 |
| --- | --- | --- | ---: | ---: | --- |
| `atlanta-area-candidate` — Atlanta area | `2026-11-16-z12` | `-85.3,33.0,-83.1,34.8` | 0–12 | 18,118,312 | `5959ecbbe8aaf1f5febec0ef854b939f03e81ab165318c8a2db017e17ca559ff` |
| `valencia-area-candidate` — Valencia area | `2026-11-16-z12` | `-1.8,37.8,0.8,40.9` | 0–12 | 32,246,222 | `7d83d388bbf1876b10a83c7bb8442c4b1676642cca75d0b2047081daba1a943e` |
| `portugal-area-candidate` — Portugal, including islands | `2026-11-16-z11` | `-31.3,30.0,-6.0,42.2` | 0–11 | 43,270,835 | `bef8d959842e068ee092b12753ebd5f234290b0f43b1486aed629320a9c5d6b9` |

All three files were produced from the same upstream build and passed
`pmtiles verify`. Candidate files are not committed to the repository. The
binary archives are in the read-only [shared Drive folder](https://drive.google.com/drive/folders/13qecOGdfjn3kjC31l6LTpKgChVWUYfgr), in
[`MAP02-counsel-review-package.zip`](https://drive.google.com/file/d/19zNKzLwUnChVhi0uM8i5opL3lxU0GMOs/view). Verify
their SHA-256 values against this table before review. The working copies used
for engineering checks are temporary and should not be treated as the release
archive store.

## Source and build facts

- **Source:** Protomaps daily basemap `https://build.protomaps.com/20261116.pmtiles`
- **Source snapshot:** OSM replication time `2026-11-16T04:00:00Z`
- **Upstream schema:** Protomaps schema `4.15.2`; PMTiles v3 vector tiles
- **Source BLAKE3:** `a5b3a6ea7a0fdafb8469aa2c5801c82fbeac73adf69087dc521ca15b9f5add3b`
- **Extraction tool:** PMTiles CLI v1.31.2; the downloaded release archive was
  checksum-verified (SHA-256
  `40528f7f616fcbf91207cd48c8fc023d213f6d86c0cbf1f748732803d1880f3d`).
- **Recipe:** `pmtiles extract SOURCE OUTPUT --bbox=W,S,E,N --maxzoom=Z`;
  each candidate retains zooms 0 through its listed maximum. The exact
  package-specific arguments are represented by its bounds and zoom in the
  table above.
- **Source handling:** The full daily source is roughly 129 GiB and was not
  downloaded. The CLI extracted each rectangle using HTTP range reads.
- **Archive metadata checked locally:** `pmtiles show --metadata` on each of
  the three candidates reports Protomaps Basemap version `4.15.2`, description
  “Basemap layers derived from OpenStreetMap and Natural Earth,” and these
  nine vector layer IDs: `boundaries`, `buildings`, `earth`, `landcover`,
  `landuse`, `places`, `pois`, `roads`, and `water`. All three report the same
  layer list and source description. Their PMTiles metadata does not enumerate
  the component datasets per layer. Protomaps' public
  [data-license inventory](https://github.com/protomaps/basemaps/blob/main/LICENSE_DATA.md)
  documents OSM, OSM-derived water/earth and Natural Earth; it also describes
  ESA WorldCover-derived landcover, Tilezen-derived country minzoom values,
  and Tangram Icons for default-style POI symbols. That public inventory is
  not pinned to the exact source build. Please confirm which inputs are present
  in build `20261116`, any additional components, and the corresponding notice
  set before release.
- **Application renderer:** `@protomaps/basemaps` 5.7.2, MapLibre GL JS 6.18.0
  and PMTiles JS 4.5.0. The app layers regional vector tiles over the local
  global overview and serves package data from the user's local volume.

The project has provisionally labelled these candidate manifests `ODbL 1.0`
and marked redistribution review pending. That manifest text is an
engineering placeholder, not an independent license grant or legal
determination. The production catalog at
`config/map-package-catalog.json` is empty; no candidate has been published
or made available for user download.

## Owner-confirmed business and configured hosting (2026-11-20)

- **Regional data audience and price:** Public downloads, free of charge, and
  independent of any app purchase or subscription. A recipient does not need
  to buy the app to obtain the map data.
- **Project domain:** `offlinklabs.com`, specified by the project owner for
  this service.
- **Hosting provider/account:** Cloudflare R2 in the project owner's Cloudflare
  account (`derek.zhang.xi@gmail.com`). The zone's authoritative DNS is on
  Cloudflare; domain registration remains with Squarespace.
- **Bucket:** `offlinklabs-map-packages`, Standard storage, Eastern North
  America (ENAM).
- **Configured public origin:** `https://maps.offlinklabs.com/`, connected as
  an active R2 custom domain. Cloudflare DNS contains its R2 record and the
  custom domain reports Access Enabled. The bucket currently contains no
  objects. Therefore no candidate archive has a live downloadable object URL;
  object naming/path convention remains to be finalized.
- **Other exposure settings:** R2 Public Development URL is disabled. The
  custom-domain bucket has a CORS policy for unauthenticated browser reads:
  all origins (`*`), `GET` and `HEAD`, request header `Range`, response headers
  `Accept-Ranges`, `Content-Length`, `Content-Range`, `ETag` and
  `Last-Modified`, with a 3600-second preflight cache. No authentication, rate
  limits, or download controls have been configured. The intended model is
  free public downloads; please advise whether this public CORS policy or any
  other access/technical controls should change to preserve recipient rights.
- **DNSSEC:** Cloudflare's DS record was entered at the Squarespace registrar
  on 2026-11-20. Cloudflare now confirms `offlinklabs.com` is protected with
  DNSSEC. The active DS record is:
  `offlinklabs.com. 3600 IN DS 2371 13 2 68EF4ED2A9F5809CC417876C2CFFA781969B759F1305BEE77E54508366739EE4`.
  Squarespace's DNSSEC panel displays the matching key tag, algorithm, digest
  type and digest.
- **Deployment status:** Hosting provider and public origin are configured,
  but no map package is published. The empty bucket is intentionally not
  populated until written, hash-specific counsel clearance and MAP-02 release
  acceptance. Do not treat `https://maps.offlinklabs.com/` by itself as an
  archive URL or as evidence that candidate downloads are available.
- **Application business terms:** The application code is planned under
  AGPL-3.0-only, but the repository and v1.3.0 release are currently private.
  The app's price or other monetization model has not been decided. The
  regional data will remain free and publicly obtainable regardless of any
  later app price.
- **Intended user markets:** Worldwide. Initial content coverage is Atlanta
  metro, Valencian Community, and Portugal including the Azores and Madeira;
  coverage locations do not limit the intended user markets.

Please assess the confirmed free/public data model, intended worldwide user
markets, and configured Cloudflare R2 delivery design, and identify any legal
conditions on the provider, endpoint, access controls, or operational terms.
The bucket is empty; no candidate is publicly available yet.

## Distribution and use details

The intended product workflow is for a user to review package coverage,
zoom, storage and license information; explicitly install a selected package
from a future stable HTTPS host; and use the local archive for offline map
detail. The archive is stored as a file on the user's mounted data volume.
The app has no production regional catalog. The R2 bucket is configured but
empty, so the app has no downloadable production package URL today.
Package files are stored locally as complete archives and the app reads them
for map tiles. Whether the current user interface explicitly offers export or
copy is not yet documented; counsel should assess recipients' practical access
to the archive file and any terms applied to it.

## Licensing context to assess

The Open Data Commons ODbL defines a Derivative Database to include a database
based on another database, including an alteration or extraction of a
substantial part. Its conditions distinguish conveying a database, publicly
using a Derivative Database, publicly using a Produced Work, and offering
access to a Derivative Database. The exact consequences depend on the
classification and distribution/use facts; see the controlling
[ODbL 1.0 text](https://opendatacommons.org/licenses/odbl/1-0/), especially
sections 4.2–4.8.

OSMF's [Produced Work guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline)
says the analysis turns in part on whether a published result is intended to
enable extraction of original data. PMTiles is a read-only, coordinate-addressed
tile archive; readers can fetch portions of the archive and the PMTiles CLI can
output a tile or create a smaller regional archive ([PMTiles concepts](https://docs.protomaps.com/pmtiles/),
[CLI](https://docs.protomaps.com/pmtiles/cli)). Those technical capabilities
are facts for counsel to consider, not a conclusion that the legal test is
automatically met.

Protomaps describes its full basemap download as an ODbL Produced Work and
recommends mirroring rather than hotlinking ([download guidance](https://docs.protomaps.com/basemaps/downloads)).
Its [data license inventory](https://github.com/protomaps/basemaps/blob/main/LICENSE_DATA.md)
identifies OpenStreetMap and OSM-derived water/earth data as ODbL, Natural
Earth as public domain, and also documents other inputs that may be present
depending on the layers used. Counsel should assess the exact `20261116`
build and these regional outputs; the provider's classification of the full
archive does not by itself answer the classification or conditions for this
project's extracted files.

The map UI currently displays “© OpenStreetMap contributors · Protomaps ·
Natural Earth” and identifies OSM data as ODbL. The exact component/license
inventory for the selected source build and rendered layers has not yet been
independently frozen as a release notice set. Please specify the notices and
license files required in the archive, app and package listing, and confirm
whether the metadata findings above are sufficient to identify all embedded
data components.

## Proposed written disposition record

Please complete one entry for each package, or explain why one decision covers
all three hashes.

| Field | Counsel's determination |
| --- | --- |
| Package ID and SHA-256 | |
| Classification and reasoning | |
| Approved for proposed distribution? (yes / no / conditional) | |
| Database license and recipient rights | |
| Required attribution and source/component notices | |
| ODbL §4.6 offer required? If yes, what exact files/method and where/how available? | |
| App/host terms or technical access controls to change | |
| Permitted markets and audience/use limits, if any (owner intends worldwide availability) | |
| Does the confirmed free/public model or proposed domain hosting require changes? | |
| Release conditions and required evidence | |
| Counsel reviewer and decision date | |

## Release gate after counsel response

Do not populate the production catalog or publish the candidate archives until
the written disposition approves the exact hashes and all stated conditions
have been implemented. Then preserve the approved notices/license materials,
re-verify each archive hash, upload the approved objects to the configured
R2 bucket with any required access offer, and have the final catalog manifest
and user-facing terms checked against counsel's decision. MAP-02 still has
separate offline, recovery, seam, performance and device acceptance gates documented in the
[evidence record](../evidence/maps/map02/README.md).

# MAP-02 lifecycle prototype evidence

**2026-11-22 update:** MAP-02 technical acceptance is complete for the tested r7 full-detail 8 GB M1 workload with a 32-tile cache and 1.3 GiB RSS gate. [Sign-off and evidence](TECHNICAL_ACCEPTANCE.md). Redistribution and product release approval remain separate; older pending technical-status statements below are historical for this scope.

**Result:** Lifecycle prototype verified with synthetic fixtures and real-candidate local recovery rehearsals. Three exact candidate archives have development-Chrome browser-isolation and bounded seam/label evidence. **MAP-02 is not accepted or complete.** Production catalog remains empty; physical-device/network-disconnection acceptance, coverage-transition review and legal/source-notice clearance remain open. See the dated follow-ups below for current results; earlier sections retain historical findings.

## Implemented in this slice

- Read-only package preview fields: coverage bounds, zoom range, bytes, required free space, edition, license, attribution and snapshot date.
- Explicit consent required for installation and removal.
- HTTPS-only transfers, declared-size limit, SHA-256 verification and PMTiles header validation before activation.
- Staging and registry updates that preserve the previous edition on an invalid update; per-region removal leaves the global overview and unrelated user data alone.
- Checks report modified installed archives as corrupted. Storage paths reject symlinks and use the existing mounted-root identity guard.
- Separate `config/map-package-catalog.json`; existing `config/map-regions.json` and M4 GeoPackage CLI remain unchanged.

The production catalog is intentionally empty. Candidate snapshots, rectangular bounds, measured sizes, build recipe and hashes are recorded below. Candidate bounding-box containment is now verified for the proposed Atlanta, Valencia and Portugal coverage definitions; the extracts remain rectangular proof-of-size windows, not boundary-clipped packages. Redistribution licensing is not approved, so candidate outputs are not production packages.

## Follow-up hardening and source review (2026-11-18)

The lifecycle now creates a unique staging file, opens it without following
symlinks for the default transfer, verifies that the staging inode remains the
same through transfer and checksum validation, rejects malformed/ambiguous
catalog entries and validates installed manifest size/hash fields before use.
Startup reconciliation adopts a verified package promoted before a crash,
restores or finishes a removal interrupted around the registry update, cleans
known stale partial transfers and preserves unknown files. Transfers run as
jobs with byte progress and cancellation; removal is rejected while the same
package has an active transfer. Cancellation is not resumable.

The disposable fixture suite now includes staging-symlink, interrupted
transfer cleanup and recovery, insufficient-space, duplicate-ID,
malformed-metadata, progress/cancellation and saved-user-data preservation
cases. The install panel exposes progress and cancellation. Installed
regional archives can now be served through a hash-verified, allowlisted,
bounded Range endpoint and selected as a MapLibre detail overlay. The global
overview remains underneath as fallback. The code path has synthetic HTTP
Range coverage. A disposable integration run installed all three real candidate
archives into a temporary root, verified each manifest hash, and fetched a
32-byte HTTP Range from each archive (206 responses). A headless browser run
also fetched regional PMTiles ranges, but the map did not reach its ready/idle
state; rendered detail and seam behavior are therefore still unverified. A
follow-up browser run used the complete pinned MAP-01 assets and the three
installed candidate packages in a disposable root. The map status endpoint
returned ready and both global and regional archives returned valid `206`
Range responses, including directory and tile reads. The map still did not
emit its idle/ready event or show a verified rendered-detail state. The
temporary app also returned `503` for unrelated home/catalog routes because
its disposable root has no catalog database. The earlier capture therefore
was not evidence of a MAP-02-only renderer defect; visible rendering remains
unproven and needs focused diagnosis.

Source research identified a possible reproducible pathway: pin one Protomaps
v4 daily build and use the matching PMTiles CLI to extract bounded regions.
This keeps all three regions on one schema/style family. See the provider's
[download guidance](https://docs.protomaps.com/basemaps/downloads),
[PMTiles extract command](https://docs.protomaps.com/pmtiles/cli),
[data license notes](https://github.com/protomaps/basemaps/blob/main/LICENSE_DATA.md),
and [build recipe](https://github.com/protomaps/basemaps/blob/main/README.md).
The provider describes its basemap as an ODbL Produced Work with OpenStreetMap
attribution and discourages hotlinking; [Protomaps download guidance](https://docs.protomaps.com/basemaps/downloads)
recommends mirroring in owned cloud storage. [OSMF attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines)
requires readable OpenStreetMap attribution and a clear indication that the
data are available under ODbL; linking the attribution to the copyright page
is an accepted way to expose the license details. [OSMF's Produced Work guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline)
says classification depends in part on whether the distributed output enables
extraction of the source data. Because these vector PMTiles archives are
queryable database files, their redistribution treatment remains unresolved;
the upstream provider's classification alone is not recorded as legal
clearance. [Natural Earth states its data are public domain](https://www.naturalearthdata.com/about/terms-of-use/),
but the exact component/source notices in the pinned Protomaps build still
need to be included in a distribution review.
The official PMTiles CLI was downloaded to a temporary directory and its
release archive checksum and version were verified. Its `show` command
confirmed the selected daily build's PMTiles v3 format, vector tiles, clustering,
and v4 schema metadata. This pathway was exercised with candidate bounding
boxes using build `20261116` (OSM replication time `2026-11-16T04:00:00Z`,
Protomaps schema `4.15.2`). The temporary outputs are in `/private/tmp`; each
PMTiles file passed `pmtiles verify` and its metadata matches the requested
bounds and zooms. These are rectangular proof-of-size windows, not reviewed
administrative boundaries or installable production packs.

| Candidate window | Bounds (W,S,E,N) | Zoom | Size | SHA-256 |
| --- | --- | ---: | ---: | --- |
| Atlanta area | `-85.3,33.0,-83.1,34.8` | 0–12 | 18,118,312 bytes | `5959ecbbe8aaf1f5febec0ef854b939f03e81ab165318c8a2db017e17ca559ff` |
| Valencia area | `-1.8,37.8,0.8,40.9` | 0–12 | 32,246,222 bytes | `7d83d388bbf1876b10a83c7bb8442c4b1676642cca75d0b2047081daba1a943e` |
| Portugal area, including islands | `-31.3,30.0,-6.0,42.2` | 0–11 | 43,270,835 bytes | `bef8d959842e068ee092b12753ebd5f234290b0f43b1486aed629320a9c5d6b9` |

## Selected product coverage and budgets

For the MAP-02 first demonstrator, use these definitions: Atlanta means the
Atlanta Regional Commission's 11-county Atlanta Region; Valencia means the
Valencian Community (Alicante, Castellón and Valencia provinces); Portugal
means mainland Portugal plus the autonomous regions of Azores and Madeira.
The user directed completion of the documented MAP-02 steps on 2026-11-18;
these already documented definitions are selected for that work. The packages
remain rectangular PMTiles cutouts with context beyond the administrative
boundaries, so the UI and catalog must disclose the actual bounds and must not
claim exact boundary clipping. Sources: [ARC regional definition](https://atlantaregional.org/about-arc/about-the-atlanta-region/),
[Generalitat Valenciana map of its three provinces](https://descargas.icv.gva.es/dcd/01_cartografia/tematica/CA350/castellano/CA350_Municipal_cast.pdf),
and [Portugal's territorial organization](https://transparencia.gov.pt/en/portugal-e-o-territorio/conhecer-o-territorio/organizacao-do-territorio/).

Keep the candidate zoom ceilings at z12 for Atlanta and Valencia and z11 for
Portugal. Set a 100 MB maximum download per regional package; the candidates
are each below that limit, and Portugal z12 was rejected by the recorded
estimate. The extent checks below confirm each defined region lies within its
candidate rectangle using authoritative boundary data. These are documented
product definitions and engineering budgets; they do not resolve the still-open
data redistribution review or make the current rectangular extracts production
packages.

### Atlanta extent check (2026-11-18)

The Atlanta candidate rectangle was compared with the union of the 11 counties
named by ARC: Cherokee, Clayton, Cobb, DeKalb, Douglas, Fayette, Forsyth,
Fulton, Gwinnett, Henry and Rockdale. Geometry came from the U.S. Census
Bureau's 2025 TIGER/Line county shapefile (`tl_2025_us_county.zip`, SHA-256
`9c6e9d9076abce2670d1de255de3710c35ecca00a7005d88e012dec52d95f763`),
filtered by Georgia FIPS `13` and those county names. The 11 features had union
bounds W,S,E,N `-84.911059,33.256500,-83.799104,34.412590`. The candidate
rectangle `-85.3,33.0,-83.1,34.8` contains those bounds, with at least
approximately 0.39° west, 0.26° south, 0.70° east and 0.39° north of extent
margin. This verifies bounding-box containment for the county-based ARC
definition; the rectangular PMTiles cutout is not an exact administrative
boundary clip. Source: [2025 TIGER/Line county
shapefiles](https://www.census.gov/cgi-bin/geo/shapefiles/index.php?layergroup=Counties+%28and+equivalent%29&year=2025).

### Valencia and Portugal extent checks (2026-11-18)

The candidate rectangles were checked against Eurostat GISCO NUTS 2024
1:1-million GeoJSON boundaries in WGS 84 (EPSG:4326). GISCO describes NUTS 0
as usually corresponding to national boundaries and NUTS 2 as basic regions;
the Valencian Community is ES52 at NUTS 2, and Portugal is PT at NUTS 0. The
Portugal NUTS 0 feature includes the national territory, including the
Azores and Madeira, consistent with the Portuguese government's description
of the country's mainland and autonomous island regions. Sources: [GISCO NUTS
datasets and levels](https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/territorial-units-statistics),
[GISCO NUTS 2024 files](https://gisco-services.ec.europa.eu/distribution/v2/nuts/nuts-2024-files.html),
and [Portugal territorial organization](https://transparencia.gov.pt/pt/portugal-e-o-territorio/conhecer-o-territorio/organizacao-do-territorio/).

| Coverage definition | Source feature | Source file SHA-256 | Official bounds (W,S,E,N) | Candidate bounds (W,S,E,N) | Candidate margin (W,S,E,N) |
| --- | --- | --- | --- | --- | --- |
| Valencian Community | NUTS 2 `ES52` | `d59fe1bfdf2c279b6854040ae4d6da565d0bcdb728d9469d5e123f25a67493f1` | `-1.528067,37.844134,0.690935,40.788241` | `-1.8,37.8,0.8,40.9` | `0.271933,0.044134,0.109065,0.111759` |
| Portugal, including Azores and Madeira | NUTS 0 `PT` | `a4bd4c6f61943e8b76e0286adf1074137dd0a3eee2896088d9b4e22d567272b5` | `-31.267719,30.031519,-6.189352,42.154419` | `-31.3,30.0,-6.0,42.2` | `0.032281,0.031519,0.189352,0.045581` |

The source files were `NUTS_RG_01M_2024_4326_LEVL_2.geojson` and
`NUTS_RG_01M_2024_4326_LEVL_0.geojson` from GISCO's official distribution
service. Feature bounds are the union of each selected geometry. For each row,
the candidate contains the complete official feature extent. Portugal's
western margin is the tightest at about 0.032° (roughly 2.8 km at that
latitude), so preserve the candidate west bound if regenerating the extract.
The one-off calculation used GeoPandas 1.1.3 and Shapely 2.1.2 to select
`NUTS_ID == ES52` or `NUTS_ID == PT`, union each selected geometry and compare
its WGS 84 bounds to the candidate W,S,E,N values.
These checks establish extent containment only: they do not prove tile-by-tile
data completeness, clip tiles to political borders or validate cartographic
quality. GISCO states that specific download provisions apply; check those
provisions and required credit before distributing boundary geometry or a
derivative boundary layer.

### Redistribution review outcome

**Working release posture: treat the regional OSM-derived vector `.pmtiles`
archives as likely ODbL 1.0 Derivative Databases. Status: not cleared for
distribution; the trusted catalog remains empty.** PMTiles is a
queryable vector-tile archive: readers fetch tiles by coordinate, and its CLI
can output a tile or make further extracts. OSMF's Produced Work guideline
says a published result intended for extraction of the original data is a
database. Protomaps states that its upstream basemap archive is an ODbL
Produced Work; that source classification is relevant, but it does not by
itself settle classification of the regional archives packaged here. This
On 2026-11-19, the project owner relayed counsel's preliminary guidance to
keep PMTiles and free public downloads independent of app purchase, and to
use the likely Derivative Database classification for planning until the
exact classification is confirmed. Counsel recommends determining whether
the full archive plus documented source/extraction recipe satisfies the ODbL
§4.6 access offer; retaining ODbL notices and attribution; avoiding app terms
that restrict copying or redistribution of the data; and finalizing the
source/component inventory. This is not final written, hash-specific release
approval. Counsel reports checking the ZIP's three hashes against the
manifest; independent local verification confirmed each archive's byte size
and SHA-256 match the manifest.

Before external hosting or catalog publication, obtain counsel's final
written decision against the exact pinned build, tile contents, intended use,
and hashes; confirm ODbL 1.0 sharing, attribution, source/component notices
and access obligations. Retain the source edition/snapshot, extraction
command and parameters, tool version, and source/output checksums. References:
[Protomaps basemap license
notes and build recipe](https://github.com/protomaps/basemaps/blob/main/README.md),
[PMTiles concepts](https://docs.protomaps.com/pmtiles/),
[PMTiles CLI](https://docs.protomaps.com/pmtiles/cli),
[OSMF Produced Work guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline),
and [ODbL 1.0](https://opendatacommons.org/licenses/odbl/).

For any approved release, preserve the applicable source notices: ©
OpenStreetMap contributors with a clear ODbL 1.0 reference; Protomaps credit;
Natural Earth public-domain notice; and any other notices identified for the
exact pinned build. The release record must state the database/Produced Work
classification, provide the required corresponding database or reproducible
means if applicable, and record the package edition, source snapshot and
archive SHA-256. Current app attribution displays OSM, Protomaps and Natural
Earth. This technical evidence review is not legal advice or legal sign-off.

The zoom 12 Portugal dry-run projected 116 MB output and 122 MB source
transfer, so it was not extracted. At zoom 11 the estimate was 43 MB output
and 45 MB transfer. Extracted archive total is 93,635,369 bytes. Candidate
data is derived from OpenStreetMap and Natural Earth; the output metadata
retains OpenStreetMap attribution. Protomaps publishes the basemap under its
ODbL Produced Work interpretation; whether these vector cutouts and their
distribution meet the applicable database obligations must still be reviewed
for the final package. UI attribution names OSM and ODbL. Regional
extracts need stable HTTPS hosting before they can be listed as installable
catalog entries. The full daily source is too large for the repository's
100 MB download limit.

## Verification

On the development Mac (Apple M5, 24 GB; not the target M1), the current
regional lifecycle/asset-route checks and frontend build passed. Earlier in
the MAP-01/MAP-02 work, the following broader checks also passed:

- `python3 -m unittest tests.test_map_packages -v` — 24 tests passed.
- `python3 -m unittest discover -s tests -v` — 519 tests passed after current MAP-02 lifecycle changes. The first sandboxed run could not bind loopback in six existing HTTP fixture cases; rerunning with local bind access passed.
- `bash -n bootstrap.sh`
- `make plan`
- `make content-plan PROFILE=starter`
- `PATH=/Volumes/OFFLINE-KIT/offline-kit/.build-tools/bin:$PATH npm run build` — production frontend build passed with pinned Node 22.23.5 and npm 11.21.2. Vite reports the Maps chunk above 500 kB.

Using system Node 25.2.1/npm 11.6.2 failed to load Rolldown's optional native binding. The pinned staged toolchain resolved that environment mismatch without installing or downloading dependencies.

### Current checkout revalidation (2026-11-18)

On the active `codex/responsive-p1` checkout at `9cade6b` plus its existing
uncommitted working-tree changes, `python3 -m unittest tests.test_map_packages
-v` passed all 24 MAP-02 lifecycle tests. From `frontend/`,
`PATH=../../offline-kit/.build-tools/bin:$PATH npm run build` passed TypeScript
checking and the production Vite build with the staged Node 22.23.5/npm 11.21.2
toolchain. Vite continues to warn that the Maps chunk exceeds 500 kB.

The disposable PMTiles archives and app root referenced by the earlier render
run were not present in this checkout/session, so the simulator render and
regional package integration were not repeated. The checked-in browser
validator exercises the global overview; it does not select a regional
package. No physical or simulator network settings were changed, and the
production regional catalog remains empty. These checks do not close the
rendering, offline, device, hosting or legal acceptance gates.

### Revalidation and hosting review (2026-11-19)

On the current development Mac (Apple M5, 24 GB; not the target M1):

- `python3 -m unittest tests.test_map_packages -v` — all 24 MAP-02 lifecycle
  tests passed.
- `python3 -m unittest discover -s tests -v` — all 524 repository tests
  passed after rerunning with local loopback binding enabled. The first
  sandboxed run reported six existing HTTP-fixture errors because the sandbox
  denied loopback binds; no test failures remained on the rerun.
- From `frontend/`,
  `PATH=/Volumes/OFFLINE-KIT/offline-kit/.build-tools/bin:$PATH npm run build`
  passed TypeScript checking and the production Vite build. Vite reports the
  Maps JavaScript chunk at 1.13 MB, above its 500 kB warning threshold.

These are development checks only. They do not provide the target-M1 resource
measurements, a physically network-disconnected run, measured regional
render/zoom/pan latency, a regional seam review, or the missing/corrupt-package
fallback and recovery sequence.

The owner selected `offlinklabs.com` as the canonical project domain. DNS for
the private test probe now points `probe.offlinklabs.com` to the Sites service;
the connected service reports that hostname and SSL active. This is not a
package store and does not host the PMTiles candidates. The Squarespace DNS
zone still manages the domain. Cloudflare R2 was assessed as a storage/CDN
candidate: R2 public buckets can use a custom domain and Cloudflare caching,
but the domain must exist as a Cloudflare zone. Keeping Squarespace as the
authoritative DNS provider would require Cloudflare's partial CNAME setup,
which is limited to Business or Enterprise plans; the other route is to move
authoritative DNS to Cloudflare and preserve existing records. No Cloudflare
storage account or bucket is connected here, so no R2 bucket or package URL
was created. See [R2 public bucket/custom-domain requirements](https://developers.cloudflare.com/r2/buckets/public-buckets/)
and [partial DNS setup availability](https://developers.cloudflare.com/dns/zone-setups/partial-setup/).

The exact-hash review packet is shared read-only with Derek Zhang in the
project's Drive counsel folder. No reply with the required written, hash-
specific clearance was found in the three connected Gmail accounts as of this
review. A follow-up requesting classification, ODbL notice/access conditions,
and free worldwide distribution clearance for each hash was sent on
2026-11-20; response remains pending. Keep the production catalog empty and
the candidates unpublished.

### Hosting status update (2026-11-20)

The owner selected Cloudflare for package hosting under `offlinklabs.com`.
R2 bucket `offlinklabs-map-packages` is configured in Eastern North America
(ENAM); custom domain `maps.offlinklabs.com` reports Active with access
enabled, and Cloudflare DNS contains the R2 record. The bucket is empty and
the Public Development URL is disabled. No candidate archive or catalog
manifest has been uploaded. CORS allows unauthenticated `GET` and `HEAD`
browser requests from any origin, with `Range` requests and the PMTiles-related
range response headers exposed. No authentication or rate controls are set.
Cloudflare generated this DS record: `offlinklabs.com. 3600 IN DS 2371 13 2
68EF4ED2A9F5809CC417876C2CFFA781969B759F1305BEE77E54508366739EE4`. It was
entered in Squarespace's DNSSEC panel on 2026-11-20. Cloudflare now confirms
that `offlinklabs.com` is protected with DNSSEC. The exact-hash archive bundle
remains in the Drive counsel folder. A final hash-specific written counsel
decision is outstanding; the candidate archives remain unpublished.

### Candidate regeneration and desktop-browser render (2026-11-18)

Regenerated the three candidate extracts from Protomaps daily build
`20261116` using the checksum-verified PMTiles CLI v1.31.2. The source build's
official metadata identifies Protomaps schema `4.15.2`, OSM replication time
`2026-11-16T04:00:00Z`, and source BLAKE3
`a5b3a6ea7a0fdafb8469aa2c5801c82fbeac73adf69087dc521ca15b9f5add3b`.
All three outputs passed `pmtiles verify`; their sizes and SHA-256 values
match the records above. Extraction used ranged reads from the provider; the
~129 GiB full source was not downloaded. Outputs, catalog, registry and app
root were kept under `/private/tmp/offline-kit-map02-2026-11-18`, outside the
repository and production catalog.

Served the built frontend from a temporary app instance with a temporary
catalog referencing those archives. In desktop Chrome, the global overview
loaded and selecting Atlanta, Valencia and Portugal each displayed its
regional detail and corresponding “ready offline” status. The Atlanta map was
visually inspected and showed detailed local labels. This closes the previous
visible-render gap for these candidate files in this Chrome session. The page
was served locally, but the host remained online; no browser request trace,
network-denied run, quantitative render/navigation timing, RSS/swap sample,
tile-seam review, or missing/corrupt-package recovery sequence was captured.
The fallback toggle was not verified. These results are prototype evidence,
not offline acceptance or approval to distribute the candidate data.

## Acceptance work status

### MAP-02 performance and offline acceptance limits

Use these budgets for the regional-detail acceptance run on the supported
8 GiB M1, applying the already established MAP-01 viewer limits to the new
regional layer. Record the method, cold/warm state, build, package manifest
hash, browser, and raw samples before interpreting the result.

| Measure | Pass limit | Evidence |
| --- | ---: | --- |
| Regional package size | ≤100,000,000 bytes per package | Verified manifest and installed archive size |
| First rendered regional detail after selecting a verified package | ≤5 seconds | Browser timer ends when regional labels are visible and the map reports detail ready/idle |
| Three consecutive warm zoom settles and keyboard pan | Each zoom ≤1 second; pan completes without error | Browser event timings, screenshots, and request/error log |
| Aggregate Chrome process RSS | ≤1 GiB peak | One-second process samples during overview and regional-detail use |
| System swap growth during the run | ≤512 MiB, with no sustained warning/critical pressure | Initial/peak/final `vm.swapusage` and `memory_pressure` samples |
| Network isolation | Zero external browser requests and no missing local assets | Browser request trace plus recorded simulator/OS network state |
| Recovery | Missing/corrupt detail is unavailable; overview remains ready; verified detail returns after restoration/restart | Failure/recovery sequence with state snapshots and screenshots |

The 100 MB, render, navigation, RSS and swap thresholds reuse MAP-01's
documented engineering limits. A failed gate blocks MAP-02 acceptance; do not
average failures away. Physical iPhone Safari/Chrome availability and device
specific behavior are recorded separately and do not substitute for the M1
desktop resource run.

Completed preparatory checks:

- Bounding-box containment for ARC's 11-county Atlanta region against Census
  2025 counties, Valencia against GISCO NUTS 2 ES52, and Portugal including
  island regions against GISCO NUTS 0 PT. These are extent checks; the packages
  are rectangular windows, not boundary clips. Retain Portugal's current west
  bound when rebuilding because its margin is the smallest.
- Visible Atlanta detail rendering in iPhone 17 Pro iOS 26.5 Simulator Safari
  and package Range reads in a disposable local root. This does not establish
  network-denied operation or physical-device performance.
- Visible Atlanta, Valencia and Portugal detail rendering in desktop Chrome
  from the regenerated temporary candidates (see the dated evidence section).
  This does not establish network isolation, measured performance, fallback,
  seam quality, recovery, physical-device behavior or redistribution approval.
- On 2026-11-20, a disposable local-root Chrome run confirmed the worldwide
  overview remained ready when the Atlanta archive was temporarily missing
  and when it was replaced by corrupt bytes. The package card reported the
  integrity failure; after restoring the original file, its SHA-256 matched
  the manifest and Atlanta detail rendered ready offline again. No production
  catalog or physical SSD was used. This failure/recovery check does not
  establish network isolation: no browser request trace was collected and the
  host network remained online.

Remaining acceptance work:

Release preparation is recorded in [MAP-02 release procedure](../../../maps/MAP_02_RELEASE.md)
and [release-plan.json](release-plan.json). The plan fixes immutable object paths
and rechecks all three candidate hashes/sizes without changing the production
catalog. Playwright is present in the bundled Codex runtime; the earlier claim
that it was unavailable was too broad. Its presence is not evidence of a
completed browser trace or network-isolation run.

1. Obtain counsel's final written classification and release decision tied to
   the exact three hashes. Confirm exact source/component notices and ODbL
   sharing, attribution and §4.6 access duties. Free public downloads under
   `offlinklabs.com` and worldwide intended user markets are owner-confirmed.
   Cloudflare R2 bucket `offlinklabs-map-packages` and active custom domain
   `maps.offlinklabs.com` are configured, but the bucket and production catalog
   remain empty. After counsel approval, implement its notice/access
   conditions, choose the object paths, verify the archive hashes, and add
   only approved manifests to the trusted catalog. The source provider advises
   mirroring rather than hotlinking.
2. Test network-denied map operation, overview fallback, tile seams, storage
   recovery and performance with candidate packages. Regional detail is now
   visibly rendered in desktop Chrome and the iPhone Simulator, but no
   network-denied run or browser request trace has been collected. The iPhone
   Simulator offline run remains blocked by the installed network-conditioning
   tools failing to launch; see the diagnostic record below. No network profile
   was applied.
3. Repeat acceptance on a physical iPhone. In this environment,
   a sandboxed `xcrun simctl list devices` failed to connect to
   CoreSimulatorService, but the same read-only command outside the workspace
   sandbox confirmed a booted iPhone 17 Pro / iOS 26.5 simulator. An
   out-of-sandbox `xcrun devicectl list devices` returned `No devices found`,
   so no physical iPhone is attached. The booted iPhone 17 Pro Simulator is
   useful for browser testing but does not satisfy physical-device acceptance.
4. Review the built UI against real regional data and record performance,
   storage, tile-seam and licensing results before accepting MAP-02.

No map data was written to the physical SSD; the three candidate extracts are
in temporary storage and are not part of the trusted catalog.

## Additional renderer evidence — iOS Simulator (2026-11-18)

On development checkout `8853fe2`, Xcode 26.6 / iOS 26.5 Simulator, an
iPhone 17 Pro simulator loaded the production frontend from
`http://127.0.0.1:8898/`. The app was served against the disposable root
`/private/tmp/map02-work/app-root`; an isolated temporary trusted catalog
referenced the three already-installed candidate archives. The repository's
production catalog remained empty and unchanged. No data was written to the
physical SSD.

Observed result: the worldwide overview reached its ready state, and selecting
`atlanta-area-candidate` rendered local detailed labels including Atlanta,
Dalton and Macon. The UI reported `atlanta-area-candidate detail ready offline.`
The actual browser session used the simulator's normal network configuration;
the host network was not disabled and no browser request trace was collected.
Therefore this is evidence that the WebKit simulator can render the local
regional PMTiles layer, not proof of network-denied operation, real-iPhone
performance, Safari eviction/restart durability, Chrome behavior, or package
redistribution approval. It also does not resolve the separate headless-browser
idle failure.

The API separately returned `206 Partial Content` for a 32-byte range in the
Valencia candidate archive, and listed all three installed candidates as
checksum-verified in the disposable test root. These packages still carry
`redistribution review pending` metadata and are not production-approved.

## Network-isolation attempt (2026-11-18)

The iPhone 17 Pro / iOS 26.5 simulator was booted and RocketSim 16.8.0
reported Xcode 26.6 configured. `rocketsim network status` reported
`enabled:false`; `rocketsim network set airplane --bundle-id
com.apple.mobilesafari` returned `pro_required`. No network change was applied.
Therefore this attempt produced no network-isolated request trace. External
request counts, offline fallback behavior, offline tile seams, and recovery
after restoring connectivity remain unobserved; the earlier online render
evidence above does not answer those checks. Do not treat this attempt as an
offline acceptance pass.

On 2026-11-18, launch diagnostics confirmed the iPhone Simulator itself still
works: iPhone 17 Pro / iOS 26.5 displayed the Offline Kit frontend. The
separate conditioning apps could not be launched. RocketSim 16.8.0 is present
at `/Applications/RocketSim.app`, and its executable exists, but `open -a`
returned macOS `kLSNoExecutableErr`; direct executable launch aborted with
status 134. Faraday 0.1.1 likewise returned `kLSNoExecutableErr` from `open`
and generated a `SIGABRT` crash report when launched. The bundled Faraday CLI
remains runnable but reports that its filter extension is unavailable. These
results identify app-launch failures, not an iOS Simulator failure. No
Network Extension was activated, no network profile was enabled, and the
simulator's network state was left unchanged. Reinstall or replace the
conditioning app before retrying the network-denied acceptance run.

Atlanta regional candidate rendered in iPhone 17 Pro iOS 26.5 Simulator

## Regional seam review — 2026-11-21

The [development Chrome seam review](2026-11-21/README.md) **failed**: Atlanta
showed a persistent gray edge, Valencia showed a large gray area outside the
regional tile footprint, and Valencia/Portugal showed overlapping labels.
The map reported ready and idle in the captured views. Hiding regional detail
restored the worldwide overview. Source inspection identifies an appended
regional background layer as a likely cause of the obscured global fallback;
label overlap needs separate diagnosis. Screenshots and repeat steps are linked
in the report. No network denial or request trace was captured, so the network
isolation gate remains open. This is failure evidence, not MAP-02 acceptance.

### Browser-level isolation follow-up — 2026-11-21

With explicit authorization to use Playwright, a fresh browser context denied
all non-test-origin requests and blocked service workers/WebSockets. A separate
negative control verified denial. All three candidates rendered and panned,
then restored the overview, with zero external application requests, successful
regional 206 responses and no unexpected map failures. One cancelled local
status fetch and unrelated missing-catalog 503s are preserved in the
[full results](2026-11-21/isolation/README.md), along with initial failed test
attempts. This advances browser-level isolation evidence; it does not close the
OS-disconnected target-M1 gate. Gray boundary areas remain visible under
isolation, so seam acceptance still fails. Release-plan gates stay false.

### Gray-background seam correction — 2026-11-21

The regional overlay now excludes its full-canvas background layer, preserving
the global map outside regional tiles. The rebuilt frontend passed browser
isolation again, with zero external application requests and successful range
reads for all candidates. Fifteen directional/zoom-out views pass a focused
gray-background regression check that rejects the previous Valencia failure.
[Fix, screenshots and raw results](2026-11-21/seam-fix/README.md) distinguish this
resolved defect from still-open label precedence, exhaustive seam review and
OS-disconnected target-device acceptance. No release gate was marked complete.

### Label ownership and fixed-view seam checks — 2026-11-21

Regional and global symbols now have complementary geographic filters, and
all symbols render above map geometry. The observed cross-source locality
label duplication is corrected. An isolated Chrome run completed 81 fixed
edge/corner/mainland/island views at zoom 5, 8 and candidate maximum, plus 15
pan/zoom probes: zero duplicate cross-source place anchors, zero external
application requests, and no gray-background regression. Three label-filter
tests, 32 backend/release tests and the frontend build passed. See
[implementation, raw results and limits](2026-11-21/label-fix/README.md).
High-zoom regional-to-global detail cutoffs remain visible and require product
acceptance; this bounded local review does not close target-device, physical
network isolation, every-tile visual review or legal release gates.


### Real-candidate recovery rehearsal — 2026-11-21

All three original candidate archives passed 13 local lifecycle/recovery checks
each (39 total), using automatically cleaned disposable roots and network-denied
local copy callbacks. Failed updates, interrupted copies, cancellation and low
disk preserve the old edition; simulated update/removal persistence crashes
recover; corruption is detected and restored; unrelated sentinel files and
original candidate hashes remain unchanged. The existing 32 package/release
unit tests also pass. [Reproduction and limitations](2026-11-21/recovery/README.md)
distinguish real archive bytes from synthetic crash injection, sentinel files,
and untested physical power-loss/remount scenarios. Release gates stay open.

### M1 package and notice handoff — 2026-11-21

A private portable acceptance bundle is prepared at
`/Volumes/OFFLINE-KIT/map02-m1-acceptance-2026-11-21`. Standalone checksum/runtime
preflight and a development-host browser smoke test passed, including the added
three-warm-zoom measurements. The target runner captures hardware/network state,
RSS/swap/pressure and browser evidence, then requires separate manual review.
[Instructions](../../../maps/MAP_02_M1_ACCEPTANCE.md) cover offline recovery and
restoration; [preparation evidence](2026-11-21/m1-package/README.md) is explicitly
not an M1 pass. A [draft notice packet](../../../maps/map02-release-notices/README.md)
collects available local license texts, exact extraction commands and fresh
archive metadata; missing exact-build inventory/counsel decisions remain open.

### Delivery-verifier preparation — 2026-11-21

The post-publication verifier now checks HEAD, three exact byte ranges, CORS,
ETag/encoding consistency and a bounded full-download checksum. Offline fixtures
cover working and broken hosts; 41 focused tests passed. The current release
plan correctly prevents network execution. [Evidence and remaining limits](2026-11-21/delivery-verifier/README.md)
are recorded separately from live-host acceptance, which has not occurred.
No data was published and no release gate changed.

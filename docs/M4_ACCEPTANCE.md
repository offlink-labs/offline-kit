# M4 acceptance evidence

Recorded 2026-11-11. M4 has a local-only map and travel-information workflow;
it is not a routing or real-time emergency service.

## Map data and provenance

QGIS 3.44.15 LTR under `/Applications/QGIS.app` supplied the bundled GDAL
reader and converter. Five reviewed raw OSM PBF files and their derived
GeoPackages are stored outside Git in `maps/raw/` and `maps/derived/`.
`config/map-regions.json` records, for each region, the exact source URL,
edition, retrieval/conversion time, ODbL attribution, raw and derived
SHA-256, conversion command, and local paths.

| Region | Reviewed source | Raw PBF | Derived points |
| --- | --- | ---: | ---: |
| Georgia, USA | Geofabrik | 342 MB | 952,519 |
| New York City, USA | BBBike city extract | 146 MB | 951,645 |
| London, UK | BBBike city extract | 192 MB | 1,046,784 |
| Valencia, Spain | Geofabrik regional extract | 135 MB | 772,403 |
| Lisbon, Portugal | BBBike city extract | 67 MB | 304,880 |

`ogrinfo -so <raw>.osm.pbf points` succeeded for every raw file before
conversion. GDAL emitted non-fatal upstream geometry warnings during some
conversions; the final GeoPackages were still created atomically, inspected,
hashed, and queried successfully. The older failed Georgia transfer remains
as `maps/raw/us-georgia-latest.osm.pbf.corrupt` and is never used.

The data is © OpenStreetMap contributors and available under ODbL. The raw PBF
is not navigation-ready. The chosen local rendering/conversion path is
documented in [M4_MAPS_DECISION.md](M4_MAPS_DECISION.md).

## Offline commands and observed results

These commands make no network request. They were run against the local
GeoPackages in a network-denied execution environment:

```sh
make maps-regions
make maps-query REGION=us-georgia Q=Atlanta
make maps-query REGION=us-new-york-city Q=Manhattan
make maps-query REGION=uk-london Q=London
make maps-query REGION=es-valencia Q=Valencia
make maps-query REGION=pt-lisbon Q=Lisbon
make maps-bbox REGION=us-georgia WEST=-84.5 SOUTH=33.7 EAST=-84.3 NORTH=33.9
make travel-query COUNTRY=ES CITY=Valencia
make travel-status
```

The map CLI reports its region, ODbL attribution, source, edition, retrieval
time, raw/derived hashes, and result list. Bounding-box queries use the
GeoPackage `rtree_points_geom` SQLite R-Tree; out-of-range or reversed
coordinates, unknown regions, missing maps, absent R-Trees, and malformed
databases fail closed without a network fallback. Conversion writes a unique
temporary GeoPackage and replaces the destination only after GDAL succeeds.

The travel registry has six time-bounded official-source records: Atlanta and
New York City public-safety information, London and Lisbon embassy records,
the Valencia consular agency, and Madrid embassy. The international phone is
kept as E.164. Local emergency codes such as 911, 999, and 112 are explicitly
labelled `emergency_short_code`; they are never invented as E.164 numbers.
Query and status output show source, verification age, expiry state, and the
refresh action. Expired records are excluded and return a fail-closed result.

## Verification

```sh
python3 -m unittest discover -s tests -v
bash -n bootstrap.sh
make plan
make content-plan PROFILE=starter
make travel-validate
```

All commands passed on 2026-11-11. The downloader now uses a locally installed
`certifi` CA bundle when the Python.org macOS runtime has no usable trust-store
bridge; a verified HTTPS smoke request to the Kiwix source returned HTTP 200.
This retains normal certificate and hostname validation, with no `--insecure`
or unverified-TLS fallback. The reviewed M4 map transfers likewise used macOS
`curl` with normal certificate validation.

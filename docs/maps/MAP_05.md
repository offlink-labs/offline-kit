# MAP-05 desktop gazetteer slice

**Status:** Desktop city/country search and the independently installed Atlanta address/POI fixture are implemented. Target-M1 acceptance, real regional data coverage and phone integration remain open.

## Source and built package

The selected source is Natural Earth 1:10m populated places simple v5.1.2 and admin-0 countries v5.1.1. The two downloaded ZIPs are 636 KiB and 4.7 MiB. Natural Earth states that its vector data are public domain. The populated-place theme is a selected cartographic set, so this index does not claim all cities or addresses. Country labels follow Natural Earth's de facto worldview; show administrative context for duplicate place names. Source and terms: [10m cultural vectors](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/), [terms of use](https://www.naturalearthdata.com/about/terms-of-use/).

The exact source URLs, downloaded SHA-256 values, output byte count and output SHA-256 are pinned in [the manifest](../../config/map-gazetteer.json). Source ZIPs are retained under ignored `maps/raw/map05/`; the 7,600-record SQLite index is installed under ignored `maps/packages/gazetteer/`. The builder [build_gazetteer.py](../../scripts/build_gazetteer.py) checks both source hashes and verifies SQLite integrity before writing the manifest. GeoPandas is needed only when building, not for runtime search. A local hash confirms the downloaded bytes used here; it is not independent publisher authentication. Natural Earth publishes dataset versions but no per-feature freshness guarantee.

To rebuild from the retained sources, write the output and manifest to a disposable directory first, compare the output hash to the pinned manifest, then copy only the verified SQLite file into the installed package path. The command is:

```sh
python3 scripts/build_gazetteer.py \
  --places-zip maps/raw/map05/ne_10m_populated_places_simple.zip \
  --countries-zip maps/raw/map05/ne_10m_admin_0_countries.zip \
  --output /private/tmp/map05-places-rebuild.sqlite \
  --manifest /private/tmp/map05-manifest-rebuild.json
```

## Index and API

SQLite tables hold stable Natural Earth IDs, kind, name, country, administrative area, coordinates, rank and language-tagged country aliases. FTS5 indexes names and aliases. The server reads the index through the existing SSD path guard, checks its exact size and SHA-256, and deserializes it into a read-only in-memory connection for each request. `/api/maps/search/status` reports installed scope and provenance; `/api/maps/search?q=` returns at most ten deterministic results with coordinates and match type. Input is capped at 80 characters and eight words. Maps displays the city/country scope and centers the selected result without requesting location permission. No address, POI, street-detail or directions claim follows from this index.

## Acceptance budgets for the target 8 GB M1

These are **prospective pass/fail budgets**, fixed before the target-M1 acceptance run: index file at most 25 MiB; at most ten results per query; 95th-percentile warm query at most 200 ms over 30 representative queries; search-specific peak resident-memory increase at most 64 MiB; 100% correct top-ten inclusion for a reviewed 20-case country/city fixture including duplicate names and at least five multilingual aliases. A network-blocked browser/API run must show zero external requests or DNS attempts, and missing/corrupt index cases must fail closed. Record process baseline, sample method, exact query fixture and any failures. These limits do not certify phone behavior or regional address/POI search.

## Regional fixture and lifecycle

In Home → Explore maps, install **Atlanta demo (fixture)**, choose it under Search scope, then search for **12 Example Lane**. Two fictional addresses appear with different district labels. **Biblioteca Ejemplo** finds Example Library by alias. Update to **v2** and search for **Example Garden**. Rollback selects v1. Remove index deletes both managed editions and clears the regional selection. Reinstall starts at v1. The fixture uses invented records and approximate Atlanta coordinates for private evaluation.

The two small FTS5 databases ship with the app. The [catalog](../../config/map-places.json) pins source, snapshot, coverage, records, size and digest. [Build script](../../scripts/build_map05_fixture.py) regenerates both from synthetic rows using Python with SQLite FTS5. Install/update require the digest previewed in Maps and explicit consent. The package manager copies to a confined staging file, verifies it, and promotes the edition into the same Maps registry used by regional tiles. Each request checks the mounted root and file identity. Search returns at most ten results, supports exact address numbers, alias, prefix and district matching, and reads only the verified active edition. A failed update retains the base. Private fixture availability conveys no coverage or redistribution decision for the Protomaps tiles.

## Target 8 GB M1 handoff

Stage this checkout, a production frontend build, Python with FastAPI, httpx, uvicorn, FTS5 and SQLite deserialize, and local Node, Playwright and Chrome. Stage the pinned Natural Earth gazetteer and verified MAP-01 worldwide overview. Start the production app on loopback. Install Atlanta v1 and update to v2 in Maps. Confirm the fixture cases and expected IDs before measurement, then physically disconnect external network interfaces. Keep the loopback interface available.

From the checkout, using the staged Python environment and fresh output filenames:

```sh
PYTHONPATH=src python3 -m uvicorn offline_kit.web:app --host 127.0.0.1 --port 8769
# In a second terminal
python3 scripts/collect_map05_m1.py --root "$PWD" --output /private/tmp/map05-m1-api.json
PLAYWRIGHT_MODULE=/absolute/path/to/playwright/index.mjs CHROME_PATH='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' MAP05_TEST_ORIGIN=http://127.0.0.1:8769 MAP05_TEST_OUTPUT=/private/tmp/map05-m1-browser.json node scripts/collect_map05_browser.mjs
```

The hardware collector records the host, candidate hashes, disk sizes and network state. The evaluator checks 20 global and 20 regional queries including multilingual aliases, ambiguity, exact house numbers and empty results. Require all 40 and at most ten hits per query. Each scope then receives 30 timed warm requests in a fresh process. Global budgets are above. Regional budgets are 100 MiB on disk, p95 ≤250 ms, and ≤96 MiB incremental RSS. The memory estimate is a conservative process high-water mark minus the measured baseline. The regional benchmark uses four synthetic rows. Real regional scale needs separate evidence.

The browser collector exercises keyboard search and selection and counts attempted external browser requests. Record system DNS/network traces, VoiceOver observations, and mount-loss/recovery separately. The M1 hardware guard, software budgets and manual checks must all be reviewed before target sign-off. The development report is a rehearsal only.

## November 21 fixture verification on Apple M5, 24 GB

The [API rehearsal](../evidence/maps/map05/fixture-development.json) passed 40/40 cases. Global/regional warm p95 was 0.88/0.96 ms, with incremental RSS upper bounds of 9.38/0.27 MiB. Each regional edition occupies 36,864 bytes. The [Chrome rehearsal](../evidence/maps/map05/fixture-browser.json) selected Portugal and Example Garden by keyboard with zero external browser requests. Two earlier attempts timed out waiting for the overview idle signal. That run recorded readiness as false. The follow-up rehearsal below supersedes its renderer result.

On a temporary root, 76 Maps tests passed, including the HTTP fixture lifecycle, disambiguation, alias lookup, incorrect update hash, restart, corrupt-update fallback, rollback and removal. The production TypeScript/Vite build passed. The full suite ran 553 tests and reported two dependency-audit digest mismatches for the existing frontend package files and six sandbox loopback errors. All six HTTP tests passed when rerun with loopback access. The target collector identified the M5 and declined M1 collection.

### Pre-M1 renderer and audit follow-up

The [Chrome rehearsal](../evidence/maps/map05/render-ready-browser.json) waited for a rendered feature from the overview with its style and tiles loaded, then selected Portugal and Example Garden by keyboard. It recorded zero external browser requests. A simulated HTTP 503 on the overview archive produced the map error state. Retry created a fresh archive cache and restored visible features. System DNS isolation and target-device checks remain pending.

The [build review](../evidence/maps/map05/npm-build-reachability.json) binds the current package manifest and lockfile. Clean-cache online and cached offline installs and production builds passed with pinned npm 11.21.2. Each run observed eight instrumented module loads and zero glob or minimatch API calls, and each positive control registered. The [OSV audit](../evidence/maps/map05/dependency-audit.json) retained two reviewed build-tool matches and reported zero blockers. The review expires December 13, 2026. All 553 Python tests passed with loopback available, including the 23 dependency-audit tests.


## Integrated Lisbon regional-search branch record

The following records the separately developed Lisbon v4 scope. Synthetic Atlanta
fixture evidence above remains separate from these regional source checks.

# MAP-05 desktop gazetteer slice

**Status:** Desktop country/city and Lisbon named/address-point search, local edition update/rollback, and development-host checks are implemented for review. MAP-05 is not complete: broader regional POI coverage, production package lifecycle, target-M1 acceptance and phone evidence remain open.

## Source and built package

The selected source is Natural Earth 1:10m populated places simple v5.1.2 and admin-0 countries v5.1.1. The two downloaded ZIPs are 636 KiB and 4.7 MiB. Natural Earth states that its vector data are public domain. The populated-place theme is a selected cartographic set, so this index does not claim all cities or addresses. Country labels follow Natural Earth's de facto worldview; show administrative context for duplicate place names. Source and terms: [10m cultural vectors](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/), [terms of use](https://www.naturalearthdata.com/about/terms-of-use/).

The exact source URLs, downloaded SHA-256 values, output byte count and output SHA-256 are pinned in [the manifest](../../config/map-gazetteer.json). Source ZIPs are retained under ignored `maps/raw/map05/`; the 7,600-record SQLite index is installed under ignored `maps/packages/gazetteer/`. The builder [build_gazetteer.py](../../scripts/build_gazetteer.py) checks both source hashes and verifies SQLite integrity before writing the manifest. GeoPandas is needed only when building, not for runtime search. A local hash confirms the downloaded bytes used here; it is not independent publisher authentication. Natural Earth publishes dataset versions but no per-feature freshness guarantee.

To rebuild from the retained sources, write the output and manifest to a disposable directory first, compare the output hash to the pinned manifest, then copy only the verified SQLite file into the installed package path. The command is:

```sh
python3 scripts/build_gazetteer.py \
  --places-zip maps/raw/map05/ne_10m_populated_places_simple.zip \
  --countries-zip maps/raw/map05/ne_10m_admin_0_countries.zip \
  --output /private/tmp/map05-places-rebuild.sqlite \
  --manifest /private/tmp/map05-manifest-rebuild.json
```

## Index and API

SQLite tables hold stable Natural Earth IDs, kind, name, country, administrative area, coordinates, rank and language-tagged country aliases. FTS5 indexes names and aliases. The server reads the index through the existing SSD path guard, checks its exact size and SHA-256, and deserializes it into a read-only in-memory connection for each request. `/api/maps/search/status` reports installed scope and provenance; `/api/maps/search?q=` returns at most ten deterministic results with coordinates and match type. Input is capped at 80 characters and eight words. Maps displays the city/country scope and centers the selected result without requesting location permission. No address, POI, street-detail or directions claim follows from this index.

## Acceptance budgets for the target 8 GB M1

These are **prospective pass/fail budgets**, fixed before the target-M1 acceptance run: index file at most 25 MiB; at most ten results per query; 95th-percentile warm query at most 200 ms over 30 representative queries; search-specific peak resident-memory increase at most 64 MiB; 100% correct top-ten inclusion for a reviewed 20-case country/city fixture including duplicate names and at least five multilingual aliases. A network-blocked browser/API run must show zero external requests or DNS attempts, and missing/corrupt index cases must fail closed. Record process baseline, sample method, exact query fixture and any failures. These limits do not certify phone behavior or regional address/POI search.

## Remaining work

Complete broader regional address/POI coverage, then run target-M1 performance, accessibility and fully disconnected acceptance. MAP-04 separately governs phone-local search claims.

## Lisbon named-point prototype

A follow-up slice builds a separate `pt-lisbon` index from the reviewed M4 Lisbon GeoPackage. The [builder](../../scripts/build_places_index.py) verifies the exact derived GeoPackage SHA-256 before reading named point features. It produces a SQLite FTS5 index with 63,302 OSM point IDs, names, coordinates and a coarse feature class. The [regional manifest](../../config/map-places.json) records the upstream BBBike extract URL, its 2026-11-07 HTTP modification date, the M4 raw and derived hashes, the index hash, size, ODbL license and attribution. The index file is 14,274,560 bytes and remains outside Git under `maps/packages/places-index/pt-lisbon/m4-2026-11-11/` on the SSD.

The search API exposes verified regional index status and a region-scoped query. Maps lets the user select the Lisbon named-point scope independently from the global gazetteer. This dataset contains named points, including some transport stops and landmarks; it does **not** establish complete POI or address coverage. The package is a local prototype and is not approved for redistribution.

The local import lifecycle accepts only pinned files under `maps/imports/places-index/`. The user reviews size, required free space, license and SHA-256 before consenting. The server checks the mounted-root identity, opens an import without following symlinks, verifies its size, SHA-256, SQLite integrity and expected tables, writes a unique staged copy, verifies that copy, and atomically activates the managed file. Removal requires separate consent and deletes only the managed index; the import source remains. No network transfer occurs. An external package catalog and broader address/POI coverage remain pending.

For target-M1 validation, the provisional regional budget is an index at most 100 MiB, at most ten results, warm p95 query time at most 250 ms over 30 representative queries, and incremental peak RSS at most 96 MiB. A reviewed 20-case fixture must include exact names, duplicates, diacritics, boundary cases and missing names, with 100% correct top-ten inclusion for available named points. Set and record the exact fixture before the target run. Network-blocked requests, corrupt/missing-index behavior, mount loss and keyboard accessibility remain acceptance gates.

Development checks on 2026-11-20: the builder validated the pinned M4 GeoPackage hash and created a 14,274,560-byte index with SHA-256 `698e27c0208e8b4cdf2ec3af871a2bdf1b0045f189e8ccbdad860d1bd7f81730`. In a disposable root, API checks returned Lisbon results, rejected unknown regions and overlong input, marked a corrupted index unavailable with HTTP 409, marked an absent index unavailable with HTTP 503, and kept global search working. A TypeScript `tsc --noEmit` check passed using the existing local dependencies. These are development checks; the target-M1 latency, memory, disconnected network and accessibility gates have not run.

A later disposable-root lifecycle run installed the real 14,274,560-byte candidate from the fixed import path, returned a Lisbon result, removed the managed file and preserved the import. Focused fixtures cover missing consent, incorrect hash, changed import, symlink target, mount identity change and insufficient storage. These checks do not establish interrupted-process recovery or physical SSD remount behavior.

## Street-numbered point candidate

The builder now also extracts OSM points that contain both `addr:street` and `addr:housenumber` tags. It writes each as a separate **address point** alongside named places, with stable OSM-derived IDs and local coordinates. A point with a street number is evidence of an OSM address tag, not proof that every address in the region is present or current. In the reviewed Lisbon extract, this produced 32,776 address points and 96,078 total records. The candidate SQLite file is 23,195,648 bytes with SHA-256 `62bba7c79371b4b6bf9d815cbb4239b2a5e4338d0c36686d0f8ff572b0965e43`. Queries such as `Rua do Comércio 75` and `Rua Professor João Barreira 1A` returned matching address points in a local SQLite check. A small synthetic builder fixture also passed named-point, address-point and diacritic matching checks.

The first candidate remains staged under `maps/imports/places-index/pt-lisbon/m4-2026-11-11-v2/places.sqlite` and is **not active**. It is now pinned as an optional update of `pt-lisbon`; the user must review and consent to the exact hash before activation. The same source was also built as a distinct optional package, `pt-lisbon-addresses`. Its index has 96,078 records, including 32,776 address points, is 27,213,824 bytes, and has SHA-256 `a8af1ce3f85990ed9bca0d3b757f9203e582f7f688cbfb4674fcd42021315c7f`. Its verified file is staged at `maps/imports/places-index/pt-lisbon-addresses/m4-2026-11-11-v2/places.sqlite`; the user can review and install it independently through Maps. The two scopes duplicate some records and use extra storage until a safe migration is accepted.

The address package is OSM-derived data subject to ODbL. It remains for local evaluation and has no redistribution clearance. A disposable-root API cycle installed it with consent and the pinned hash, returned an exact `Rua do Comércio 75` address-point result, removed the managed copy, and preserved the import. No network transfer or installed-index replacement occurred on the physical SSD.

Rebuild the address package from the reviewed M4 GeoPackage into a disposable path with:

```sh
python3 scripts/build_places_index.py \
  --source /Volumes/OFFLINE-KIT/offline-kit/maps/derived/pt-lisbon.gpkg \
  --output /private/tmp/map05-lisbon-address-rebuild.sqlite \
  --region pt-lisbon-addresses \
  --expected-hash c1693667dda29acc04f8ccfeb9b26090dc06c282889fd522f0d2e30f7ae97fd6 \
  --source-url https://download3.bbbike.org/osm/bbbike/Lisbon/Lisbon.osm.pbf \
  --source-snapshot-date 2026-11-07 \
  --raw-sha256 f0c9d54a7c0b190e32a5658c86209a2d423e0bd0c58f3726b2564ff063f064e5 \
  --edition m4-2026-11-11-v2 \
  --manifest /private/tmp/map05-lisbon-address-rebuild.json
```

Compare the output SHA-256 and byte count against [the pinned catalog](../../config/map-places.json) before placing it under the fixed import path. This command reads only local source data and makes no network request.

## Development-host resource review

On 2026-11-20, a read-only 30-query API exercise on a 24 GB Apple M5 development Mac exposed high retained memory when each query deserialized a fresh SQLite connection. Search now keeps one verified, read-only in-memory connection per installed index and reopens the SSD path on every request to detect removal, mount changes and file replacement. Numeric address tokens match whole tokens, so `Rua Augusta 1` no longer returns `Rua Augusta 100` or `102`.

After this change, ten warmup queries across the global gazetteer and Lisbon address package increased sampled process RSS by 66.39 MiB. The following 30 queries had p95 latency 1.88 ms and another 0.39 MiB of sampled RSS growth. These are TestClient/process samples on the M5, not an end-to-end browser or peak-memory measurement and not target-M1 acceptance. A disposable install/query/remove/reinstall check confirmed cached data became unavailable after removal; focused tests cover numeric address matching. External requests and physical mount loss were not measured in this run.

The initial [candidate fixture](../evidence/maps/map05/accuracy-candidate.json) contained 20 global and 20 Lisbon regional queries, including multilingual country aliases, duplicate city names, addresses, landmarks and explicit no-result cases. The [local evaluator](../../scripts/evaluate_map05.py) checks expected IDs within the top ten and records 30 warm API timings. Its [initial development report](../evidence/maps/map05/development-evaluation.json) passed 40/40 candidate cases on the M5, with warm p95 1.443 ms and maximum 1.883 ms. The fixture was selected from the installed datasets and still needs independent human review; these results do not establish real-world accuracy or target-M1 acceptance. Run it against a reviewed mounted root with `python3 scripts/evaluate_map05.py --root /Volumes/OFFLINE-KIT/offline-kit-main --output /private/tmp/map05-eval.json`. The evaluator does not alter the root or verify browser network isolation.

A source review added four regional cases: accent-free `Sao Bento`, duplicate `Barreiro` and `Seixal`, and absent `Rua Augusta 10`. The accent-free case exposed a ranking defect: the matched `São Bento` point was outside the top ten. Accent-folded exact-name ranking now puts it first. The expanded 44-case fixture passed 44/44 using the in-process API evaluator on the M5; [the new report](../evidence/maps/map05/development-evaluation-2026-11-21.json) recorded warm p95 4.334 ms. The [source cross-check](../evidence/maps/map05/source-review-2026-11-21.json) verified all 39 positive expected IDs against exact-hash Natural Earth DBF rows or the pinned M4 Lisbon GeoPackage. Negative cases are limited to the selected indexes. This mechanical source check does not replace independent human review or target-M1 accuracy acceptance.

The pinned `pt-lisbon` v2 file can now be installed as an update through Maps or `POST /api/maps/search/regions/pt-lisbon/update` with `{"edition":"m4-2026-11-11-v2","consent":true,"sha256":"<pinned hash>"}`. The old verified edition remains installed. A small, atomically replaced active-edition pointer selects the new file only after its staged copy passes verification. `POST /api/maps/search/regions/pt-lisbon/rollback` with `{"consent":true}` returns to the verified old edition. An invalid pointer or missing/corrupt new file causes read-only search to fall back to the old edition with a recovery status; retrying the reviewed update can complete an interrupted promotion. Disposable-root tests cover the update, interruption, malformed pointer, corrupt new file, removal/reinstall and simulated mount identity change. Physical remount remains open.

A [development browser report](../evidence/maps/map05/browser-development-2026-11-21.json) used a local production build and copied verified packages in `/private/tmp`: keyboard searches and result selection passed for global `Portugal` and Lisbon `Rua do Comércio 75`; no non-loopback browser requests were attempted. Browser routing blocked external origins, but the development Mac was not physically disconnected and system DNS activity was not monitored. Incidental aborted Home/Maps status requests during navigation were recorded separately from search requests. This is development evidence only.

## Target-M1 evidence collection

Use the [M1 inventory/API collector](../../scripts/collect_map05_m1.py) from the MAP-05 checkout on the target 8 GB M1. It reads the exact installed index bytes and hashes, source manifest and fixture hashes, hardware, volume identity, network/memory snapshots and the current API evaluation. Choose a **new** output file outside the source root. `--inventory-only` can diagnose missing packages on another Mac without claiming M1 acceptance. On the 8 GB M1, install the pinned global index and Lisbon address v2 base. In Maps, choose **Review and update to m4-2026-11-11-v4** for the Lisbon address package and confirm its digest. The action is available from v2 or v3. Restart the service and check that the displayed active edition is v4. The [49-case v4 fixture](../evidence/maps/map05/accuracy-v4.json) pins the expected edition and hash. The collector exits unsuccessfully if the service falls back, serves a different edition, fails a query, returns over ten results or exceeds a size, latency or memory budget. Inspect the JSON report for the failed checks. It does not install, remove, or change network settings.

```sh
python3 scripts/collect_map05_m1.py --root "$DATA_ROOT" \
  --output /private/tmp/map05-m1-api.json
```

With networking physically disconnected and a reviewed, locally built UI, start the checkout's app on loopback in a separate terminal, then run the [browser collector](../../scripts/collect_map05_browser.mjs) using the staged local Node, Playwright and Chrome. Set `PLAYWRIGHT_MODULE` if Playwright is staged outside Node's usual module path. Both the app checkout and indexed root must refer to the same verified data. The browser collector blocks and counts non-loopback browser requests, records local search API responses, and uses the keyboard to submit and select global and Lisbon address results.

```sh
PYTHONPATH=src python3 -m uvicorn offline_kit.web:app --host 127.0.0.1 --port 8769
MAP05_TEST_ORIGIN=http://127.0.0.1:8769 \
MAP05_TEST_OUTPUT=/private/tmp/map05-m1-browser.json \
CHROME_PATH='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
node scripts/collect_map05_browser.mjs
```

The API collector's process high-water RSS is not a search-only peak delta. The browser trace cannot prove that other processes made no DNS requests. Independently review the candidate fixture, inspect the physical network state and capture a system-level network trace, measure search-specific peak memory, and test missing/corrupt indexes and mount loss in a disposable setup before closing MAP-05 acceptance. Keep failures and partial reports; do not infer passing gates from missing evidence.


## Shared registry and M5 rehearsal

Install, update and rollback write the selected regional edition and verified digest into the MAP-02/03 registry at `maps/packages/regions/registry.json`. Status and search consult the same selection after restart and verify the installed bytes. Reads continue to support legacy base installs and `active.json` selections. To adopt an existing install in place, POST to `/api/maps/search/regions/{region}/migrate` with `{"consent":true,"sha256":"<installed edition digest>"}`. The service rechecks the installed file before registering it. Migration is explicit so a search or inventory run can use a read-only SSD. Use the updated Maps service for both tiles and search once migrated.

The evaluator now starts one fresh Python process per scope, initializes its TestClient transport, samples current RSS with `ps`, exercises every fixture query and times 30 additional requests. It records the prior and final process high-water marks. Peak minus baseline gives a conservative upper bound on incremental memory during the exercise. The [M5 rehearsal](../evidence/maps/map05/scope-rehearsal.json) passed 45 accuracy cases. Global warm p95 was 0.95 ms with a 9.41 MiB memory bound. Lisbon warm p95 was 3.02 ms with a 62.66 MiB bound.

## Lisbon coverage audit and fixture review

The reviewed M4 Lisbon GeoPackage contains 649,291 multipolygon records. Counting `other_tags` containing both street and house-number keys found 38,979 multipolygon records, 44 line records and seven other relation records. Counts describe source features and may include duplicates of indexed points. Among named multipolygons, 6,066 have an amenity tag, 845 a tourism tag and 2,036 a shop tag. These categories can overlap.

The v3 Lisbon address edition adds polygon street addresses and named amenity, tourism and shop features. Preserve the OSM way or relation identity, use a point on the feature for map selection, and distinguish a building address from its named POI. Check duplicate point/polygon representations before assigning coverage totals. Four [polygon accuracy cases](../evidence/maps/map05/lisbon-next-edition.json) cover a building address, place of worship, museum and shopping centre.

The original 44 queries and one new western-edge settlement query (Praia Grande, OSM node 13039348810) passed on the M5. This settlement is at longitude −9.475 compared with −9.501 for the westernmost source point. The [source review](../evidence/maps/map05/source-review-expanded.json) matches all 40 expected IDs. For human review, confirm whether Praça do Comércio should select the square or its bus stop, Sintra the town or its city-limit sign, and Mosteiro dos Jerónimos the monastery or its transport stop. Check both Valencia IDs and the regional duplicate names against intended administrative context. The six empty-result cases describe absence from this edition. Record the reviewer, fixture digest and any revised expectations before the M1 acceptance run.

## Lisbon polygon edition

With the v2 Lisbon address package installed, Maps offers edition `m4-2026-11-11-v3` as a reviewed update. Build it from the pinned M4 GeoPackage using the address rebuild command above with edition `m4-2026-11-11-v3`, fresh output and manifest paths, and `--polygon-ogr2ogr /Applications/QGIS.app/Contents/MacOS/ogr2ogr`. The development build used GDAL 3.13.3. Compare the resulting hash and size with the update in `config/map-places.json` before placing the file at `maps/imports/places-index/pt-lisbon-addresses/m4-2026-11-11-v3/places.sqlite`.

The index retains 96,078 point records and adds 38,972 polygon addresses and 8,828 named polygon POIs. The 40,140,800-byte index has 143,878 searchable records. Of the polygon records, 5,655 have the same label as at least one point. Labels alone cannot identify the same physical place, so the index preserves each source feature's identity. POIs with multiple classifications use the first populated tag in the order amenity, tourism, shop. A polygon with a street address and a named POI has one search result for each role.

The [four-case report](../evidence/maps/map05/lisbon-v3-results.json) records the exact IDs, classes, coordinates and ranks after installing v2, activating v3 and restarting the test app. Each result passed a spatial intersection check against its source polygon. The run also verified rollback to v2. To repeat it with local files:

```sh
python3 scripts/check_lisbon_polygon_edition.py --base "$V2_SQLITE" --update "$V3_SQLITE" \
  --source "$LISBON_GPKG" --ogr2ogr /Applications/QGIS.app/Contents/MacOS/ogr2ogr
```

## Full Lisbon v3 development evaluation

On the M5, 20 global and 29 regional queries passed against the active v3 digest. The first run exposed a false address match: “Rua Augusta 10” returned “Rua Maria Augusta Bordalo Pinheiro 10”. Numbered street queries now match consecutive street and house-number tokens. All six expected misses stayed empty and all four polygon cases returned their expected IDs and classes. [Initial run](../evidence/maps/map05/v3-initial-evaluation.json) · [Corrected run](../evidence/maps/map05/v3-full-evaluation.json)

Across 30 warm requests per scope, global p95 was 0.949 ms and regional p95 was 3.450 ms. The process RSS growth upper bounds were 9.34 and 90.19 MiB respectively. On the target, compare global and regional measurements separately with their 64 and 96 MiB limits.

### Settlement and landmark ranking

For the same accent-folded name, regional search now shows indexed places and landmark classes (such as museums and attractions) ahead of transit stops, signs and other features. Exact names still precede partial matches. The search uses the existing v3 categories and keeps stable name/ID ordering within each preference group. Fifteen of the 29 regional queries now check the first result in addition to top-ten inclusion. Sintra returns the town, Almada the city, Praça do Comércio the square and Mosteiro dos Jerónimos the museum. The [ranked evaluation](../evidence/maps/map05/v3-ranked-evaluation.json) passed all 49 cases. Global and regional warm p95 were 0.89 and 3.47 ms respectively, with RSS growth bounds of 9.48 and 90.11 MiB on the M5.

The [v3 fixture](../evidence/maps/map05/accuracy-v3.json) accepted either Seixal place first because the city and neighbourhood shared the same indexed category. Its Rossio case checked for a subway entrance. The v4 fixture below checks the city and the square.

After a successful update or rollback, focus moves to Search scope if the user is still at the action. The [keyboard rerun](../evidence/maps/map05/keyboard-v3-focus.json) measured zero Tabs from update to scope, down from [38](../evidence/maps/map05/keyboard-v3-development.json). It verified selection of the polygon address, v3 persistence across a server restart and rollback to v2, with zero external browser request attempts or page errors. On the M1, have a keyboard and VoiceOver user check the focus announcement, native confirmations and selected result. The separate forward path from the selected result to the rollback button still takes 38 Tabs.

## Lisbon v4 settlement types and alternate names

Edition `m4-2026-11-11-v4` preserves the source settlement types for Seixal city (OSM node 25619071) and neighbourhood (node 1113256115). Both results remain selectable, with the city first. The source polygon for Praça Dom Pedro IV (way 1317749306) carries the alternate names `Rossio` and `Praça do Rossio`. Either alias returns the square under its canonical name, with one result per feature.

The index contains 143,878 features and 2,169 alternate names. To reproduce it, use the v2 address rebuild command above with fresh output paths, edition `m4-2026-11-11-v4` and both `--polygon-ogr2ogr /Applications/QGIS.app/Contents/MacOS/ogr2ogr` and `--place-types-and-aliases`. Two development builds with Python 3.15.2, SQLite 3.54.1 and GDAL 3.13.3 produced 40,382,464 bytes with SHA-256 `bef0780dad31ad3ed04f5fc6e9932d60632633d04262d6278b3495e1a43b21ca`. Compare the digest with the [catalog](../../config/map-places.json) before staging the file at `maps/imports/places-index/pt-lisbon-addresses/m4-2026-11-11-v4/places.sqlite`. The source is the pinned Lisbon M4 GeoPackage, © OpenStreetMap contributors, ODbL 1.0.

The [development search run](../evidence/maps/map05/v4-search-evaluation.json) passed 20 global and 29 regional cases. The fixture checks the ID, displayed name, type and match explanation for the first Seixal and Rossio results. Global and regional warm p95 measured 1.63 and 6.05 ms, with process RSS growth bounds of 9.42 and 90.59 MiB. The [keyboard run](../evidence/maps/map05/keyboard-v4-development.json) upgraded from v2 through v3 to v4, selected the city, square and a polygon address before and after restarting the service, and rolled back to the v2 base. Search scope received focus after each edition change with zero Tabs. The browser recorded zero external requests and zero page errors.

For the M1 keyboard run, supply a data root with the verified overview, global gazetteer and installed Lisbon v2 and v3 files, plus a separate pinned v4 SQLite file. The collector copies the packages to a temporary root. Use a fresh report path. A keyboard and VoiceOver reviewer should check the result labels, focus and native dialogs. Use the [independent fixture review packet](../evidence/maps/map05/fixture-v4-review.md) to record the reviewer’s decision against the fixture digest. Collect target performance, physical network isolation, DNS and remount evidence separately.

```sh
MAP05_PYTHON="$OFFLINE_PYTHON" PLAYWRIGHT_MODULE="$LOCAL_PLAYWRIGHT" CHROME_PATH="$CHROME_BINARY" \
  node scripts/check_map05_keyboard_v3.mjs "$DATA_ROOT" "$V4_SQLITE" /private/tmp/map05-m1-v4-keyboard.json m4-2026-11-11-v4
```


## Lisbon v4 fixture review and recovery

The [review packet](../evidence/maps/map05/fixture-v4-review.md) pairs all 49 queries with the evidence behind their expected results. In the initial review, all 45 expected IDs matched source records, and all six expected misses returned no results in their pinned index. A rerun of `scripts/evaluate_map05.py` against the verified v4 temporary root reproduced every result list from the [original evaluation](../evidence/maps/map05/v4-search-evaluation.json). Global and regional warm p95 were 0.93 and 5.00 ms on this rerun.

Bare global searches now put London, UK and Sydney, Australia first. The [updated evaluation](../evidence/maps/map05/v4-city-ranking-evaluation.json) passed all 49 cases and retained London, Kentucky, London, Ontario and Sydney, Nova Scotia in the top ten. The current global index stores rank 10 for the two requested defaults, whose Natural Earth source scale rank is zero. Search applies the two bare-name preferences by stable city ID on the installed index.

**Independent review is pending.** Verify these rankings against the revised fixture digest. The [Valencia and Oriente evaluation](../evidence/maps/map05/v4-valencia-oriente-evaluation.json) puts Valencia, Spain first and Valencia, Venezuela second. In the Lisbon index, “Oriente” now selects the source-verified mainline station, Lisboa - Oriente (OSM node 6297158592), ahead of the same-name stop position. The [keyboard check](../evidence/maps/map05/keyboard-v4-oriente.json) verified selection before and after a service restart. Record the reviewer and decision in the packet.

The [keyboard check](../evidence/maps/map05/keyboard-v4-disambiguation.json) selected both “Seixal, city” and “Seixal, neighbourhood” using their full button names and verified the two map destinations before and after restarting the server. Searching for “Rua Augusta 10” announced “No results in Lisbon addresses and places (edition m4-2026-11-11-v4).” A VoiceOver user should verify both choices, the empty-result announcement and the update confirmation dialog.

The [recovery rehearsal](../evidence/maps/map05/v4-recovery-development.json) removed the active v4 index in a disposable root, restored it through the reviewed update, and repeated the exercise with one changed byte at the original file size. Maps showed its fallback to v2 and named v2 in the empty-result message in each case. Each restoration recovered the pinned v4 hash and Rossio again selected Praça Dom Pedro IV. The base and import hashes were preserved. Chrome recorded zero external request attempts and page errors in both browser checks.

To repeat recovery, use a root containing the verified overview, global gazetteer and v2 base, the separate v4 file, and a fresh report path. The collector makes its own temporary copies.

```sh
MAP05_PYTHON="$OFFLINE_PYTHON" PLAYWRIGHT_MODULE="$LOCAL_PLAYWRIGHT" CHROME_PATH="$CHROME_BINARY" \
  node scripts/check_map05_v4_recovery.mjs "$DATA_ROOT" "$V4_SQLITE" /private/tmp/map05-v4-recovery.json
```

## Responsive / MAP-05 integration — 2026-11-21

See [the integration record](../ui/MAP05_RESPONSIVE_INTEGRATION.md) for preserved UI behavior, conflict decisions,
keyboard and breakpoint evidence, and outstanding device acceptance.

## Package-status responsive integration

Integrated MAP-05 revision `a7f2ba1` with the responsive frontend. Verified and
stale compatible indexes remain searchable. The index list and scope selector
show stale/incompatible states; stale snapshots show the newer reviewed date.
Incompatible selected editions use a verified compatible fallback when available,
with an explicit rollback. Without fallback, search is disabled and only reviewed
compatible updates are offered. Global schema 1 and regional schemas 1–3 are
supported; incompatible layouts are rejected before readiness or activation.

The integration retains bundled-fixture support and remove-all-known-editions
semantics, response-edition labels, result-kind accessible names, the hidden-panel
focus guard and map resizing. Schema validation also runs before bundled/imported
installation. Unrelated renderer and milestone changes are excluded from the commit.

Validation used an exact candidate exported from the committed base, with no dirty
renderer changes, and disposable data copies. TypeScript and production/review
builds passed. [83 Maps tests](../ui/evidence/map05-package-status/python-tests.txt),
[v4 keyboard](../ui/evidence/map05-package-status/keyboard.json),
[missing/corrupt recovery](../ui/evidence/map05-package-status/recovery.json),
[18 focus/breakpoint cases](../ui/evidence/map05-package-status/focus.json),
[16 P1 cases](../ui/evidence/map05-package-status/responsive-p1.json), and
[14 P2 cases](../ui/evidence/map05-package-status/responsive-p2.json) passed.
Stale/incompatible recovery, visible keyboard focus and overflow checks passed at
[390px](../ui/evidence/map05-package-status/catalog-phone.json) and
[820px](../ui/evidence/map05-package-status/catalog-tablet.json).

Reproduce package-state checks with `MAP05_VIEWPORT_WIDTH=390` (or `820`) and
`node scripts/check_map05_v4_recovery.mjs DATA_ROOT V4_SQLITE NEW_REPORT --catalog-status`.
The browser helper supports both an injected regional catalog and `MAP05_STATIC_DIR`.
The first unit run caught the missing install schema guard at the integration seam;
the final run includes that fix. Physical iOS/iPadOS and VoiceOver acceptance remain
open. Device preview uses synthetic data, not the SSD backend.

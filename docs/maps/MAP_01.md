# MAP-01 — offline desktop overview

**Status (2026-11-15):** Implemented for review; development-M5 browser/fixture validation recorded. Target 8 GB M1 acceptance remains pending. No regional package manager, geographic search, phone support or routing is delivered by this slice.

## Delivered behavior

Home → Explore maps and Library → Maps open a lazy-loaded MapLibre viewer. The existing regional dataset catalog remains below it. The pinned worldwide overview supports zoom 0–5 with keyboard pan/zoom, visible attribution and an explicit street-detail/search/directions limitation. Missing, incomplete, changed or unsafe assets produce a recovery message. Retry rebuilds the viewer; leaving Maps removes its worker/map instance. No GPS permission or remote tile fallback is requested.

FastAPI serves only allowlisted assets through existing no-follow SSD file descriptors and mount-identity checks. Hash verification is cached against device/inode/size/mtime/ctime, and changes invalidate readiness. GET/HEAD, single ranges (206), Content-Range, ETag/If-None-Match and If-Range fallback are supported. Invalid/multiple/oversize ranges return 416; streams use 64 KiB chunks with eight concurrent reads and a bounded two-second wait. Cancellation releases descriptors and slots. File and mount revision are checked during streaming. The viewer uses one worker and a 32-tile cache. Imported manifests cannot change this trusted asset list.

The MapLibre worker is emitted as a local build asset. The page CSP permits local workers and style attributes required for map positioning; scripts/connect targets remain same-origin. Atlas/style requests are restricted to the local map endpoint. Attribution links perform navigation only when explicitly clicked.

## Pinned content and dependencies

- Protomaps archive: `https://build.protomaps.com/20261114.pmtiles`; source OSM replication timestamp `2026-11-14T04:00:00Z`; tile schema 4.15.2. Global extract built with `go-pmtiles 1.31.2`, `--maxzoom=5`.
- Font/sprite source commit: `protomaps/basemaps-assets@028c18f713baecad011301ff7a69acc39bcc2ae7`. Include all provided glyph ranges, light v4 sprites at both resolutions and notices. Materialize pinned font aliases as regular files; do not serve symlinks.
- Installed asset footprint: **32,826,195 bytes**. Exact per-file sizes and SHA-256 hashes are in [map-viewer.json](../../config/map-viewer.json). Two independent preparations produced the same hashes. This proves reproducibility against these fetched inputs, not independent publisher authentication.
- Frontend: MapLibre GL 6.18.0, PMTiles 4.5.0, Protomaps basemaps 5.7.2, pinned in the lockfile. Build with the existing Node 22.23.5/npm 11.21.2 toolchain.
- OSM-derived data retains ODbL attribution and source provenance; Natural Earth is identified separately. Glyphs carry SIL OFL; sprite derivatives retain Mapzen MIT notice. Runtime BSD/MIT/other notices are bundled under `frontend/public/assets/licenses/`. The inspected `@maplibre/mlt` notice offers MIT or Apache-2.0; the license guard now recognizes that exact expression. This is an internal prototype, not a public dataset redistribution approval.

Upstream references: [extracting a global overview](https://docs.protomaps.com/guide/getting-started), [local styles/fonts/sprites](https://docs.protomaps.com/basemaps/maplibre), [pinned asset repository](https://github.com/protomaps/basemaps-assets/tree/028c18f713baecad011301ff7a69acc39bcc2ae7), [OSM rights](https://www.openstreetmap.org/copyright).

## Explicit preparation

Map data is not committed to Git and is not downloaded by the browser. Use a content root served by the desktop app. On the normal SSD checkout this is the checkout root; on a test server pass the same root to `create_app`. Use a disposable root first.

Obtain the official [go-pmtiles 1.31.2 release](https://github.com/protomaps/go-pmtiles/releases/tag/v1.31.2) and review the executable before running it. The Darwin ARM64 ZIP inspected for this prototype is 15,963,714 bytes, SHA-256 `40528f7f616fcbf91207cd48c8fc023d213f6d86c0cbf1f748732803d1880f3d` (local transfer hash; no signature claim).

```sh
# Plan only; no network or installation.
python3 scripts/prepare_map_overview.py --root /absolute/content-root
# Explicit transfer into staging, complete hash verification, then activation.
python3 scripts/prepare_map_overview.py --root /absolute/content-root \
  --pmtiles-tool /absolute/path/to/pmtiles --confirm
```

Use a canonical, non-symlink root. Preparation requires approximately 60 MB free for extraction/archive/staging headroom and HTTPS access to the pinned build and asset archive. An installed matching package is verified and skipped. A mismatched existing package is preserved and fails with an explanation; updates/removal belong to MAP-02. Preparation never touches M4 `maps/raw/` or `maps/derived/`.

The downloaded snapshot may eventually be retired upstream. In that case retain the known-good local package; a replacement snapshot requires a new reviewed manifest, never silently substituting current data.

## Validation and limits

Budgets were set before measuring: first render ≤5 s, warm pan/zoom settle ≤1 s, aggregate Chrome process RSS ≤1 GiB, content/dependencies ≤100 MB. Browser validation uses the production build with all non-loopback browser requests blocked, not a mock map. Physical Wi-Fi was not switched off. The host is **Apple M5, 24 GiB**, not the target M1.

Final [browser evidence](../evidence/maps/map01/browser.json): first render 412 ms; zoom settles 507–516 ms; reload 958 ms; peak browser process RSS 951,792 KiB; sampled process CPU delta 3.49 seconds across the exercise. No external requests, page errors or failed map requests; 320 px layout has no horizontal overflow. CPU delta is an observation, not a device-independent utilization/energy benchmark. Browser-process sampling does not represent total system pressure. Memory remains substantial and requires target-M1 validation.

The full Python suite passed **411 tests** with optional web dependencies installed; 17 map/provisioning/legacy-map tests passed again after the final preparation guard. Shell syntax and both required planning commands passed. Shared contracts passed 72 vectors and UI foundations passed 47 assertions. Production builds passed with the pinned tools, including instrumented fresh online and offline installs. The lazy map bundle produces a Vite size warning (about 1.12 MB uncompressed plus a 0.52 MB worker), documented rather than hidden. The release/license check passed. The online dependency audit retains two existing npm tool advisories, both classified unreachable for the exact re-instrumented ci/build commands with positive controls; no new applicable map-runtime advisory was found. See [checks](../evidence/maps/map01/checks.json) and [dependency audit](../evidence/maps/map01/dependency-audit.json).

The first browser attempt exposed a missing bundled worker; a later zoom test exposed fail-fast range-slot contention. Both were fixed before the passing run. Worker/cache limits and disabled label fades reduced the measured memory/settle time. Backend fixtures cover random/suffix/invalid ranges, validators, corruption after verification, missing data, symlink escapes and root replacement. Existing M4 tests remain in the regression suite.

To reproduce browser checks, run the compiled app against a disposable provisioned root, then:

```sh
PLAYWRIGHT_MODULE=/absolute/path/to/playwright/index.mjs \
  MAP_TEST_OUTPUT=/absolute/evidence-directory \
  node scripts/validate_map_viewer.mjs
```

The harness uses installed Chrome and loopback port 8767 by default; override `CHROME_PATH` and `MAP_TEST_ORIGIN` as needed. It records screenshots, requests and resource measurements. Playwright is a test-only dependency, not shipped with the app.

Before marking MAP-01 accepted, run the same workload on the supported 8 GB M1 with external network disabled and record memory pressure/swap, cold startup, zoom, reload and actual SSD disconnect/reconnect. Regional seams remain MAP-02. No current M4 workflow is retired by this PR.

## PR #36 review correction

The initial macOS and Linux CI runs passed unit tests, frontend builds and dependency audits but failed the upgrade/rollback rehearsal: its source snapshot omitted `config/map-viewer.json`, which the new server needs at startup. The rehearsal now includes that exact public application manifest, while continuing to exclude other configuration and personal files. Baselines from before MAP-01 remain supported. A regression test covers candidate export, old/new baseline exports and private-configuration exclusion.

Local revalidation: seven rollback boundary tests and `scripts/validate_release_rollback.py --baseline c142608 --report /tmp/map01-review-rollback.json` passed using the locked test environment and synthetic content with Python network connections denied. This correction does not change runtime mapping or the pending M1 acceptance gate.

## M1 acceptance runbook

### One-command offline runner

Use the checked-in runner to collect browser, system-memory, swap, cold-start,
machine, manifest, and manual acceptance evidence on the target M1. Before
disconnecting the network, stage the pinned production UI, SSD Python runtime,
Node, Playwright module, and Chrome. The script does not install dependencies,
fetch data, change network settings, start Ollama, or eject the SSD. It starts
and stops only its own loopback UI server on port 8767.

Start Terminal from your home directory so the shell does not hold the SSD as
its working directory. Then disconnect Wi-Fi, Ethernet, VPN, and tethering and
run:

```sh
cd ~
PLAYWRIGHT_MODULE=/absolute/path/to/playwright/index.mjs \
CHROME_PATH='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
python3 /Volumes/OFFLINE-KIT/offline-kit/scripts/run_map01_m1_acceptance.py
```

Replace `/Volumes/OFFLINE-KIT/offline-kit` with the actual checkout path if
needed. The runner verifies it is on an 8 GiB Apple M1, checks the production
bundle and every pinned map asset, runs the missing/corrupt asset fixtures,
starts the local server, and invokes the browser harness. It samples Chrome
RSS, `vm_stat`, swap, `memory_pressure`, and the macOS kernel pressure level
once per second. It also runs the offline M4 Atlanta query and saves its JSON
result. After stopping its server, it asks for the manual attribution, safe SSD
eject/reconnect, catalog, and Chat results. Do not eject the SSD until the
runner says the test server has stopped. Use the normal safe-eject workflow;
never pull the drive during a write.

The runner writes `browser.json`, `manual-checks.json`, screenshots, fixture
test output, preflight metadata, and server logs to a new timestamped folder
under `docs/evidence/maps/map01/m1/`. A nonzero exit or `passed: false` means
the gate remains open; inspect every recorded threshold and manual result.
The harness blocks every non-loopback browser request, while the operator
confirmation and interface snapshot record that external adapters were also
disabled at the OS level.

Run this gate on the supported Apple M1 MacBook Air with 8 GiB RAM and the installed encrypted OFFLINE-KIT SSD. Record the commit, macOS build, browser version, model identifier, package manifest hash, and test date. Use the production build and a verified package. Keep the machine on power, close unrelated applications, and record background load. The runner times server start through the first rendered map; the operator must supply the physical and existing-workflow results.

### Pass/fail thresholds

| Measure | Pass threshold | How to record |
| --- | ---: | --- |
| Cold app/server start through map ready | ≤30 seconds | Start from stopped app/server; record elapsed time through visible ready map. |
| First map render after opening Maps | ≤5 seconds | Harness `firstRenderMs`. |
| Three warm zoom settles and keyboard pan | Each zoom ≤1 second; pan completes without error | Harness `zoomSettleMs` and `keyboardPan`. |
| Reload render | ≤5 seconds | Harness `reloadRenderMs`. |
| Chrome process RSS | ≤1 GiB peak | Harness aggregate browser-process RSS. |
| System swap growth during run | ≤512 MiB | Compare harness initial/final `vm.swapusage`; report OS memory pressure samples alongside. |
| Installed map content | ≤100 MB | Harness verified package byte count. |
| Network isolation | Zero external requests; no map/font/style failure | Disable Wi-Fi and other network interfaces; harness also blocks non-loopback browser requests. |
| SSD recovery | Map reports unavailable after eject; returns ready after reconnect/restart | Manual checklist and screenshots/logs. No corrupt or partial package is reported ready. |
| Existing workflows | Existing M4 GeoPackage/CLI query, local catalog and chat smoke checks pass | Record commands/results; no M4 data migration. |

A failed threshold blocks MAP-01 acceptance. Report memory pressure as the macOS-reported state and include initial, peak and final samples; do not substitute browser RSS for system memory. More than 512 MiB swap growth or a transition into sustained warning/critical memory pressure is a failure. A cold start and SSD recovery are manual because the harness attaches to an already running server. These thresholds are acceptance limits for this gate, not claims that the hardware has already met them.

### Step-by-step offline procedure

1. Before disconnecting, confirm the M1 checkout is at the candidate commit, build the production UI, verify the global package against `config/map-viewer.json`, and stage Node/Playwright/browser/test tools. Record `git rev-parse HEAD`, `sw_vers`, browser version, model/RAM, and `shasum -a 256 config/map-viewer.json`.
2. Run the read-only plan first. Ensure at least 60 MB staging headroom and confirm the SSD mount identity. Do not install, replace, or delete a package on the user’s only copy during this test; use the already verified package and a disposable copy for corruption tests.
3. Stop the app/server. Disable Wi-Fi and any other network adapters, disconnect Ethernet/tethering, and record the operating-system network state. Keep the test server bound to `127.0.0.1`. Start a timer, launch using the documented offline launcher, open Maps, and stop timing when the ready message and rendered labels appear. Record cold start seconds.
4. Run `python3 scripts/run_map01_m1_acceptance.py` as described above. It starts the loopback server, measures cold start through the rendered map, invokes the browser harness with truthful M1/network metadata, and records manual checks after the harness completes. Preserve its JSON, screenshots, logs, and browser request list. A harness report alone cannot pass while the manual record is absent or says `passed:false`.
5. Exercise the map: verify country/coastline labels and attribution; perform three zooms, keyboard pan, Retry, reload, and open/close/reopen Maps. Confirm no external requests, console/page errors, broken glyphs/sprites or horizontal overflow. Record memory-pressure and swap measurements before, at peak, and after the full run.
6. For recovery checks, use a disposable package/root to test missing and checksum-corrupt assets; status must be unavailable and must not serve data as ready. For the actual SSD check, safely eject it through the normal app workflow, confirm Maps reports unavailable, reconnect it, and record whether readiness recovers immediately or needs an app restart. Never unplug during a write or format/clean the SSD.
7. The runner records the existing M4 GeoPackage/CLI Atlanta query. Confirm its provenance in `m4-query.stdout.json`; also browse the local catalog and run the local Chat smoke check while offline. Confirm no map change rewrites M4 sources or derived data.
8. Review the runner-generated JSON, logs, screenshots, hardware/network metadata and all thresholds. Mark MAP-01 accepted only after every gate passes and the evidence is reviewed; otherwise record failures and fixes, rerun the affected workload, and keep MAP-02 gated.

The generated manual record includes operator label, physical network confirmation, attribution, fixture, memory-pressure, eject/reconnect, M4 query, catalog and Chat results. The overall report also records the date, device, exact commit, manifest hash, browser and raw pressure/swap samples. Store and review the whole timestamped folder under `docs/evidence/maps/map01/m1/`; use initials or a role label instead of a full name.

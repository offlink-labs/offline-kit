# MAP-03 SSD integration evidence

**Status — 2026-11-22:** Technical acceptance is finalized for the tested r7 desktop workload on the 8 GiB Apple M1. See [technical acceptance and recovery limitations](TECHNICAL_ACCEPTANCE.md) and the [machine-readable sign-off](technical-acceptance-2026-11-22.json). Exact-hash license approval and release/provenance clearance remain separate blockers. Original failed/incomplete evaluations are preserved.

The historical implementation and runner notes below remain evidence of their dates. Earlier pending target-device statements are superseded only for the scope of this sign-off. The accepted runs used the r7 checkout via the Mac-hosted collector; historical `offline-kit-main` command examples are not the current run instructions.

## Implemented

- Explicit, bounded `POST /api/maps/imports/scan`; scanning is read-only and
  does not create directories or watch the filesystem.
- Fixed import layout:
  `maps/imports/<id>/<edition>/manifest.json` and `region.pmtiles`.
- Bounded discovery, descriptor-based no-follow opens, manifest/bounds/license
  validation, PMTiles v3 header verification, and full size/SHA-256 checks.
- Explicit consent plus the previewed SHA-256 are required to install. The
  importer copies into a private staging directory, rechecks source identity
  and digest while copying, fsyncs and promotes the verified edition, then
  registers it. A failed registry update can be recovered only by retrying the
  explicit install after validating the promoted package.
- Imported packages are listed and served through the verified local
  byte-range endpoint, can be selected as the detailed map layer, and can be
  removed from managed storage with consent. Removal preserves the imported
  source directory.
- Conflicting catalog IDs, ambiguous duplicate import editions, changed
  preview hashes, corrupt archives and unsafe paths fail closed. Imported
  manifest paths and install-state claims are ignored.
- The existing M4 `maps/raw/` and `maps/derived/` workflow is untouched.

## Verification

The Python regression run passed 54 tests across MAP-03 imports, MAP-02
packages, MAP-01 viewer, M4 maps and travel. The frontend production build and
TypeScript check passed; Vite reported its existing large MapLibre chunk
warning.

A real 43,270,835-byte Portugal PMTiles archive was copied into a disposable
test root on the mounted `/Volumes/OFFLINE-KIT` volume. Scan, consented install,
registry listing, a 16 KiB HTTP byte-range response, removal and preservation
of the original import all passed. The disposable test root was removed after
the run. Archive SHA-256:
`bef8d959842e068ee092b12753ebd5f234290b0f43b1486aed629320a9c5d6b9`.

Commands used for regression checks:

```sh
python3 -m unittest tests.test_map_imports tests.test_map_packages tests.test_map_viewer tests.test_maps tests.test_travel -v
PATH=/Volumes/OFFLINE-KIT/offline-kit/.build-tools/bin:$PATH npm run build
```

## Historical acceptance checklist (technical items reconciled above)

- Exercise attach, scan, import, viewer use, removal and remount/mount-loss on
  the target 8 GB M1 system, including unplug/error recovery and a second scan.
- Confirm validated package source, snapshot date, license obligations and
  attribution for packages intended for user distribution.
- Run the complete MAP acceptance matrix and record startup, tile-seek latency,
  peak memory, storage headroom and offline network behavior against numeric
  pass/fail budgets selected before measurement.

## Target-M1 evaluation runner

`scripts/run_map03_m1_acceptance.py` automates the MAP-03 target workflow in two
phases. It accepts only macOS on an 8 GB Apple M1 and the canonical mounted
`/Volumes/OFFLINE-KIT/offline-kit-main` checkout. It does not change network
settings or eject the SSD. OS-level network isolation and the physical
eject/remount remain operator actions.

### Prepare the candidate

Before disconnecting the network, stage the production UI, offline Python,
Node, Playwright and Chrome on the M1. Put one reviewed PMTiles candidate in
`maps/imports/<id>/<edition>/` with its `manifest.json` and `region.pmtiles`.
Keep its ID out of the installed registry and trusted production catalog. The
runner refuses candidates over 100 MB, preexisting installed IDs, invalid
manifests, insufficient free-space headroom, or a missing verified world
overview. The test temporarily installs and removes the managed copy; the
original imported files remain in place. It requires explicit operator consent
for this cycle.

For technical evaluation to become overall MAP-03 acceptance, obtain a written
human redistribution decision for the exact package hash. Save the decision
as JSON with these fields: `package_id`, `sha256`, `decision` (`approved`),
`reviewer`, `decision_date`, and `distribution_scope`. The runner checks that
the decision approves the same package ID and hash and includes the other
fields; it does not interpret or make the legal decision.

### Phase 1 — offline import and viewer run

Build and stage everything while online, then disconnect Wi-Fi, Ethernet,
VPN and tethering. Confirm the offline M4 GeoPackages are available. Start the
command from `/` so the shell does not keep the SSD as its current directory;
the runner itself remains bound to loopback:

```sh
cd /
PATH=/Volumes/OFFLINE-KIT/offline-kit/.build-tools/bin:$PATH \
PLAYWRIGHT_MODULE=/absolute/path/to/staged/playwright/index.mjs \
/Volumes/OFFLINE-KIT/offline-kit-main/projects/offline-lab/.venv/bin/python \
  /Volumes/OFFLINE-KIT/offline-kit-main/scripts/run_map03_m1_acceptance.py \
  --phase run --package-id portugal-area-candidate --edition 2026-11-16-z11
```

Set `PLAYWRIGHT_MODULE` to the staged local Playwright module. The runner
checks interface state and asks for confirmation, runs focused regression
fixtures and the offline M4 Atlanta query, times an explicit import scan and
consented install, measures the cold and 30 warm 16 KiB HTTP ranges, restarts
the server, and runs a browser check for overview and regional rendering,
attribution, retry, reload, zoom, keyboard pan, external requests, RSS and
system swap. It also asks the operator to verify local Catalog and Chat.

If phase 1 passes, the runner prints the evidence directory and exits with the
server stopped. Only then use Finder's safe-eject action. Confirm the volume is
absent, reconnect it, and verify that it returns at `/Volumes/OFFLINE-KIT`.

### Phase 2 — remount and completion record

Run the resume phase against the exact report directory printed by phase 1.
The package ID and edition must match, the remounted APFS volume UUID must
match the initial run, and the import must still scan as valid with the same
SHA-256. It records the remounted device identifier and repeats the offline
test cycle after remount.

```sh
cd /
PATH=/Volumes/OFFLINE-KIT/offline-kit/.build-tools/bin:$PATH \
PLAYWRIGHT_MODULE=/absolute/path/to/staged/playwright/index.mjs \
/Volumes/OFFLINE-KIT/offline-kit-main/projects/offline-lab/.venv/bin/python \
  /Volumes/OFFLINE-KIT/offline-kit-main/scripts/run_map03_m1_acceptance.py \
  --phase resume --package-id portugal-area-candidate --edition 2026-11-16-z11 \
  --report-dir /Volumes/OFFLINE-KIT/offline-kit-main/docs/evidence/maps/map03/m1/<timestamp> \
  --license-review /absolute/path/to/counsel-decision.json
```

`passed: true` requires both technical runs, the confirmed eject/remount,
successful post-remount rescan and app checks, and a matching written human
license decision. The runner also records whether Maps showed unavailable
while disconnected and returned to ready after reconnection. Missing or
conditional legal approval leaves the technical results in the report but
keeps overall MAP-03 acceptance incomplete. Inspect
`evaluation.json`, `browser.json`, request/error logs, screenshots, and
`server.log`; a failed exit or `passed: false` blocks closure. If the runner
reports `cleanup_pending`, inspect the managed package registry before any
retry. Never remove the original import to clean up a failed evaluation.

The mounted-volume run is a real SSD-volume check, but it is not target-M1,
physical unplug/remount, offline-network, or performance evidence. MAP-03 must
not be marked complete until those remaining gates pass.

## Acceptance preflight — 2026-11-18

The documented M1 acceptance runner was invoked from this checkout. It stopped
at its hardware guard: the available development host is an Apple M5 with
24 GB RAM, not the target 8 GB M1. No M1 acceptance artifact was generated.
The target SSD is also the active workspace volume, so it was not ejected.
Network adapters were not disabled; offline-network acceptance was not run.

On the mounted `/Volumes/OFFLINE-KIT` volume, a 43,270,835-byte Portugal
candidate archive (SHA-256 above) was timed through the same scan/install/range
flow. On this M5 host, scan took 0.023 s; consented install took 0.115 s;
removal took 0.002 s. Five 16 KiB range requests took 19.22 ms cold (including
first-use integrity verification), then 0.74–0.90 ms warm. This is a small
development-host fixture with an in-process HTTP test client; it is not a
browser-render, M1, offline-network or target performance result.

The candidate archive passed `pmtiles verify`. `pmtiles show` reported PMTiles
v3 vector tiles, Protomaps schema 4.15.2, bounds `-31.3,30.0,-6.0,42.2`, zoom
0–11, and OSM replication timestamp `2026-11-16T04:00:00Z`. Its metadata names
Protomaps Basemap and says its layers derive from OpenStreetMap and Natural
Earth. This establishes archive-level metadata and integrity, not the accuracy
of the rectangular coverage window or independent source completeness.

### Source and license review

Protomaps describes its basemap tiles as an ODbL Produced Work derived from
OpenStreetMap and requires visible OpenStreetMap attribution in web maps and
native apps. Its data-license notice identifies Natural Earth as public domain
and lists other layer-specific sources/licenses; the selected style and layer
set must be checked for any additional sources before distribution. Natural
Earth's own terms likewise release its published raster/vector data to the
public domain. See [Protomaps download guidance](https://docs.protomaps.com/basemaps/downloads),
[Protomaps data licenses](https://github.com/protomaps/basemaps/blob/main/LICENSE_DATA.md),
[OSM attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines),
and [Natural Earth terms](https://www.naturalearthdata.com/about/terms-of-use/).

This source review confirms the publisher's stated classification and the
required visible OSM credit. It does not decide whether this particular clipped
archive is a Produced Work or Derivative Database under all distribution
scenarios. Human legal review and a package notice/redistribution decision are
still required before shipping the archive. Current map UI attribution names
OpenStreetMap, Protomaps and Natural Earth; the selected import itself must
retain its source/license notice in its manifest.

### Pre-registered MAP-03 performance budgets

Use these budgets before recording target-M1 results. They reuse the MAP-01
render/resource limits and add importer-specific thresholds:

| Measure | Pass threshold | Measurement |
| --- | ---: | --- |
| Cold start through ready map | ≤30 s | Stopped server to rendered ready map |
| First render / reload | Each ≤5 s | Browser harness timings |
| Warm zoom settle | Each ≤1 s | Three zooms in the browser harness |
| Browser process RSS | ≤1 GiB peak | Sample aggregate browser RSS |
| System swap growth | ≤512 MiB | Initial/final `vm.swapusage`; record pressure samples |
| Import scan | ≤10 s for archives up to 100 MB | Timed explicit scan on target SSD |
| Consented copy/install | ≤30 s for archives up to 100 MB | Preview through registered/verified state |
| Regional range request | Cold ≤500 ms; warm p95 ≤250 ms for 16 KiB | At least 30 requests after recording first-use verification separately |
| Map storage | Managed global plus installed regional archive ≤100 MB | Verify actual package byte counts |
| Import headroom | Free space ≥ archive size + 20 MiB | Record before installation; source remains preserved |
| Offline behavior | Zero external requests; map, fonts, style and region load | Disable all non-loopback interfaces and capture request log |

The measurements above cover only a development-host sample and do not pass
these target-M1 budgets. The full target run still needs the cold/warm map
render, 30-request range sample, system memory/swap samples, network isolation,
safe eject/remount and retry checks, and offline M4/catalog/Chat smoke checks.

## Recheck — 2026-11-19

On the available Apple M5 MacBook Air (24 GB RAM), the focused regression
command above was rerun: all 54 MAP-03 imports, MAP-02 packages, MAP-01 viewer,
M4 maps and travel tests passed. The frontend production build and TypeScript
check also passed. Vite emitted its existing large MapLibre chunk warning.
These checks use test fixtures and do not close the target-M1 acceptance gate.

This host is not the target 8 GB M1, and `/Volumes/OFFLINE-KIT` is both the
active workspace and mounted test volume. It was not ejected, and network
interfaces were not disabled. Consequently, physical attach/eject/remount,
target performance/resource measurements, and zero-external-request offline
acceptance remain unrun. The candidate PMTiles archive is not present in the
mounted workspace for a fresh byte-level verification. Its previously recorded
hash and publisher metadata remain evidence of that earlier archive only; the
human redistribution decision, approved boundaries, and final package notice
remain open. No MAP-03 completion claim is made from this recheck.

The primary-source license references above were reviewed for the package
readiness checklist. Protomaps' attribution/data-license guidance requires
visible OpenStreetMap credit and makes other notices depend on the selected
layers and style; Natural Earth's published datasets are public domain. The
final archive's exact layer/style inventory is still needed to decide which
additional notices apply. See [Protomaps download guidance](https://docs.protomaps.com/basemaps/downloads),
[Protomaps data licenses](https://github.com/protomaps/basemaps/blob/main/LICENSE_DATA.md),
[OSM attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines),
and [Natural Earth terms](https://www.naturalearthdata.com/about/terms-of-use/).
These publisher statements do not resolve the human decision on whether this
specific regional extract may be redistributed under the intended scenario.

## Runner implementation check — 2026-11-19

The new runner's helper tests and the existing MAP/M4 focused regression set
passed: 59 tests total. Python byte-compilation, Node syntax validation for
`scripts/validate_map03_browser.mjs`, and `git diff --check` also passed. The
runner was invoked on this host and correctly stopped at its hardware guard:
Apple M5 / 24 GB, not the required 8 GB M1. It created no M1 evaluation
artifact. The full two-phase runner still needs to be executed on the target
device with a validated candidate under `maps/imports/`.

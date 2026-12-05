# Mobile compatibility and validation

Status: all device checks below are pending. Documentation and image creation are not runtime evidence.

## Target matrix

| Device/context | Core offline | SSD selection/read | Share/edit | Drive |
| --- | --- | --- | --- | --- |
| User iPhone, Safari tab | Pending | Pending | Pending | Pending |
| User iPhone, Home Screen PWA | Pending | Pending | Pending | Pending |
| User iPhone, Chrome tab | Pending | Pending | Pending | Pending |
| Mac, Safari | Pending | Pending | Pending | Pending |
| Mac, Chrome | Pending | Pending | Pending | Pending |

Record exact device, OS, browser version, installation context, drive model, filesystem/encryption, cable/hub and available storage. iPhone Chrome and desktop Chrome must be measured separately. Additional platforms can be added when tested.

## Browser prerequisites and fallbacks

The provisional iPhone folder-selection floor is iOS/Safari 18.4, which introduced iOS support for file inputs with `webkitdirectory` ([WebKit release notes](https://webkit.org/blog/16574/webkit-features-in-safari-18-4/)). This API prerequisite is not a validated support claim. Record the tested Chrome version separately, and verify Safari tabs, Chrome tabs and Home Screen mode independently; do not infer results across contexts or from desktop Chrome.

Detect folder-selection support and test an actual selection/read. If unavailable or unusable, offer a separate catalog file picker for metadata browsing and an individual-file picker for opening one selected item. Match the chosen item by size and checksum before binding it to a catalog entry; a filename alone is insufficient. Show the selected item's size before verification and process large files incrementally. These fallbacks require their own device checks and do not promise directory enumeration, pack import, persistent access or the full MOB-R02/R06 workflow. Previously saved content remains usable where the required storage APIs work. If a needed API is missing, disable that action with an explanation and offer a tested compatible browser/OS route; never claim support from feature detection alone.

## MOB-01 probe protocol

Use the existing encrypted SSD without modifying its layout. Start with a designated test content folder containing a synthetic catalog, small text/PDF and a user-owned large movie. The disposable probe needs only an offline shell, basic readers, selection instrumentation and a single-file OPFS experiment. Its private HTTPS origin and service-worker scope are separate from the production origin chosen in MOB-02. It does not require the production exporter, pack manager, update flow or migrations.

1. Install the probe over HTTPS and wait for its required assets to cache.
2. Enable airplane mode and disable Wi-Fi. Relaunch from Home Screen.
3. Connect and unlock the drive, then select the designated content folder. Also exercise the separate catalog/individual-file fallback.
4. Read catalog and PDF. Measure elapsed time and phone storage before/after selection.
5. Open the movie and seek near the end. Measure staging growth, memory symptoms, startup and seek time.
6. Switch apps, lock the phone, reopen shortly and after an extended interval, then force-close/relaunch. Record access retention and exact reselection steps.
7. Unplug during reading. Reconnect, select the same root, then try a different library. Record what identity checks and reselection the APIs permit.
8. Explicitly copy one small synthetic file to OPFS, verify size/hash, unplug and reopen it offline. Repeat with an interrupted write. Record API behavior, leftover temporary bytes and the probe's cleanup actions; production restart reconciliation is a MOB-05 gate.
9. Delete the probe's phone copy and temporary data, verify the original is intact, and record storage accounting. This does not validate pack membership or production deletion transactions.
10. Repeat selection/read measurements across approved existing roots such as knowledge, maps and media, or representative synthetic equivalents. Follow the [selection boundary](storage-and-content.md#ssd-selection-boundary): never select the entire SSD. Record each root's file count, nesting depth, total bytes, largest file and unrelated synthetic sentinel files. Measure selection completion/cancellation, time to first read, and temporary storage before selection, before opening any content, during reads and after cleanup. Ensure non-catalog entries are not imported or shown. A catalog filter cannot prevent OS staging during folder selection; record any such staging separately. Bound the experiment by agreed phone free-space and storage-growth limits, starting small and stopping if exceeded. If a representative run is unsafe or unavailable, mark it blocked rather than extrapolating from the small fixture.
11. Repeat relevant flows in Safari and Chrome tabs and Home Screen mode. Record browser/OS staging independently of app-managed copies, as well as fallback limitations.

Completion requires results for every probe case and an explicit go/no-go decision on the SSD workflow. If temporary copying, missing APIs, representative-library behavior or access loss prevents the intended experience, document the measured constraint and decision before MOB-02. Do not automatically replace the user's SSD-first goal with another product scope. Probe success is feasibility evidence, not production acceptance.

## Production acceptance ownership

| Milestone | Required repeat checks in the production app |
| --- | --- |
| MOB-02 | HTTPS installation, cache readiness, offline launch, service-worker scope and safe updates |
| MOB-03 | Exported per-root catalogs, multiple library bindings, provenance display, identity/reselection and malformed inputs |
| MOB-04 | Supported readers, large-media seeking, positions, app resume and disconnection recovery |
| MOB-05 | Item/pack saving, size/hash verification, unplugged reading, cancellation, quota failure, restart recovery, shared retention and removal accounting |

The MOB-01 probe does not depend on these production implementations. Later milestones rerun the applicable cases against their own app commit and supported device matrix.

## Later milestone checks

- Catalog: corrupt JSON, unknown schema, duplicate IDs, bad pack references, unsafe paths, changed revision, missing files, very large catalogs, multiple roots, registered/personal provenance, missing dates and local-versus-publisher verification labels.
- Storage: quota failure, partial copy, hash mismatch, duplicate imports, restart recovery, shared pack retention, failed deletion and browser eviction.
- Updates: offline launch, service-worker scope, update during playback/import, metadata migration and cache recovery.
- External apps: share support per file type, copy versus in-place editing, offline editor behavior, exported format and save destination.
- Drive: authorization in both browsers, per-file scope, import/export, conversion, token expiry, denied access, interruption and duplicate retry.
- Accessibility: VoiceOver, focus, text scaling, contrast, touch targets, keyboard and reduced motion.
- Privacy: zero external requests for baseline offline flows, no credentials in exports/logs, untrusted preview handling.

## Evidence record

For every case record case ID, MOB milestone, timestamp, app commit, environment, fixture size/hash, steps, observed result, elapsed time, storage readings, pass/fail/blocked, and recovery actions. Mark simulated/browser-automation results separately from hardware results. Keep fixtures synthetic or licensed and remove private filenames from published evidence.

Automated WebKit checks supplement real iPhone checks. Desktop emulation alone cannot validate USB access, encrypted-drive unlocking, OS file staging, memory pressure or app suspension.

## Planning-package validation

Validate JSON syntax and the example against the proposed schema. Check local Markdown links and final changed paths. Runtime compatibility remains pending until implementation and device checks.

## Accepted Maps integration — 2026-11-15

MAP-04 adds actual-device map checks to relevant MOB-01 evidence: random reads of representative PMTiles, offline reload after force quit/restart, low storage/eviction, interrupted transfer, checksum failure, dependency completeness, source/host disconnection and attribution/accessibility. Record device/browser/context, package snapshot and bytes, peak memory/storage, latency and battery observations. Agree numeric performance budgets before measurement. A successful small-file selection probe does not pass this gate. Record a browser/native decision and supported limits before advertising phone-local Maps.

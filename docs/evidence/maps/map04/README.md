# MAP-04 iPhone offline maps acceptance plan

**Status: iOS Simulator installed; physical-device acceptance remains open.**
This record makes the MAP-04 test workload and proposed numeric budgets
concrete. Xcode 26.6 with the iOS 26.5 Simulator runtime is installed, and an
iPhone 17 Pro simulator booted successfully. Simulator results are not physical
iPhone evidence and cannot close the device gate. An accepted regional PMTiles
package and production phone-local storage adapter are still unavailable.
An exploratory Safari-in-Simulator run rendered the worldwide overview and an
Atlanta candidate layer from loopback-served local PMTiles; its limitations are
recorded in the [MAP-02 renderer evidence](../map02/README.md).

## Entry criteria

Run this plan only after:

1. MAP-02 approves package coverage, source/license, stable delivery, manifest,
   and an end-to-end rendered regional package.
2. MAP-03 has a verified import/registry contract and target-device lifecycle
   findings that can be reused without assuming iPhone SSD mounting.
3. The phone build has a local PMTiles random-access adapter, local style,
   glyph and sprite dependencies, and explicit copy/verification/removal flows.
4. A disposable HTTPS test origin and the exact candidate commit/package hashes
   are recorded. Never use the user's only copy of data for corruption tests.

These entry criteria are currently unmet. The candidate extracts have not
passed redistribution review; the visible iOS Simulator render is exploratory
and did not use a production-approved regional package or network isolation.
MAP-03 acceptance still has target-device and provenance gates.

## Proposed pass budgets

These are concrete starting limits for the first controlled package, not
measured outcomes. Use the same package, device, OS, browser context and
brightness for paired runs. If the actual package exceeds a storage limit,
record the failure and reduce package scope; do not silently loosen the limit.

| Measure | Proposed pass limit | Method |
| --- | ---: | --- |
| Cold open from installed PWA to ready map | <= 10 s | Five airplane-mode launches; record each time, report median and worst. |
| Offline reload after force quit | <= 10 s | Five launches after force-quitting Safari/Chrome or the Home Screen app. |
| Pan/zoom to settled visible detail | <= 2 s | Ten scripted/manual pan and zoom actions; all must settle without missing assets. |
| Local random PMTiles range read | <= 1 s p95 for 1 MiB reads | 100 reads across low-, middle-, and high-zoom offsets; report p50/p95/max. |
| Phone-local regional package | <= 500 MiB | Exact verified package bytes; global overview and dependencies reported separately. |
| Install staging headroom | <= 2x package bytes + 100 MiB | Measure app-managed temporary growth; browser/OS staging reported separately. |
| Peak app/browser process memory | <= 512 MiB above idle baseline | Sample available process memory at least once per second; report method and limitations. |
| Battery overhead | <= 5 percentage points above a matched 15-minute idle run | Same device, brightness, radios, temperature and duration; report charge granularity. |
| External requests in offline flows | 0 | Airplane mode plus browser request log; no failed external request may be hidden as fallback. |
| Package readiness/integrity | 100% | Every required asset present; exact byte count and SHA-256 pass; interrupted/corrupt package never shows ready. |

The product owner should accept or revise these proposed budgets before the
first measurement. Record the accepted values and rationale in this file before
running the timed cases.

## Device and case matrix

Run independently for iPhone Safari tab, iPhone Chrome tab, and Home Screen
PWA (Safari-installed). Record exact iPhone model/storage, iOS build, browser
version, install mode, free space, package ID/edition/bytes/hash, app commit,
test date, power/thermal state, network state and accessibility settings.

| Case | Procedure | Required result | Status |
| --- | --- | --- | --- |
| D1 Offline baseline | Install/cache while online, enable airplane mode and disable Wi-Fi; cold-open and render the global map. | Readiness with 0 external requests and visible attribution. | Blocked: device/assets unavailable |
| D2 Regional install | Explicitly select one approved package; record required free space, copy progress, cancel and resume. | No cellular/background transfer; completion only after full verification. | Blocked: package/phone adapter unavailable |
| D3 Random reads | Exercise 100 representative PMTiles reads and pan/zoom in offline mode. | Meets accepted latency budget; no remote fallback. | Blocked: device/package unavailable |
| D4 Interrupted transfer | Terminate the app during a disposable package copy; relaunch and retry. | Partial file is not ready; retry recovers without corrupting the source. | Blocked: device/phone adapter unavailable |
| D5 Checksum failure | Corrupt one byte in a disposable staged package and attempt verification. | Package is rejected and never appears installed/ready. | Blocked: device/phone adapter unavailable |
| D6 Dependencies | Remove or invalidate one style, glyph, sprite or renderer dependency. | Readiness fails with a specific local recovery message. | Blocked: complete phone asset bundle unavailable |
| D7 Force quit/restart | Force quit, relaunch; then restart phone and relaunch, all offline. | Installed package remains usable or reports explicit re-selection/recovery; no false-ready state. | Blocked: device unavailable |
| D8 Low storage/eviction | Use a disposable package and controlled low-free-space condition; observe OS eviction and app recovery. | No data loss outside disposable cache; user-owned packages are distinguished from evictable cache. | Blocked: device unavailable |
| D9 Host/SSD disconnect | In Pi/desktop-connected mode, disconnect host; separately test verified phone-local package. | Connected map becomes unavailable; local map remains only if its verified copy is complete. | Blocked: device and host setup unavailable |
| D10 Attribution/accessibility | Inspect attribution, VoiceOver labels, focus, text scaling, contrast and touch targets offline. | Attribution remains visible; no blocking accessibility failures in supported flows. | Blocked: device unavailable |
| D11 Battery/thermal | Run matched 15-minute idle and map interaction sessions. | Meets accepted battery budget; no thermal termination or unexplained background work. | Blocked: device unavailable |

Record every case as `passed`, `failed`, or `blocked`, with timestamps,
observations, elapsed time, storage before/during/after, memory samples, network
trace, battery readings, screenshots/log paths and cleanup confirmation. A
simulator/browser automation run must be labeled simulated and does not replace
the iPhone result.

## Browser versus native decision

Choose browser-only support only if Safari tab, Chrome tab and Home Screen
contexts all meet the accepted offline, durability, random-read, storage,
performance, accessibility and battery gates. If any required context cannot
keep the package and dependencies available after termination/restart or
reliably seek PMTiles locally, record **no-go for browser-only phone-local
maps** and evaluate a native MapLibre implementation. Pi/desktop-connected mode
may be retained as a separately labeled mode; it does not count as phone-local
offline support.

## Current decision and blocker

No architecture decision can be evidence-backed yet. Physical-device
acceptance is blocked by missing iPhone access and unmet MAP-02/03/package-
adapter entry criteria. The installed simulator can support exploratory UI and
WebKit checks, but cannot validate phone storage eviction, restart durability,
USB/SSD behavior, device memory pressure or battery behavior. The MAP-04
milestone remains open.

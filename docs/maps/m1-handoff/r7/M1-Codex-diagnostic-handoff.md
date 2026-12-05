# Codex handoff for the 8 GB M1: revision 7 Maps diagnostics

**First decision:** Diagnose the repeatable MAP-02 Chrome memory overrun. MAP-01 passed its retry. MAP-03 and MAP-05 have no M1 result in this session. The next useful experiment is a matched trace-on/trace-off comparison with per-process memory samples.

## Start here on the M1

Copy this guide to the M1’s internal disk and open Codex in an internal-disk folder. Give Codex this request:

> Read this handoff. Inspect my existing revision 7 bundle and reports, verify their identities, and prepare the paired MAP-02 diagnostic described below in this local workspace. Test the instrumentation with fixtures. Give me one exact Terminal command for the offline pair, its output directory, and instructions to stop or recover. I will quit Codex before measurement and reopen it with the results. Keep the acceptance bundle and previous attempts intact.

The operator can use this local workspace for preparation and later analysis:

```sh
mkdir -p "$HOME/Documents/M1-MAP02-diagnostics"
cd "$HOME/Documents/M1-MAP02-diagnostics"
```

## Evidence inventory

The prepared candidate is `408e21df6dc8cdc4927aed1937306eda845aea0a`. The guided launcher lives on the Mac; the candidate checkout and its Python runtime live on the SSD. Unlock and mount the volume at `/Volumes/OFFLINE-KIT`.

| Run | Relative to /Volumes/OFFLINE-KIT/M1-maps-r7 | What was observed |
| --- | --- | --- |
| MAP-01 initial | checkout/docs/evidence/maps/map01/m1/20261122T031355Z | Browser checks passed. Initial Wi-Fi snapshot was on; offline Catalog/Chat was unverified. |
| MAP-01 retry | checkout/docs/evidence/maps/map01/m1/20261122T120026Z | Automated and manual checks passed. Both snapshots offline; Chat and catalog confirmed; physical recovery ready. Cold start 3.257 s, first render 0.961 s, zero swap growth. |
| MAP-02 initial | MAP-02/evidence/20261122T040444Z | Chrome peak 1,222 MiB; 67 of 92 samples over budget. |
| MAP-02 retry | MAP-02/evidence/20261122T123125Z | Chrome peak 1,177 MiB; 61 of 91 samples over budget. Technical Fail, manual Incomplete. |
| Guided session | On the Mac: /private/tmp/m1-maps-r7._48_yj6d/RESULTS-INDEX.md | The guided run stopped at the Atlanta restoration confirmation. The subsequent preflight passed. Direct retries created their own evidence directories; the index may still show the first attempts. |

The MAP-02 retry includes `m1-report.json`, `browser/report.json`, and `browser/trace.zip`. Wi-Fi was off at both snapshots, all 91 pressure samples were normal, and swap growth was zero. The three regional ready times were 844, 837 and 321 ms. All nine warm zooms met the one-second limit. The intentional denied external control request passed. External application requests and unexpected map failures were zero.

### Reproduce the baseline from the reports

Run from an off-SSD directory. These commands read the existing reports and run packaged integrity preflight:

```sh
cd /
source /Volumes/OFFLINE-KIT/M1-maps-r7/environment.sh
git -C "$REPO" rev-parse HEAD
bash "$KIT/MAP-02 Acceptance.command" --preflight
/usr/bin/python3 - "$KIT/evidence" <<'PY'
import json, sys
from pathlib import Path
for run in ("20261122T040444Z", "20261122T123125Z"):
    folder = Path(sys.argv[1]) / run
    report = json.loads((folder / "m1-report.json").read_text())
    browser = json.loads((folder / "browser/report.json").read_text())
    samples = report["samples"]
    peak = max(samples, key=lambda s: s["chrome_rss_bytes"])
    over = [s for s in samples if s["chrome_rss_bytes"] > 1024**3]
    start = samples[0]["at"]
    print(run, "browser passed:", browser["passed"], "automated passed:", report["automated_passed"])
    print("peak MiB:", round(peak["chrome_rss_bytes"] / 2**20, 1),
          "peak at seconds:", round(peak["at"] - start, 1),
          "samples above budget:", len(over), "/", len(samples))
    if over:
        print("first crossing at seconds:", round(over[0]["at"] - start, 1))
PY
```

If the paths or commit differ, resolve the mount or run identity before interpreting results. For MAP-01 provenance, the guided preflight verified the pinned commit. The inner runner called Git from the launch directory `/` and recorded `unavailable` and a dirty fallback. Preserve that discrepancy alongside the passing retry. If maintaining the runner later, run its Git queries with `git -C "$REPO"` and test from outside the checkout.

## What the retry trace established

Seconds are relative to the first resource sample. To align trace events, read the Playwright context-options record in `trace.trace`: event wall time in ms = context wallTime + event monotonic time − context monotonicTime. Convert Python sample timestamps from epoch seconds to epoch milliseconds before joining.

| Elapsed | Aggregate Chrome RSS | Activity near the sample |
| --- | ---: | --- |
| 28.5 s | 1,009 MiB | Atlanta fixed views |
| 29.5 s | 1,052 MiB | First sample over budget, near Atlanta north edge at zoom 8 |
| 88.5 s | 1,177 MiB | Peak, between the Azores zoom-11 view and the first Madeira view |

The trace contained 3,092 screencast frames and 1,581 frame snapshots. Capture overhead is a hypothesis. The first crossing occurred before Portugal loaded. The samples identify temporal overlap; they cannot establish a leaking component, a particular allocation, or a frame-by-frame cause.

## Prepare the diagnostic pair in Codex

1. Use the **packaged** `$KIT/scripts/run_map02_m1_acceptance.py` and `$KIT/scripts/validate_map02_isolation.mjs` as the source of truth. The packaged browser harness contains a boundary adjustment. Inspect the actual files and record their SHA-256 digests, Chrome/Node versions, candidate commit, and original preflight exit status.
2. Stage diagnostic copies of the runner and harness on the internal disk. Parameterize their paths explicitly. The runner derives its package root from its own file location, imports a sibling MAP-01 helper, and launches subprocesses by path. Keep its package root, helper imports, server, Node, Playwright, Python and map assets pointed at the verified bundle. Point only the diagnostic harness and fresh output directories to the diagnostic workspace. Keep package verification enabled. Save the diagnostic source diff and hashes with the pair.
3. Provide two modes. **A** runs the existing Playwright tracing configuration (screenshots and snapshots on). **B** skips both trace start and trace stop. Use a fresh Chrome process, browser context and separate new output folder for each run. Preserve the explicit PNG screenshots and every map interaction in both modes, including all 81 fixed views, all seam probes, warm zooms, region switches and worldwide restoration. Preserve the network denial control and existing acceptance conditions.
4. In both modes, record matching wall-clock phase markers for region entry, warm zooms, seam probes, fixed views and overview restoration. Collect process samples approximately once per second. Use a single process snapshot per tick: PID, PPID, executable identity, RSS in KiB and a sanitized role (browser, renderer, GPU, utility, other). Keep the original Chrome executable inclusion rule and compute the aggregate from the same rows as the breakdown. If command-line flags are needed to infer role, persist only the classification. Keep Node/Playwright memory separate from the Chrome budget. Record unavailable samples explicitly.
5. Stage a single **offline pair command** in the local workspace. Run A then B under identical conditions, with fresh per-mode outputs and the same output storage medium. Record times, order, process exits and the exact command. A valid run can exit 1 solely because it exceeded the memory budget: save the report and still run the other mode if setup and workload completed correctly. Stop on integrity, isolation or startup failures. Confirm the previous test’s browser/server exited before the next run. If a small difference could be an order/cache effect, repeat B then A.
6. Before handing the command to the operator, test the parsing and aggregation on fixed process rows, including helper roles and missing data. Verify that process RSS sums agree with the aggregate, mode B skips tracing while retaining explicit screenshots, existing reports cannot be overwritten, and port 8778 conflicts are reported. Use temporary outputs. Keep diagnostic and acceptance verdicts separately labeled.

### Operator procedure

Prepare locally while connected if necessary. Save work, connect power, quit Codex, quit Chrome completely, stop the manually started viewer and stop the owned Ollama service. Turn off Wi-Fi and disconnect Ethernet, tethering and VPN; leave loopback enabled. Run the staged pair command from ordinary Terminal on the internal disk. Keep the SSD attached throughout MAP-02. Preserve each mode’s network snapshots, reports, screenshots, samples, phase markers and logs. Reopen Codex for analysis after measurement.

## How to reach a decision

- Validate both runs first: same browser version, region order and number of probes, successful browser isolation control, zero external application requests, timings within budget, complete samples, pressure, swap, and offline state before/after. Use the collector’s exact Chrome limit of **1,073,741,824 bytes**. Aggregate RSS can include shared pages; retain that metric for acceptance.
- For each mode, produce a table with peak aggregate MiB, time and phase of first crossing and peak, count of over-budget samples, and per-role RSS at the **same peak timestamp**. Compare peaks, the sustained plateau and the return toward baseline. Summing independent per-process maxima would inflate the total.
- If full tracing consistently adds enough memory to cross the limit, quantify the difference. Propose separating full-trace evidence collection from a resource-measurement run, with explicit review of the measurement protocol. A diagnostic pass in mode B leaves the existing MAP-02 acceptance failure in place.
- If both modes exceed the limit, identify which role grows and during which phases. Inspect renderer/map resource lifetime or GPU/tile resource behavior according to that evidence. If the difference is inconclusive, report the uncertainty and use a reversed pair before proposing a product change.
- Record manual regional recovery as **Incomplete** until observed. Keep the failed attempts and the MAP-01 pass. After a reviewed fix or measurement-protocol decision, use a fresh official MAP-02 run and complete the visible and recovery checklist. MAP-03/05 remain separate gates.

**Return to the operator:** the exact local pair command before measurement; afterward, the comparison table, evidence paths, first failing condition, likely explanations ranked by evidence, and the smallest next experiment or fix.

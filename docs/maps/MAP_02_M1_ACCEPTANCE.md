# MAP-02 — 8 GB M1 acceptance package

**Private test candidates; not approved for redistribution.** This package does
not publish anything, change network settings, install software, eject drives,
or modify the production catalog. Run from the SSD on the target Mac. The
prepared test-data directory is disposable; original archives are in archives/.

## Quick start: double-click launcher

In Finder, open this bundle and double-click **MAP-02 Acceptance.command**.
It opens a Terminal menu and chooses an existing Python environment with the
required imports. It never installs dependencies or changes network settings.

1. Choose **1 — Preflight** while still online. Resolve any errors first.
2. Quit Chrome and other heavy apps. Turn off Wi-Fi and disconnect Ethernet,
   tethering/hotspot and VPN connections; keep the SSD attached and power on.
3. Reopen the launcher, choose **2 — Automated M1 acceptance**, and type
   `OFFLINE` when ready. Allow up to 30 minutes. A headless browser runs, so no
   browser window is expected. Keep all networks disconnected.
4. After automation finishes, choose **3 — Start local viewer** for the initial
   visible check. Open `http://127.0.0.1:8778` in Chrome and follow section 3.
   Stop this server with Ctrl-C before changing any test files.
5. For missing/corrupt-file scenarios, start the server directly as shown in
   section 3: the launcher intentionally runs integrity preflight, which will
   reject deliberately altered files. In that Terminal, set `MAP02_PYTHON` to
   the Python path printed by the launcher, as shown in section 1. Restore
   the saved archive afterward.
6. Complete the manual-results template, restore connectivity, and return the
   evidence directory for review. A successful automated run alone does not
   mark MAP-02 accepted.

To run the launcher from Terminal instead:

```bash
bash "/Volumes/OFFLINE-KIT/map02-m1-acceptance-2026-11-21/MAP-02 Acceptance.command" --preflight
```

If Python selection fails, stay online and follow the prerequisites below.
For an existing custom environment, launch with:

```bash
MAP02_PYTHON=/absolute/path/to/venv/bin/python \
  bash "/Volumes/OFFLINE-KIT/map02-m1-acceptance-2026-11-21/MAP-02 Acceptance.command"
```

## 1. Before moving/disconnecting the M1

1. Save work. Arrange local access: disabling Wi-Fi/Ethernet will disconnect
   remote sessions. Keep these instructions available locally.
2. Use the 8 GB Apple M1, the project SSD and locally installed Google Chrome.
   Confirm enough free space (at least 2 GB for evidence; traces can grow).
3. Use a working ARM64 Python environment with the versions in
   `requirements-web.txt` (FastAPI, uvicorn, httpx and their dependencies).
   The handoff includes the SSD Python environment. Chrome must be installed on the target Mac. Stage/install
   missing dependencies through the normal approved setup **before** disconnecting.
   Node, Playwright modules, PMTiles CLI, built app, global assets and three
   candidate archives are included; no npm install or rebuild is needed.
4. In Terminal, change to the prepared bundle directory. Set the Python command
   to the existing environment, for example:

   ```bash
   cd /Volumes/OFFLINE-KIT/map02-m1-acceptance-2026-11-21
   MAP02_PYTHON=/absolute/path/to/working/venv/bin/python
   "$MAP02_PYTHON" scripts/run_map02_m1_acceptance.py --preflight
   ```

   Preflight verifies all bundled files and imports, Node, Playwright and Chrome.
   It does not claim M1 acceptance and can run while online. Stop on any error;
   do not bypass a checksum mismatch. The package contains only private local
   candidate URLs; do not click install/update buttons expecting public downloads.

## 2. Disconnect and run automated acceptance

1. Quit Chrome completely and other heavy apps. Plug the M1 into power.
2. Turn Wi-Fi off. Unplug Ethernet and USB tethering; disable hotspots, VPNs and
   other network connections. Leave the SSD connected. Record the prior state
   so you can restore it afterward. Do not disable the loopback interface.
3. Set `MAP02_CHECKOUT` to the absolute path of the updated workspace checkout.
   From the prepared bundle directory, run:

   ```bash
   "$MAP02_PYTHON" "$MAP02_CHECKOUT/scripts/run_map02_m1_acceptance.py" \
     --bundle-root "$PWD" --confirm-disconnected
   ```

   For the existing r7 bundle, use the workspace runner above. The launcher
   sealed into that bundle still contains the original 1 GiB gate.

4. The runner checks M1/8 GB identity, Wi-Fi and interface/default-route state,
   then launches its own loopback server and fresh headless Chrome. It runs
   isolation, three warm zooms per region, pan/seam checks and 81 fixed views.
   Wait for completion; allow up to 30 minutes. Do not reconnect mid-run.
5. Evidence appears in `evidence/<UTC timestamp>/`: resource samples, network
   snapshots, browser requests, screenshots, trace and logs. The runner closes
   its browser/server. Failures remain evidence; do not delete them or average
   failures away. Review `m1-report.json` and `browser/report.json`.

Automated thresholds: each region ready ≤5 seconds; each of three warm zooms
≤1 second; aggregate Chrome RSS ≤1.3 GiB (1,395,864,371 bytes); peak swap growth ≤512 MiB; sampled
pressure normal; zero external app requests and no unexpected map failures.
Resource sampling is approximately once per second and sums all Chrome
processes. The runner conservatively fails any non-normal pressure sample;
an operator still reviews sustained pressure. Timings end at app ready/idle,
so visible-label confirmation is separately required. Network is captured
before/after; the operator confirms it stayed disconnected throughout.

## 3. Visible offline and recovery checks

Remain disconnected. Start the test server in Terminal:

```bash
"$MAP02_PYTHON" scripts/map02_acceptance_server.py
```

Open Chrome at `http://127.0.0.1:8778`, choose **Explore maps**, then select each
regional detailed layer. Check labels, attribution, zoom/pan, and hide detail
to confirm global overview. Capture screenshots. High-zoom detail becomes coarse
at regional boundaries; decide whether this is acceptable with coverage disclosure.

For Atlanta failure/recovery, stop the server with Ctrl-C and close the test
page before each file change. Use only paths inside this bundle:

```bash
# Missing archive — retain the original as a recoverable backup.
mv test-data/maps/packages/regions/atlanta-area-candidate/2026-11-16-z12/region.pmtiles \
   test-data/maps/packages/regions/atlanta-area-candidate/2026-11-16-z12/region.pmtiles.saved
```

Restart server and reopen page. Confirm Atlanta unavailable and overview usable.
Stop server again. Create the corrupt *test copy*, leaving the backup intact:

```bash
printf 'deliberately corrupt disposable test archive' > \
  test-data/maps/packages/regions/atlanta-area-candidate/2026-11-16-z12/region.pmtiles
```

Restart/reopen; confirm corrupt/unavailable detail and usable overview. Stop the
server. Restore the original (overwrites only the deliberate corrupt test copy):

```bash
mv test-data/maps/packages/regions/atlanta-area-candidate/2026-11-16-z12/region.pmtiles.saved \
   test-data/maps/packages/regions/atlanta-area-candidate/2026-11-16-z12/region.pmtiles
```

Restart/reopen and confirm verified Atlanta detail renders. Stop the server.
Run `--preflight` again to verify restoration. If interrupted, restore the
`.saved` archive before continuing; never delete the originals in archives/.

Copy `manual-results.template.json` into the evidence directory as
`manual-results.json`. Fill every null with observed results, add failures and
screenshot paths, identify the operator/reviewer. Do not set `accepted` merely
because automation passed; legal/product gates are separate. The automated
runner always leaves `acceptance_passed=false` pending human evidence review.

## 4. Restore and return evidence

Close the test browser, stop any manually started server with Ctrl-C, then
restore the previous network settings. Keep the evidence folder and return it
privately for review. Trace ZIPs embed candidate data; do not publish them or
commit them to Git. No app purchase, public R2 upload or catalog activation is
part of this test. A physical iPhone is not required for desktop MAP-02.

## Release-notice preparation

`release-notices-DRAFT/README.md` contains recorded provenance, exact extraction
commands, draft attribution and unresolved component/license/access-offer
questions. It is for counsel/engineering review and is not a release notice.

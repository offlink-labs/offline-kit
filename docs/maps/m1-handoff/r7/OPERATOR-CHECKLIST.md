# Revision 7 · merged desktop Maps · 8 GB M1 operator checklist

Use the encrypted SSD mounted at `/Volumes/OFFLINE-KIT`. Run each numbered section separately. Record each outcome and its evidence path in the session copy of [the results index](RESULTS-INDEX.md). Keep private traces with the test kit. The [preparation records](preparation/) are from the development M5.

## Guided run

Before disconnecting, download [the guided launcher](../../../../scripts/run_m1_maps_r7.py) from the repository to the M1 as `~/Downloads/run_m1_maps_r7.py`. Unlock the revision 7 SSD and run this from Terminal:

```sh
cd / && /usr/bin/python3 "$HOME/Downloads/run_m1_maps_r7.py"
```

Keep that Terminal open through physical ejection and remount. The launcher prints the Mac-local session index, prompts for observations, and saves the completed session under `M1-maps-r7/results/` on the original volume. Use the sections below for the detailed acceptance criteria.

## 1. Prepare the session while connected

- [ ] Confirm an 8 GB Apple M1, local access, power, at least 2 GB free for evidence, installed Google Chrome, working Apple developer tools and a local Ollama installation with the SSD model. Save work and record prior network settings. Use disposable map content for recovery.
- [ ] In Terminal run the following. Keep this shell open. In additional terminals, source the same environment file and use the printed session directory. The session directory is on the Mac so instructions and the results index remain accessible during ejection.

```sh
cd /
source /Volumes/OFFLINE-KIT/M1-maps-r7/environment.sh
SESSION=$(mktemp -d /private/tmp/m1-maps-r7.XXXXXXXX)
cp "$SSD/M1-maps-r7/"{OPERATOR-CHECKLIST.md,RESULTS-INDEX.md} "$SESSION/"
echo "$SESSION"
sw_vers
test "$(git -C "$REPO" rev-parse HEAD)" = 408e21df6dc8cdc4927aed1937306eda845aea0a
git -C "$REPO" diff --quiet HEAD --
(cd "$SSD" && shasum -a 256 -c M1-maps-r7/preparation/candidate.sha256) > "$SESSION/candidate-check.txt"
"$PY" -m pip --disable-pip-version-check check
/usr/bin/python3 -c 'import sys; assert sys.version_info >= (3,9)'
bash "$KIT/MAP-02 Acceptance.command" --preflight
```

- [ ] Stop on failed commands. Match the checkout to merged main commit `408e21df6dc8cdc4927aed1937306eda845aea0a`. The checksum file pins this revision’s tools, runtime wheels, inputs and built UI. Confirm real M1 hardware, macOS build, Chrome version, storage and session ID in the index.
- [ ] Have an independent reviewer record the fixture decision and digest in the [Lisbon review packet](checkout/docs/evidence/maps/map05/fixture-v4-review.md) before scoring accuracy. If the exact-hash Portugal distribution decision exists, have its JSON path ready for MAP-03 resume. A pending decision allows technical collection and leaves overall review open.
- [ ] Verify the local runtime with `bash "$SSD/offline-kit/bootstrap.sh" start` and a cited Chat using the viewer guide. Stop its owned service with `bash "$SSD/offline-kit/bootstrap.sh" stop` before memory benchmarks and ejection. Restart it when exercising Chat. Quit Chrome and heavy apps. Turn off Wi-Fi and disconnect Ethernet, tethering, hotspots and VPN. Keep loopback enabled. Stay disconnected through sections 2–5. Record physical state and start/end time.

## 2. MAP-01 · worldwide viewer

```sh
cd /
/usr/bin/python3 "$REPO/scripts/run_map01_m1_acceptance.py"
```

Use the Mac's Python for the supervising process so it can remain alive across ejection. The runner launches its workloads with the SSD Python. For the visible checks, run the checkout app in another terminal with the shared environment, using the server command in section 5. Open Maps, check attribution, Retry and reopen, browse Catalog and run local Chat. Close Chrome before timed measurements. Stop that server with Ctrl-C and stop the owned model service before ejection. When the runner reaches its manual prompts and its test server has stopped, use normal safe eject. Record observed loss and recovery, remount at the same path and finish the prompts. If ejection is refused, close the identified holder and retry normal eject.

- [ ] Save the printed evidence directory under `$REPO/docs/evidence/maps/map01/m1/`. Review `browser.json`, `preflight.json` and `manual-checks.json`. Require `m1AcceptancePassed=true`, observed loss/recovery, acceptable pressure and the M4 Atlanta, catalog and Chat checks. [Timing and resource limits](checkout/docs/maps/MAP_01.md)

## 3. MAP-02 · Atlanta, Valencia and Portugal

```sh
bash "$KIT/MAP-02 Acceptance.command" --run
```

- [ ] Confirm disconnection, type `OFFLINE` and allow up to 30 minutes. Record the printed evidence directory under `$KIT/evidence/`. Inspect `m1-report.json` and `browser/report.json`. Check regional ready ≤5 s, all warm zooms ≤1 s, Chrome RSS ≤1 GiB, swap growth ≤512 MiB, normal pressure, zero external application requests and zero unexpected map failures.
- [ ] Run the launcher with `--viewer`, open the loopback page shown, check labels, attribution, coverage edges and return to worldwide overview for each region. Capture screenshots. Stop the server, then follow [bundle README §3](MAP-02/README.md) for the Atlanta missing, corrupt and restored file scenarios. Use `MAP02_PYTHON="$PY"` for its direct server commands and work inside the revision 7 bundle. Restore the saved file and rerun launcher preflight. Copy `manual-results.template.json` into this run's evidence as `manual-results.json`; fill it using observed outcomes. Keep the review decision separate from the automated result.

## 4. MAP-03 · import, physical eject and resume

Use the bundled path-specific copy below. Its checkout guard requires this exact revision 7 SSD directory. The volume, hash, consent and physical-remount checks are the same as in the tracked runner.

```sh
cd /
map03() {
  "$PY" "$REPO/scripts/run_map03_r7.py" \
    --package-id portugal-area-candidate --edition 2026-11-16-z11 "$@"
}
map03 --phase run
```

- [ ] Consent to the disposable install/remove cycle. At the manual prompt, open the runner's app at `http://127.0.0.1:8768/`; check Catalog and local Chat. Stop the model service and close the browser before ejection. Record the exact printed report directory in the index while the SSD is attached. Continue when phase 1 reports technical success and exits.
- [ ] Safely eject, observe absence and the map workflow’s response, then reconnect. Record what actually happened. In the same Terminal enter the printed phase-1 path when prompted below. Supply a matching written decision if available; press Return to collect technical results with review pending.

```sh
printf 'Phase-1 report directory: '; read -r REPORT
printf 'Decision JSON path (Return if pending): '; read -r DECISION
if [ -n "$DECISION" ]; then
  map03 --phase resume --report-dir "$REPORT" --license-review "$DECISION"
else
  map03 --phase resume --report-dir "$REPORT"
fi
```

- [ ] Review `$REPORT/evaluation.json`, both technical runs, the same-volume and hash checks, M4/catalog/Chat, pressure and range timings. Cold 16 KiB range ≤500 ms and warm p95 ≤250 ms. Record the technical verdict and distribution decision independently. [Full criteria](checkout/docs/evidence/maps/map03/README.md)

## 5. MAP-05 · Lisbon search, accessibility and recovery

- [ ] Start system-level DNS observation on the M1 before exercising search. For example, in a separate Terminal use `sudo tcpdump -i pktap,all -n -tttt '(port 53 or port 5353 or port 853)'`, saving the output and capture summary to the session directory. Record interfaces, duration, packet drops and any observed traffic. If capture is unavailable or attribution is unclear, record the DNS check as incomplete. Browser evidence covers application requests.
- [ ] In a separate Terminal source the environment file, then start the checkout app:

```sh
cd /
PYTHONPATH="$REPO/src" "$PY" -m uvicorn offline_kit.web:app --host 127.0.0.1 --port 8769
```

Open `http://127.0.0.1:8769/`. In Explore maps review the Lisbon addresses update to `m4-2026-11-11-v4` and confirm the digest begins `bef0780d`. Restart that server and verify v4 is active. Use the original session Terminal for these commands. Use a fresh session or fresh output names for every retry.

```sh
"$PY" "$REPO/scripts/collect_map05_m1.py" --root "$REPO" --output "$SESSION/api.json"
MAP05_TEST_ORIGIN=http://127.0.0.1:8769 MAP05_TEST_OUTPUT="$SESSION/browser.json" \
  "$NODE" "$REPO/scripts/collect_map05_browser.mjs"
"$NODE" "$REPO/scripts/check_map05_keyboard_v3.mjs" "$REPO" "$V4" "$SESSION/keyboard.json" m4-2026-11-11-v4
"$NODE" "$REPO/scripts/check_map05_v4_recovery.mjs" "$REPO" "$V4" "$SESSION/recovery.json"
```

- [ ] Require all 49 cases, active verified v4, 30 warm requests per scope, global/regional p95 ≤200/250 ms, global/regional index ≤25/100 MiB and incremental peak RSS ≤64/96 MiB. Record search-only baseline and peak for each scope as well as the collector's memory bounds. Review browser errors, keyboard selection, updates/rollback and v2 fallback after missing/corrupt v4. Verify restoration.
- [ ] With VoiceOver, check focus, both Seixal results, Rossio, no-result announcements and native confirmations. Observe search after physical SSD loss and recovery in the disposable workflow, stopping writers and servers before safe eject. Record unavailable and restored behavior, restart needs and screenshots. Stop the DNS capture and inspect the trace. [Target instructions and review criteria](checkout/docs/maps/MAP_05.md)

## 6. Close the session

- [ ] Stop owned servers and Ollama, restore altered test files and previous connectivity, and fill in the results index. Preserve failures and repeat attempts under distinct paths. Record outstanding decisions against the affected milestone.
- [ ] After remount, copy the entire Mac-local session folder to `$SSD/M1-maps-r7/results/` under its unique name. Keep all runner-generated evidence at the indexed paths. Reopen the saved index and confirm the evidence exists before ejecting the SSD normally.

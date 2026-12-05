# MAP-03 safe live recovery observation

This separate helper runs unchanged staged r7 app code, static assets and Python dependencies from the Mac. It reads map/application data from the original SSD checkout. Existing acceptance evidence is not updated. MAP-03 remains 1 GiB; MAP-02 remains 1.3 GiB with full detail and its 32-tile cache.

## Commands and steps

1. Keep OFFLINE-KIT mounted. Stop Ollama with Ctrl+C. Close other SSD app servers and files. Do not start Ollama again during this check. In other Terminal windows whose current directory is on the SSD, run `cd /`.
2. Disconnect Wi-Fi, Ethernet, VPN and tethering.
3. Run in Terminal:

```sh
/usr/bin/python3 -B "map03-diagnostic/live_recovery.py"
```

4. Wait for the helper to tell you to open http://127.0.0.1:8768. Select Maps in Library and confirm the worldwide overview renders. Leave the browser tab and helper running.
5. At the eject prompt, safely eject OFFLINE-KIT in Finder. Never force eject. If Finder refuses, stop and report the exact message. Press Return only once the drive disappears, BEFORE reconnecting.
6. The helper probes the still-running server. In the same browser tab, click Retry map. Confirm the unavailable/reconnect message, rather than judging cached tiles. Answer y only if observed. A screenshot is useful.
7. When prompted, reconnect/unlock the same SSD and press Return. The helper validates its UUID. If the app rejects the changed mount identity, the helper records that outcome and restarts its own local server. This is restart-assisted recovery, not automatic recovery.
8. Refresh the browser, display Maps again, and confirm rendering. Answer truthfully. Return the printed result and evidence path for review. No acceptance retry or second eject is performed.

The helper stops its server on completion/interruption. If it stopped while the SSD was absent, reconnect/unlock afterward. Network settings are never changed by the helper.

## Evidence and limits

Separate Mac evidence is saved under `map03-diagnostic/live-recovery-results/<unique-run>/`. It includes initial/absent/recovered statuses, before/after network observations, matching volume UUIDs, operator observations, any restart, and app write-guard violations. Runtime staging and evidence on the Mac are intentional test-harness files. Mutating HTTP methods are blocked; this is not a Chat or import lifecycle run. Python filesystem audit hooks refuse application writes outside the original SSD root and report blocked attempts, but do not establish a whole-system filesystem audit. These instrumentation and hosting differences must remain explicit when reviewing the evidence. No original report is marked accepted automatically. Legal approval remains separate.

The unchanged staged app manifest is `map03-diagnostic/live-recovery-stage/app-sha256.json`. Existing acceptance evidence hashes are retained beside it. The staged app manifest is verified before each run.

## Validation

Disposable-fixture checks passed: initial ready; live path disappearance returns Maps ready=false and health mount_changed/read_only; same-identity restoration returns ready; changed identity refuses access; explicit server restart restores ready. POST /api/chat was blocked with HTTP 405. No SSD runtime handles were found in the staged fixture process, and no forbidden app write attempts were logged. The physical eject/remount and browser observations remain for the operator. This validation did not eject or mutate the actual SSD.

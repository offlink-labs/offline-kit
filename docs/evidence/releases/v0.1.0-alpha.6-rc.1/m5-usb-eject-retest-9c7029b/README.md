# Issue 17 — exact-candidate USB eject and reconnect retest

**Scoped eject and reconnect observations passed.** Exact candidate files, persistent data, index integrity and local functional checks passed after physical reconnect. This is a scoped evidence assessment, not final release approval.

## Exact candidate

- Application source: `9c7029b5814336cd9779b5cadaf735401441e656`.
- Archive: `offline-kit-alpha6-rc1-reviewed.tar.gz`.
- SHA-256: `75ed4a3a49f9ea1187b9d616140c6a91fe875f75bdef8c9dd3b812923033a958`.
- Same verified USB/APFS volume; device identifiers omitted.
- Archive independently rehashed; all 1,665 regular packaged files matched before eject, after reconnect and after functional checks. No candidate script or application file was changed.
- Current mount has global ownership disabled; the unchanged launcher's storage capability probe passed. No disk setting was changed.

## Authorized preparation and scripted eject

At 2026-12-16T02:31:42Z, the explicitly authorized SolidCraft helper was verified by same-user ownership, exact executable, expected parent executable, start identity and an exact directory-only USB reference. Identity was checked twice before SIGTERM. It exited gracefully; no force or other process signal was used in this preparation, and host Ollama was preserved.

A **fresh baseline was captured after the helper stop**. The unchanged candidate launcher started trial UI and managed Ollama. From internal storage the harness ran:

`bash <exact-candidate>/scripts/eject_offline.sh --keep-ai-helpers`

At 2026-12-16T02:32:01Z, this supported script path exited **0**, and the USB mount was absent. The script stopped its UI and managed Ollama; host Ollama on 11434 remained the same listener. No manual eject, forced unmount or helper termination was used within the fresh eject attempt.

The original failed attempt remains separate. This whole session is not described as having had no helper shutdown: the authorized stop was a documented pre-baseline intervention.

## Unrelated-service assessment

129 of 130 selected unrelated process identities survived, including host Ollama and both tracked Chrome main processes. One Chrome renderer exited; its cause is unknown. The user subsequently confirmed existing Chrome windows and tabs work normally.

The raw `scripted_eject_pass: false` remains unchanged: that harness aggregate requires every tracked PID to survive. `assessment.json` separately evaluates the policy's **service-level** preservation requirement as supported by main-process observations and the user's functional confirmation. It does not assert every unrelated process survived.

## Physical reconnect and functional verification

The user explicitly confirmed physical unplug/reconnect after safe eject and normal Chrome operation. At 2026-12-16T02:36:16Z, the same volume remounted, and all 1,665 packaged files plus all 19 recorded persistent files matched. These cover the synthetic fixture, existing SQLite index and all existing model-store files. No reindex occurred.

Trial services restarted under a sandbox denying non-loopback outbound connections. IPv4 and IPv6 denial controls returned permission errors. Browser page requests were restricted to the local application. Host Wi-Fi/VPN/network settings were unchanged; this does **not** repeat the separate host-wide offline qualification check.

Functional results:

- Gemma 3 1B: response received in 2.609 seconds; memory-pressure level 2.
- Qwen 2.5 Coder 3B: response received in 6.209 seconds; memory-pressure level 2.
- Existing unique synthetic document found without reindex; correct source passage opened and contained the expected fact.
- Grounded Chat answered correctly; citation content/digest and evidence endpoint verified.
- Unsupported question returned HTTP 503 without fabricated citations.
- Supplemental map attribution was visible at desktop and narrow widths.

### Restricted-launcher limitation

The sandboxed bootstrap could not inspect process ownership via `ps`, printed an Ollama readiness warning, and the UI continued in its documented degraded mode. Actual UI/model listeners became ready and passed all functional checks above. Normal unrestricted launcher startup had already succeeded before eject. No candidate change, replacement launcher or settings bypass was used. The warning remains in `reconnect-checks/launcher.log`; this is not a warning-free sandboxed-launch claim.

## Final state and integrity

At 2026-12-16T02:37:47Z, after stopping trial services:

- All 1,665 packaged files and 19 persistent-file hashes still matched.
- Read-only SQLite `PRAGMA quick_check` returned `ok`; WAL/SHM sidecars were absent.
- Host Ollama retained its original listener PID.
- Trial UI and managed-model listeners were absent; managed stop exited 0.
- The USB remains attached and mounted. No additional eject occurred.

## Evidence and scope

Key records: `helper-release.json`, `baseline.json`, `eject.log`, `eject-result.json`, `chrome-confirmation.json`, `reconnect-result.json`, `functional-result.json`, `final-integrity.json`, `assessment.json`, and `reconnect-checks/` (model measurements, browser results, screenshots and egress controls). `SHA256SUMS` covers saved evidence files.

Earlier evidence and the raw false aggregate are retained. This publication updates issue 17 and the pending acceptance record separately; it does not set approval, alter tag/assets, dispatch distribution or publish a release. Other release gates remain open.

## Publication and earlier evidence

This is a sanitized publication: local installation paths, device identifiers, individual process IDs/start times and the unrelated-application inventory are omitted. Private originals are retained unchanged. `source-record-hashes.json` binds original local records; `SHA256SUMS` separately hashes the published sanitized files. Screenshots contain only the synthetic fixture and public attribution.

The earlier [USB qualification and manual-eject limitation](https://github.com/offlink-labs/offline-kit/blob/4a3d0a68ac610b6dddf48b6972de04ea06369b8e/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md) remains intact. `attempt-01-eject.log` and `attempt-01-result.json` preserve this retest session's initial refused removal before the separately authorized helper stop. Successful attempt 02 is not retroactively applied to either earlier run.

Final release acceptance stays **reject** and approval stays **null**. A/B, independent first use, disposable-media tests, licensing, final approval and hosted distribution validation remain separate gates.

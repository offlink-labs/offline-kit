# Real-candidate local recovery rehearsal

2026-11-21: **39 checks passed across the three exact candidate archives**.
The existing 32 package/release unit tests also passed. This completes an
additional local recovery rehearsal; it does not close MAP-02 release or
physical-device acceptance.

`validate_map02_recovery.py` creates a fresh automatically cleaned temporary
root for each candidate. An injected fetch copies the explicit local archive;
Python socket connections are rejected during the rehearsal. No HTTP request,
package publication or production-catalog change occurs. Each original archive
is size/hash checked before testing and hash checked again afterward.

For each Atlanta, Valencia and Portugal candidate, the runner verifies:

1. Installation requires consent.
2. Real archive installation survives a fresh manager instance and verifies.
3. A same-size, one-byte-corrupted update is rejected, preserving old bytes.
4. A copy interrupted after 1 MiB preserves the old installation and cleans staging.
5. Cancellation after copying but before activation preserves the old installation.
6. Simulated low disk rejects the update before invoking the copy callback.
7. An update promoted before a registry-write crash is adopted by a fresh manager.
8. Removal interrupted before registry commit restores the installed archive.
9. Corrupted installed bytes are detected and restored from the original archive.
10. Removal interrupted after registry commit completes during recovery.
11. Normal removal persists across a fresh manager instance and leaves staging clean.
12. Global-overview, saved-pin and unmanaged-import sentinels remain byte-identical.
13. The original candidate archive remains byte-identical.

The update uses the same candidate bytes under a test-only `-rehearsal` edition;
it exercises version replacement mechanics, not changed map content. The
preservation files are small synthetic sentinels, not a real global map or user
pins. Crashes are injected exceptions at persistence boundaries, not process
termination or power loss. Re-instantiation tests disk-state recovery but does
not simulate physical remount, drive identity changes or a different machine.
Cancellation here is before activation; default HTTP transfer/job cancellation
is covered separately by the existing synthetic unit tests.

The committed [report](report.json) records identities, sizes, hashes and each
passing check. Temporary installed/corrupted copies were removed automatically;
the source archives and previous browser-test root were untouched.

## Repeat

From the repository root, with existing local candidates:

```bash
python3 scripts/validate_map02_recovery.py \
  --catalog /private/tmp/offline-kit-map02-2026-11-18/map-package-catalog.json \
  --archive atlanta-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/atlanta.pmtiles \
  --archive valencia-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/valencia.pmtiles \
  --archive portugal-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/portugal.pmtiles
python3 -m unittest tests.test_map_packages tests.test_map02_release -q
```

The runner prints JSON and exits nonzero on failed input validation or checks.
No new dependencies or network access are required. Full target-M1/browser
recovery, physical-network isolation, high-zoom coverage-transition acceptance,
and written legal/source-notice approval remain outstanding.

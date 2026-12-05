# M7 portability/recovery evidence

2026-11-13 development-M5 validation. See the
[acceptance record](../../M7_PORTABILITY_RECOVERY.md) for scope, fixes and limits.

- `native-image.json`: real disposable APFS alternate-volume indexing, synthetic
  cross-filesystem backup/restore, normal ejection and remount recovery.
- `regression.json`: focused/full-suite results and required read-only checks.

Only synthetic data and aggregate outcomes are recorded. No personal content,
process environments, volume UUIDs or private backup manifests are included.
The image test does not establish physical USB-loss or target-M1 acceptance.

# Private v1.3.0 release baseline

Date: 2026-11-14. The accepted M7 application revision is
`9a5e25cc659b039dcaccb611b4dcacec094a4f69`, merged through private PR #26.
The v1.3.0 baseline adds final release notes, current status documentation,
aggregate backup evidence and M8 planning. Application code, frontend assets,
dependency locks, provisioning manifests and runtime settings are unchanged.

The annotated release tag
and private release page
identify the final documentation-inclusive baseline. Tag publication follows
passing checks for that revision. Repository visibility remains private; no
private snapshot, user data or staged binaries are release assets.

## Refreshed backup

| Check | Result |
| --- | --- |
| Snapshot | `~/OfflineKitBackups/offline-kit-v1.3.0-2026-11-14-142550` |
| Disposable restored directory | `/Volumes/OFFLINE-KIT/offline-kit-release-restore-2026-11-14-142550` |
| Selection | 16 files; 142,254 bytes |
| Storage | Internal APFS Data volume, FileVault enabled; separate filesystem from external OFFLINE-KIT, also FileVault enabled |
| Integrity | Every source/snapshot/restored file hash matched; snapshot verified again after restoration |
| Permissions | Backup files 0600; snapshot/restore roots 0700; all original file modes restored |
| Source preservation | All selected source hashes/modes and production catalog hash unchanged |
| Network | Backup and restore ran under macOS `deny network*` |
| Prior data | Previous snapshots retained; new exclusive destination; no existing workspace restored over |

The [aggregate record](evidence/private-release-v1.3.0/backup.json) contains
counts, checks and the manifest digest, not private manifest entries or contents.
The 18 disposable recovery tests passed before this real backup operation.
This refresh verified restore fidelity; it did not repeat the historical restored
project catalog rebuild or execute personal project code.

The backup scope remains `config/`, `projects/` excluding generated environments/
caches, and `index/library-state.json`. It excludes toolkit source, downloaded
content, models, derived catalogs, UI history and top-level runtime/logs. The
source baseline is identified separately by Git tag. This is not a full SSD or
offsite backup; no new encryption settings were applied. See [recovery scope](RECOVERY.md).

## Verification and remaining limits

The [local check record](evidence/private-release-v1.3.0/checks.json) records the
release regression, license, syntax, read-only planning and document-link checks.
The release page retains final PR/merge CI references and the exact tag target.
No M1 hardware rerun is claimed by this development-M5 documentation release.

M7 remains complete for the measured workload. Warning-level pressure, 629.13 MiB
swap growth and the two expiring npm applicability reviews remain visible in
the [final notes](releases/v1.3.0.md). Runtime tuning is deferred.

M8 is **planned only**. The [plan](M8_PLAN.md) and
[acceptance worksheet](M8_ACCEPTANCE.md) specify a read-only content audit,
24 reviewed real questions, seven days of routine M1 use, and maintenance
checks. No content acquisition or M8 execution is included in this release.

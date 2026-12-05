# M7 — Backup and restore validation

**Current status (2026-11-14):** This is a historical slice record. Subsequent
[M1 acceptance](M7_M1_ACCEPTANCE.md) closed M7 for its recorded scope. See the
[private v1.3.0 baseline](PRIVATE_RELEASE_BASELINE.md) for final release notes
and the refreshed backup; earlier pending-gate statements below describe the
state at the time of this slice.

Date: 2026-11-13. The user selected `~/OfflineKitBackups` on the development
Mac for a persistent backup. Native disk inspection reports FileVault encryption
on both the internal APFS Data volume and the external OFFLINE-KIT APFS volume.
They are on separate physical storage. No encryption setting is changed.

## Plan

1. Audit the existing backup/restore implementation and reproduce safety and
   fidelity failures using disposable fake-SSD tests.
2. Fix descriptor confinement, metadata validation, file-mode preservation,
   incomplete reads and exclusive publication before copying real data.
3. Create a new private snapshot on the selected internal encrypted destination;
   verify it; restore to a new disposable directory on the mounted OFFLINE-KIT.
4. Compare all selected source/snapshot/restored file bytes and file modes.
   Rebuild and query only the restored project's catalog using trusted toolkit
   code. Do not execute restored personal project code.
5. Record aggregate evidence and required regression results without private
   filenames, file contents, credentials, chat or project lock contents.

Scope remains `config/`, project files excluding generated environments/caches,
and `index/library-state.json`. Downloaded content/models, toolkit source,
derived catalogs and top-level UI/runtime/logs remain outside this snapshot.
No existing snapshot or populated restore directory may be overwritten.

## Results

**Passed on the development M5.** The selected real files were backed up to
separate encrypted internal storage, restored to a new SSD directory, compared,
and indexed without changing the working projects or production catalog.

| Item | Result |
| --- | --- |
| Persistent snapshot | `~/OfflineKitBackups/offline-kit-2026-11-13-204242` |
| Disposable restored directory | `/Volumes/OFFLINE-KIT/offline-kit-restore-validation-2026-11-13-204242` |
| Selection | 13 files, 74,560 bytes: configuration, project files, download metadata |
| Encryption/storage | FileVault APFS on internal Mac storage; separate from external SSD; checked again at actual snapshot path |
| Permissions | Backup parent and snapshot root 0700; backup data private; original file modes restored |
| Integrity | Every selected source/snapshot/restored file digest matched; snapshot verified again after restore |
| Restored catalog | Newly created; 3 project files indexed and verified, 3 matches for a local query |
| Production state | Selected source bytes and original catalog hash unchanged |
| Exclusions | No downloaded library/model files, UI state, generated environments or preexisting catalog restored |
| Networking | Operation ran under macOS `deny network*`; no downloads |

The source selection contained no Git metadata or executables. A separate
synthetic Git fixture covered those cases: 36 files backed up/verified/restored;
HEAD and log preserved; `git fsck --full` passed; dirty/untracked state and
executable 0755/private 0600 modes preserved; generated `.venv` excluded. The
fixture did not execute restored project code, use real project data, or validate
linked worktrees/external Git object stores.

## Issues fixed

- **Executable/private file modes were lost.** New schema-1 entries carry an
  optional validated `mode`; restore reapplies ordinary permission bits. Old
  snapshots without that field remain readable.
- **Ancestor symlink races could copy outside the source.** Every component now
  opens relative to pinned directory descriptors with no-follow checks. Lexical
  traversal avoids resolving a racing link into an apparently trusted path.
  Only standard macOS `/tmp` and `/var` aliases are translated explicitly.
- **Unreadable directories could be silently omitted.** Enumeration errors now
  abort. Nonregular files are rejected; source metadata changes during a copy
  abort and remove staging rather than publishing a misleading snapshot.
- **Malformed/symlinked manifests were insufficiently checked.** Verification
  rejects invalid root/entry shapes, unexpected or duplicate paths, traversal,
  symlinked manifests/components, invalid sizes/digests/modes and corrupt bytes.
- **A newly created destination could be overwritten at publication.** Atomic
  exclusive directory rename now preserves racing destinations. Existing empty
  restore directories are identity-checked before removal; populated targets
  remain protected. Publication uses macOS `renameatx_np` or Linux `renameat2`;
  unsupported platforms fail closed.
- **The restore instructions assumed toolkit code was in the snapshot.** It is
  not. [RECOVERY.md](RECOVERY.md) now explains restoring trusted toolkit code
  separately before `make index`. This validation bound the trusted current
  indexer's ROOT/DB to the restored directory and executed no personal code.

The implementation does not provide a point-in-time filesystem snapshot: pause
edits before backing up. Directory modes, ownership, ACLs and extended attributes
are outside this file-content backup contract. New directories remain private.
Project-local secrets and Git files are included when present; they remain in
the private encrypted snapshot and never enter the toolkit repository.

## Verification

- `python3 -m unittest discover -s tests -p test_recovery.py -v`: **18 passed**.
  Includes 13 new regressions for modes, directory/manifest symlinks, path races,
  unreadable directories, concurrent file changes, malformed metadata,
  publication collisions, interrupted-operation cleanup and legacy snapshots.
- `python3 -m unittest discover -s tests -v`: **203 passed in 25.622s**.
- `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`,
  `git diff --check`: **passed**.
- Independent code review found and checked the fixes above; no actionable
  finding remains from that review.

[Aggregate evidence](evidence/m7-backup-restore/README.md) records volume facts,
manifest/implementation hashes, Git-fixture results and regression counts.
Private filenames, source contents, lock contents and snapshot manifest entries
are not copied into tracked evidence. The snapshot and restored data are retained
locally at the paths above. Neither is inside the toolkit Git checkout.

## M7 status and limits

Separate encrypted backup plus real restore/catalog validation is complete on
this development Mac. This does not establish target-M1 execution, recovery onto
a replacement disk, physical mount loss during copying, a full downloaded-library
backup, or offsite disaster recovery. Internal backup storage shares the Mac's
physical location with the SSD when both are present. Target host installation,
portability/remount testing, final M1 measurements and release hardening remain.

No host installation, disk formatting, production overwrite, network download,
commit, push or merge was performed during this slice.

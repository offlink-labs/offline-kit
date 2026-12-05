# Personal metadata backup and restore

`make backup-plan` lists the files and byte count without writing data. The
backup contains `config/`, `projects/` except generated environments and caches,
and `index/library-state.json` when present. Project-local `.git` history,
untracked/dirty files, `.env` files, keys and logs are included when present:
this is a private backup, not a secret-filtered export. It excludes downloaded source
content, the rebuildable search catalog, model weights, UI conversations and
activity, and operational logs. A backup can contain sensitive personal project
files; choose a separate encrypted destination and protect it accordingly.

From the mounted SSD checkout, create and verify a snapshot at a new destination:

```sh
make backup-plan
make backup-create BACKUP_DIR=/path/to/separate-encrypted-drive/offline-kit-snapshot
make backup-verify BACKUP_DIR=/path/to/separate-encrypted-drive/offline-kit-snapshot
```

The destination must not already exist. Creation writes to a temporary sibling
and publishes the snapshot only after all selected files and SHA-256 hashes are
recorded. Snapshot directories are private (0700), backed-up data files are
0600, and original ordinary file permissions (including executable bits) are
recorded for restoration. It refuses unreadable/nonregular inputs, a
changed/missing SSD mount, symlinked sources/parents, files changing during a
copy, and any destination appearing before publication. All path components
are opened through pinned directory descriptors, not just the final filename. The
snapshot manifest is local integrity evidence, not publisher authentication.

The destination must be on a different filesystem from the SSD. The command
does not encrypt it or verify its encryption: check that separately. During
the [M7 validation](M7_BACKUP_RESTORE.md), the user selected
`~/OfflineKitBackups` on this Mac's FileVault-encrypted internal APFS volume.
The [v1.3.0 backup refresh](PRIVATE_RELEASE_BASELINE.md) records the latest
verified snapshot and disposable restore.
An internal copy protects against loss of the external SSD but shares the Mac's
physical location; an independently stored backup is a separate resilience step.

Pause project edits while creating a backup. Changes detected during each file
copy abort publication, but this is not a point-in-time filesystem snapshot or
a live database backup. Directory modes, ACLs, extended attributes and ownership
are not preserved; special permission bits are not restored. Normal nested Git
repositories are copied, but linked-worktree `.git` pointer files do not include
their external Git object store. Handle those separately before relying on a
snapshot for full Git history. Generated-directory exclusions include `.venv`,
`venv`, `node_modules`, `__pycache__` and `.cache`.

Restore only into an absent or empty checkout directory on a mounted
volume below `/Volumes/<volume>` (its label may differ from `OFFLINE-KIT`):

```sh
make backup-restore BACKUP_DIR=/path/to/separate-encrypted-drive/offline-kit-snapshot RESTORE_ROOT=/Volumes/OFFLINE-KIT/restored-offline-kit
```

Restore strictly validates the manifest and every file before copying, verifies copied bytes again, and
publishes only after completion. It never overwrites an existing populated
checkout or a target created by another process during restoration. File modes
are restored from new snapshots; legacy schema-1 snapshots without mode metadata
still restore using their stored file's mode. New directories remain private.

The snapshot does **not** contain the toolkit's Makefile, scripts or application
source. Restore trusted toolkit code into the intended checkout before using
its commands; do not overwrite restored projects/configuration while doing so.
For an isolated validation, the trusted current `scripts/index.py` module can
instead bind `ROOT` and `DB` explicitly to the disposable restored directory.
After restoring, replace or recreate platform-specific environments,
reacquire separately backed-up content if needed, and rebuild the catalog with
`make index` from the intended checkout. The smoke test uses a disposable fake
SSD; the [real encrypted backup/restore validation](M7_BACKUP_RESTORE.md) also
passed on the development Mac. A replacement-Mac restore still requires hardware
validation. Keep backup contents and the local manifest out of the toolkit Git repo.


For alternate volume labels, mount paths and user accounts, follow the
[portability and recovery guide](M7_PORTABILITY_RECOVERY.md#moving-to-another-mount-or-mac-user).
Backup creation derives the mount from its source; restoration independently
derives it from the target parent. Both still require an actual mounted volume.

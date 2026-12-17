# Update compatibility

Use the [recovery guide](../RECOVERY.md#upgrade-or-reverse-an-alpha4-upgrade) for commands. This reference records the implementation reviewed for #18 and the acceptance work still open in #47–#49. It does not qualify an Alpha.5-to-Beta migration.

## Versions the code checks

| Boundary | Observed version and check |
| --- | --- |
| Alpha.4 folder upgrade | `config/alpha4-upgrade.json` lists the exact starting file hashes. Missing or modified baseline files, conflicting additions and unmatched backup or upgrade markers stop preparation. This is a file baseline, not a general release-version parser. |
| Packaged workspace | `kit.json` requires integer `format_version`, `min_reader_version` and `min_writer_version`, each equal to `1`. Setup rejects other values before initialization. New workspaces record `created_app_version: mac-01.2-development`; that label does not identify a qualified release archive. |
| Runtime paths | `Paths` accepts layout version `1` and checks workspace identity when handing work to child processes. |
| Content catalog | Catalog schema `3` has a separate minimum reader version check. Legacy catalog conversion does not establish application or UI database compatibility. |
| UI memory | SQLite `user_version` 0 upgrades to 1 through one additive transaction. Existing records and settings remain; a bounded header check rejects versions above 1 and negative versions before SQLite opens the database. Reopening version 1 does not repeat migration. Other private stores and arbitrary database downgrades still need their own compatibility policy. |

UI state uses SQLite's DELETE journal mode. Before opening it, the app checks for nonempty or unsafe `state.sqlite-wal`, `state.sqlite-shm` and `state.sqlite-journal` files. If any are present, opening stops with a recovery message. Keep the database and companion files together; deleting a journal can discard committed or recoverable changes. Recovery needs a compatible tool or a verified backup that actually includes UI state. The standard metadata backup excludes private UI state.

These checks cover a stopped store and the app's serialized connections. They do not protect against a separate process replacing files between the check and SQLite opening them. Automatic recovery of an unknown database version, hostile concurrent writers and arbitrary schema downgrades remain unsupported.

The Alpha.5 release notes describe the helper **inside the verified Alpha.5 archive**. The current development copy of `upgrade_alpha4.py` includes later additions and announces **Alpha.6 RC1**. Its filename and `.alpha4-backup` suffix do not identify the destination release. Record the archive digest and inspect the helper supplied with that archive. Current development tests do not retroactively qualify older archive bytes.

Only the recorded Alpha.4 baseline is eligible for this helper. Other releases must use their own qualified transition. Alpha.5 → Beta and Alpha.4 → Alpha.5 → Beta remain unimplemented acceptance targets. Existing workspace and catalog guards do not prove that every entry point rejects every newer private-data schema before writing.

## What must survive

The [data ownership inventory](DATA_OWNERSHIP.md) remains the source for individual paths and lifecycle rules.

| Data class | Current Alpha.4 helper behavior and limit |
| --- | --- |
| Shipped application files | Replaces listed files in a sibling clone; preserves the original folder for reversal. Candidate hashes are compared after copying. The helper itself does not authenticate a release package. |
| Models, packs, sources and projects | Clones files in the installation folder and compares retained-data hashes before switching. Files outside that folder are outside this operation. |
| Indexes and receipts | Preserves existing bytes. Successful hash comparison does not prove search behavior or a future schema migration. |
| Settings, saved history, reading state and music edits | Preserves workspace-local files, including private UI state. Cleanup on later app startup still follows each store's retention rules. |
| Host/browser state and live credentials | Outside the folder-copy guarantee. Sessions must be recreated; this helper does not migrate host accounts or browser state. |
| Packaged interface and handbook | Copies the candidate trees and verifies their file hashes. The staged folder also retains the prior trees. User edits inside these packaged trees are outside the retained-data comparison. |

## Space, retention and reversal

Preparation calculates a conservative additional-space budget: the full logical installation copy, replacement files and packaged trees, with each file rounded to 4 KiB, plus a 256 MiB reserve. It checks available space before cloning and prints the budget. This avoids assuming APFS clone savings; it is not a measurement of APFS allocation or a guarantee against another process filling the drive. Peak-space and elapsed-time measurements remain open.

There is no automatic expiry for the adjacent backup. Keep it until an explicit cleanup decision. It shares the installation's drive and provides no protection against drive loss. A repeated upgrade recognizes a matching completed update by its marker, paired folder identities, shipped-file hashes and packaged-tree hashes. It does not copy or swap again. Unmatched or partial state stops for inspection; automatic resumption is not implemented.

Reversal swaps the folders back. The current development helper blocks it when retained data changed unless `--retain-upgraded-copy` is selected. Later edits then remain in the adjacent upgraded copy; they are not merged into the older workspace. No arbitrary database downgrade is supported. Metadata backup remains the default. Explicit schema 2 workspace backup also preserves selected content, models, indexes and private state; follow the recovery guide for its exclusions and acknowledgement before restoring.

## Evidence still required

[Disposable interruption tests](../../tests/test_upgrade_failures.py) exercise lock contention, partial clone/copy failures, interruption before switching, retained-data corruption, concurrent edits, changed or missing volume identity, unsafe/corrupt packaged trees, insufficient computed space and repeated-update behavior. Copying, hashes and locking run locally; APFS operations and volume observations are simulated. [Existing upgrade tests](../../tests/test_alpha5_upgrade.py) also cover reversal with later edits.

#47 still needs authenticated package staging, complete schema migration and post-switch reopen checks. #48 needs interruption after every durable transition, repeated relaunch, and physical USB/SSD disconnect trials. #49 needs separate-drive restore with the original disconnected, a 10,000-document/20 GB fixture, verification of every promised data class and search result, and measured space/time. Attach the tested revision, archive digest, reviewer and results before declaring a transition supported.

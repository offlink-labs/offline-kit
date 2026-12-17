# What the current recovery tools keep

Use a metadata backup when you need a verified copy of selected settings and projects. It contains `config/`, `projects/`, `index/library-state.json` and the current and previous product identity files. The backup has a SHA-256 manifest. Verify it before restoring into a new, empty folder.

The metadata backup does not contain chat history and other UI state, knowledge files, the search catalog or models. Restoring it does not recreate those files. Keep a separate copy of any source material you need to recover; rebuild the search catalog from the restored sources when available. This is the current tool contract, not a promise of complete workspace recovery.

An Alpha.4 folder upgrade uses a whole-folder clone. It carries user data, including data omitted from the metadata backup. The adjacent `.alpha4-backup` starts as the pre-upgrade copy. If data changes after upgrading, the rollback command stops before swapping folders:

```sh
python3 scripts/upgrade_alpha4.py /Volumes/EXAMPLE/Kit --rollback
```

Inspect the changed data and the adjacent copy. If retaining later edits in that adjacent copy is acceptable, choose the explicit option:

```sh
python3 scripts/upgrade_alpha4.py /Volumes/EXAMPLE/Kit --rollback --retain-upgraded-copy
```

The older kit becomes active at the original path. Later edits remain in the adjacent upgraded copy; the command does not merge them. Keep that copy until you have moved or reviewed every needed edit. The tool compares file contents in the two folders, including added and deleted files. It refuses links and unsupported entries during the comparison.

The fixture tests cover the include/exclude matrix, checksum failure, interrupted metadata publication, default rollback block and explicit retained-copy choice. They do not qualify a power loss during APFS exchange or a drive failure. See the [trace and remaining checks](README.md).

## Later workspace-backup scope

The preceding record describes the metadata-only tool at that review. The current development implementation also offers an explicit schema 2 workspace backup, including private UI state, content and models. Its scope, acknowledgement and recovery steps are maintained in [workspace backup and restore](../../RECOVERY.md#back-up-and-restore-workspace-data). This addition does not turn the earlier metadata fixtures into full-workspace or physical-drive acceptance.

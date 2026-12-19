# Back up, update or recover your kit

Keep the original drive until you have opened and checked the files on its replacement. Choose the procedure for the data you need.

| Need | Available procedure |
| --- | --- |
| Protect projects and configuration | Create and verify a metadata backup below. |
| Upgrade a standard Alpha.4 installation | Use a separate verified Alpha.5 extraction and the version-specific steps below. |
| Protect content, models, index and private app state | Explicitly select the workspace backup below. |
| Recover from a lost drive | Restore a workspace backup, or restore metadata and separately preserved content and models. |
| Repair a changed mount path | Follow [runtime relocation](OFFLINE_REBUILD.md#alternate-paths-and-accounts). |

## Check what is included

Run `make backup-plan` from the provisioned kit to inspect the selected files and size before copying. The backup includes configuration, projects and selected library metadata. Project files can include Git history, untracked work, credentials, keys and logs. Keep the snapshot private.

It excludes generated environments and caches such as `.venv`, `venv`, `node_modules`, `__pycache__` and `.cache`. Downloaded library content, models, the search catalog, conversations, activity, operational logs and the toolkit code are outside this backup. Preserve anything you need from those locations separately.

Linked Git worktrees can refer to objects outside the copied project. Preserve those objects separately if you need the repository history.

## Create and verify a backup

Use a new destination on a different filesystem. Check its encryption yourself. For example, verify FileVault for an internal Mac destination or use an encrypted external drive. The backup command does not enable or verify encryption.

Pause project edits, then replace the example destination with your chosen path.

```sh
make backup-plan
make backup-create BACKUP_DIR="/path/to/separate-encrypted-drive/offline-kit-snapshot"
make backup-verify BACKUP_DIR="/path/to/separate-encrypted-drive/offline-kit-snapshot"
```

Creation and verification share a 16 MiB limit for the manifest. A large file list can reach this limit even when the files are small. An oversized manifest stops creation before staging or copying; source files remain unchanged.

Creation checks files and hashes before publishing the snapshot. It refuses unsafe paths and detected changes during copying. A failed verification requires investigation before you rely on the backup. This is a file copy, so pause changes to live databases as well.

Snapshot directories are private and copied files use private permissions. The manifest records ordinary file modes for restoration. Ownership, directory modes, ACLs, extended attributes and special permission bits are not preserved. Keep another copy in a separate physical location if loss of the Mac and drive together matters.

## Restore metadata

Use an absent or empty destination on a mounted external volume. Run the command from a trusted, working kit. Substitute your backup and destination paths.

```sh
make backup-restore BACKUP_DIR="/path/to/separate-encrypted-drive/offline-kit-snapshot" RESTORE_ROOT="/Volumes/OFFLINE-KIT/restored-offline-kit"
```

The command validates the manifest and files, verifies copied bytes and refuses to overwrite a populated destination. Older snapshots without mode metadata use the stored file modes.

The restored folder lacks application code and runtime dependencies. Put trusted toolkit code in place without overwriting the restored configuration or projects. Restore separately preserved content and models, then [check the runtime](OFFLINE_REBUILD.md). From the intended checkout, run `make index` and `make index-verify`. Open a known file and check its passage offline. Keep the original snapshot until you have verified the result.

## Back up and restore workspace data

The development command offers `workspace` scope. Default `make backup-*` commands keep metadata scope. Use a trusted checkout supporting schema 2; older archives may not support it.

Stop the kit and apps using its files; finish interrupted operations. Choose a new folder on a separate protected filesystem. Replace these paths and review the plan:

```sh
python3 scripts/recovery.py plan --root "/Volumes/SSD/Kit" --scope workspace
python3 scripts/recovery.py create --root "/Volumes/SSD/Kit" --scope workspace --backup "/Volumes/BACKUP/kit-workspace"
python3 scripts/recovery.py verify --backup "/Volumes/BACKUP/kit-workspace"
```

Workspace scope includes content, models, projects, indexes, configuration and metadata, plus private history, settings, playlists, favorites, conversation-owned files, game saves and OAuth client configuration. Frozen plans, objects and receipts accompany installed packs. The [closed inventory](reference/DATA_OWNERSHIP.md#recovery-contract) lists every included path.

App code, dependencies, host/browser state, live credentials, operational logs, empty directories and arbitrary root files are excluded. Dependency/cache directories and app control files are omitted; ordinary `project.lock` and `research.tmp` files remain included. Completed download staging and transfer/operation records are omitted. Pending operations or nonempty SQLite sidecars block backup. Close apps normally and recover interrupted work; never delete sidecars to bypass checks.

Allow space for selected bytes, staging and filesystem overhead. Creation checks for changes before publishing. It does not encrypt the backup or measure peak allocation.

Restore into an absent or empty destination. Older private history, settings and credentials can return, including deleted data. Explicit acknowledgement is required:

```sh
python3 scripts/recovery.py restore --backup "/Volumes/BACKUP/kit-workspace" --target "/Volumes/SSD/Restored Kit" --acknowledge-private-data
```

Restore verifies files before staging and during copying. With `kit.json`, it generates an empty `.setup.lock`. Select the restored folder in a compatible app to bind its new volume and folder identity. Legacy installations need trusted code and dependencies supplied separately.

Check a known document/search, models, private state and pack status; keep the backup until these pass. Small offline fixtures verify restoration with the source renamed away and fresh workspace selection. Physical separate-drive, scale and release-specific acceptance remain separate checks.

## Upgrade or reverse an Alpha.4 upgrade

Use an unmodified Alpha.4 distribution in a subfolder of a mounted APFS volume. Make an independent backup first. Stop its services, close its files and leave its folder. From a separate verified Alpha.5 extraction, use Python 3.13 and replace the example path.

```sh
python3 -I scripts/upgrade_alpha4.py "/Volumes/SSD/offline-kit"
```

The helper verifies the supported baseline, clones the workspace, copies the updated application and swaps the folders. Open the kit at its original path and verify files, models, conversations, maps, index and settings. Keep the adjacent `.alpha4-backup` folder. It shares the same drive and cannot protect against drive loss. Leave space for subsequent changes.

To reverse the upgrade, stop the kit and close its files. From the separate Alpha.5 extraction, run:

```sh
python3 -I scripts/upgrade_alpha4.py --rollback "/Volumes/SSD/offline-kit"
```

The current development helper blocks reversal when files changed after the upgrade. If you choose to keep later edits in the adjacent upgraded copy, rerun with `--retain-upgraded-copy`. Review and keep that copy until you have recovered every needed edit. Older release archives may not include this safeguard; check the helper supplied with the archive you are using.

The original workspace returns to its path. The backup folder now holds the upgraded copy, including work made after upgrading. Keep both copies. Changes are not merged automatically. If preparation failed, preserve any partial copy for inspection. For a different starting version, use its qualified migration instructions. Alpha.5-to-Beta migration remains under development.

For installation failures, use [troubleshooting](troubleshooting.md). Review [privacy and retained copies](privacy.md#local-state-and-retention) before sharing a backup or restoring old history.

For supported versions, preserved data and current update limits, see the [update compatibility reference](reference/UPDATE_COMPATIBILITY.md).

A backup can contain settings or project files you later deleted from the kit. Restoring an older backup restores those copies too. Review its contents before restoring and keep only the backups you still need.

# Common onboarding issues

Start from the kit directory. Do not reformat or reinstall as a first response.

| Error / symptom | Resolution |
| --- | --- |
| Missing Git/Make or Apple tools (SETUP-001 proposed) | Run `bash bootstrap.sh developer-tools`; follow Apple installation guidance. |
| SETUP-002 unsupported filesystem | Back up and verify your files. Use writable external APFS, preferably encrypted. FAT32/exFAT are unsupported. |
| `stat() got an unexpected keyword argument 'follow_symlinks'` (alpha.2) | Complete provisioning, then run `make library-list PYTHON=./projects/offline-lab/.venv/bin/python`. |
| Insufficient space | Check `df -h .`; review optional content sizes; use a larger drive rather than deleting unknown files. |
| Ollama port occupied (11435 in alpha.3) | Inspect the reported port using `lsof -nP -iTCP:11435 -sTCP:LISTEN` for alpha.3 or substitute `11434` for alpha.2. Do not repeatedly kill a respawning service or stop unrelated processes. |
| Browser reports that the session ended | Restart the launcher and open the home URL it prints on the same Mac. |
| 503 Local sign-in storage unavailable (alpha.2) | Inspect filesystem and permissions. FAT32 cannot publish the private session key using hardlinks. Upgrade to a validated compatible release; do not weaken permissions. |
| SETUP-010 cannot inspect volume | Reconnect/unlock the drive, check actual mount path and retry. |
| SETUP-011 read-only or internal volume | Choose a writable external APFS volume. |
| SETUP-012 filesystem capability failure | Check ownership and write access; run storage-check again. Never recursively change permissions. |
| uv hardlink warning | Copy fallback is nonfatal if provisioning succeeds. Alpha.3 explicitly selects copy mode during bootstrap. |
| Missing browser bundle | Restore verified release archive; a source-only clone may not include compiled assets. |
| Download interrupted / no network | Restore connectivity and rerun setup-online in the same checkout. |

## Catalog recovery

**Retry library** checks Home again. If the catalog is missing or its schema needs updating, the button runs the local indexer and refreshes Home and local readiness when it finishes. After reconnecting the original drive, restart Offline Kit before retrying. If your session ended, restart the launcher and open the address it prints on the same Mac.

For a missing catalog, run `make index` from the Offline Kit folder, then `make index-verify`. For an unreadable catalog or unsafe path, first confirm the original drive with `bash bootstrap.sh storage-check` and inspect `make index-stats`. If the catalog or index directory is a symlink or the indexer refuses the database, stop and review [general troubleshooting](../troubleshooting.md) before moving or rebuilding anything. Keep your source files and downloaded models in place.

## Diagnostics

```sh
diskutil info /Volumes/OFFLINE-KIT
bash bootstrap.sh plan
bash bootstrap.sh storage-check
bash bootstrap.sh doctor
```

The drive name is an example. Never share browser passwords, personal paths, volume UUIDs, tokens, library contents or unredacted logs in bug reports. Record release, macOS version, hardware, filesystem, command and sanitized error.

For other runtime issues see [general troubleshooting](../troubleshooting.md).

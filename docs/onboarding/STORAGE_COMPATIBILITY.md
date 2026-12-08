# Storage compatibility

| Format | Alpha policy |
| --- | --- |
| APFS / APFS Encrypted | Required; encryption recommended |
| exFAT | Unsupported |
| FAT32 | Unsupported; individual files limited to 4 GiB minus one byte |
| Other formats | Not qualified |

USB flash drives and SSDs can both use APFS. The filesystem must provide private file permissions, symbolic links and hardlinks. APFS alone does not guarantee adequate performance or working ownership.

Inspect the mounted drive with `diskutil info /Volumes/OFFLINE-KIT` (substitute the actual volume name). Run `bash bootstrap.sh plan` for read-only checks and `bash bootstrap.sh storage-check` for a temporary capability probe. The probe never formats the drive.

If the drive is incompatible, back up all files and verify the backup before using Disk Utility. Choose View > Show All Devices, identify the correct external physical device by capacity and name, then erase only if you intend to destroy all existing data. Use GUID Partition Map and APFS (Encrypted recommended). Keep the password safely. Extract a fresh verified release into the prepared volume. Do not copy a partially provisioned runtime across incompatible filesystems.

If private permissions fail on APFS, inspect Finder Get Info > Sharing & Permissions and the volume ownership setting. Do not apply recursive chmod/chown or disable authentication. See [troubleshooting](TROUBLESHOOTING.md).

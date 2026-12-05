# Backup/restore validation evidence

2026-11-13 development-M5 validation; see [acceptance record](../../M7_BACKUP_RESTORE.md).

`validation.json` contains aggregate real-backup results, encryption/mount facts,
manifest and implementation hashes, restore/copy comparison, and restored catalog
checks. Private project filenames, source contents and the snapshot manifest are
not included. The persistent snapshot is on the user-selected encrypted internal
volume; the restored copy is a new directory on the encrypted external SSD.

The copied personal data and its derived restored catalog remain local and outside
this Git checkout. Synthetic failure tests in `tests/test_recovery.py` are separate
from this real-data validation. No M1 execution, physical unplug, replacement-disk,
filesystem point-in-time snapshot or full downloaded-library recovery is claimed.

`git-fixture.json` records the separate synthetic repository restoration.
`regression.json` records the 18 focused and 203 full-suite passing tests.

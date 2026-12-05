# M7 — Portability and recovery checks

**Current status (2026-11-14):** This is a historical slice record. Subsequent
[M1 acceptance](M7_M1_ACCEPTANCE.md) closed M7 for its recorded scope. See the
[private v1.3.0 baseline](PRIVATE_RELEASE_BASELINE.md) for final release notes
and the refreshed backup; earlier pending-gate statements below describe the
state at the time of this slice.

Date: 2026-11-13. Scope: U06/U07 (catalog integrity), U12 (local UI), and
U13 (reuse on another device). This is development-M5 evidence; target-M1
installation, actual alternate-user permissions and physical USB recovery remain
separate acceptance gates.

## Plan and boundaries

1. Reproduce alternate-path and user-home failures using disposable fixtures.
2. Fix Makefile/root derivation, per-user reader discovery, mount-loss handling
   and shutdown ownership checks; preserve existing CLI commands.
3. Exercise real mount/eject/remount behavior on a new disposable APFS disk image
   containing only trusted toolkit code and synthetic project/configuration data.
4. Run focused and full regressions; retain aggregate evidence and update guidance.

The physical OFFLINE-KIT SSD remains mounted. No production service is stopped,
no personal data is restored or moved, and no host software or network download
is required. Synthetic downloads use in-memory responses. The disk image is new
scratch storage, not a reformatted disk.

## Results

**Portability/recovery slice passed on the development Mac.**

| Check | Evidence |
| --- | --- |
| Alternate checkout path | `make -f` from an unrelated working directory works with spaces, repeated spaces and apostrophes; `make test` discovers checkout tests |
| Different volume label | Real APFS image mounted at `/Volumes/Kit Portability r6zi 2jj`; plan, content/library plan, index, search and catalog verification passed |
| Moved checkout | Renamed fixture checkout; existing catalog search/hash verification still passed with relative source paths |
| Backup/restore at alternate mount | Synthetic project/configuration snapshot created on another filesystem, verified and restored to a new directory on the image |
| Simulated user homes | Two synthetic home paths discover their own `~/Applications` readers; system fallback and explicit Settings overrides retained |
| Offline UI launcher | Relocated Unicode/spaces checkout and alternate home passed using a stub runtime; no real app launch |
| Lost/replaced workspace | Index/download fixtures abort, leave replacement directories untouched, preserve the original catalog, and work again after restoration/restart |
| Directory-read failure | Index scan aborts and retains catalog rows instead of treating an incomplete walk as deletions |
| Normal ejection/remount | Real fixture volume ejected with `--keep-ai-helpers`, reattached, searched and verified, then ejected again |
| Ejection prerequisites | Missing/replaced mount, replacement on retry, service-stop failure and unavailable process inspection cancel ejection |
| Service ownership | Stale/foreign PIDs, loose command matches, wrong model path/bind and unreadable process environment rejected in fixtures |
| Production preservation | Original OFFLINE-KIT workspace identity and catalog SHA-256 unchanged across the native image rehearsal |

The first native ejection attempt ran inside a nested `deny network*` sandbox.
macOS refused `ps`, and ejection correctly stopped with the image still mounted.
The successful native ejection runs used normal local process inspection outside
that nested sandbox. Planning, indexing, search, backup/restore and image
reattachment ran under `deny network*`; no network operation was requested for
ejection. Helper cleanup was disabled for the native image run and covered by
mocked process fixtures instead.

## Fixes

- Makefile root discovery preserves whitespace; test discovery uses the checkout
  directory even when invoked with `-f` from elsewhere.
- Python storage guards derive `/Volumes/<volume>` from the relevant source or
  restore target, require a real mount for modifying CLI operations, and retain
  mount/workspace device and inode identity. Backup restore no longer assumes
  the canonical volume label.
- Indexing refuses a missing workspace before creating directories. Scans check
  identity during traversal and before commit; unreadable walks raise and roll
  back. Download streams and metadata publication check the same operation's
  workspace identity and stop after replacement/loss instead of saving error
  state into a newly appearing directory.
- The Bash mount guard uses stock macOS `diskutil`, `plutil` and `stat` to verify
  the mount point, volume UUID, device and directory identity. Bootstrap checks
  before runtime mutations. Ejection stages its guard off-volume, rechecks
  before shutdown/helper signals and every retry, and targets the captured device.
- Ollama ownership requires the same UID, exact executable/serve command, expected
  SSD model store and loopback bind. An unverified process receives no signal.
- Web and CLI Kiwix discovery recognize the current user's Applications folder;
  web discovery also handles per-user VS Code. Explicit saved paths remain
  authoritative and can need reselection on a different Mac.

## Verification

- Full regression: `python3 -m unittest discover -s tests -v` — **226 passed in 38.055s**.
- Focused storage portability: 10 passed; Makefile portability: 4 passed;
  eject: 17 passed; Ollama suites: 18 passed (included in the full suite).
- `bash -n bootstrap.sh scripts/eject_offline.sh scripts/ssd_mount.sh scripts/serve_ui_offline.sh`,
  `make plan`, `make content-plan PROFILE=starter`, `git diff --check` — passed.
- Independent review findings around metadata publication and index connection
  cleanup were fixed; their regression checks passed.

See [aggregate evidence](evidence/m7-portability-recovery/README.md) for the
native disk-image results and regression counts. Tests use synthetic content;
no private project filenames, prompts, process environments or backup contents
are included in tracked evidence.

## Moving to another mount or Mac user

1. Stop services and eject normally before moving the physical SSD. Unlock it on
   the destination Mac and confirm its actual Finder volume name.
2. Use the new absolute checkout path, quoted when it contains spaces. For example:

   ```sh
   kit_path="/Volumes/My Offline SSD/offline-kit"
   make -f "$kit_path/Makefile" plan
   make -f "$kit_path/Makefile" library-plan PACK=programming
   ```

   Index, download, backup and runtime-writing commands require the checkout on
   a real mounted volume below `/Volumes`. `make plan` and `make content-plan` remain available for
   ordinary development checkouts; `library-plan` expects a volume-rooted path. A command cannot load its script after the disk is gone.
3. Verify/install the staged compatible host tools using [OFFLINE_REBUILD.md](OFFLINE_REBUILD.md).
   Recreate Python environments from the locked local artifacts after a path,
   interpreter, architecture or account change; copied venv shebangs and absolute
   interpreter links are not guaranteed portable. Rebuild the catalog if needed.
4. Default reader discovery follows the current home. Reselect saved absolute
   app paths in Library → Apps when necessary. Restart services after remounting; do
   not reuse stale running processes or PID files as proof of ownership.
5. Check source readability and runtime-directory writability under the actual
   destination account. Private snapshots use 0700/0600 and may need an authorized
   owner/admin transfer; do not relax privacy permissions across the whole SSD.
6. Re-run the [target acceptance checklist](TARGET_M1_ACCEPTANCE.md), including
   disconnected Chat/search and memory measurements, before relying on the new Mac.

The optional home Makefile shortcut defaults to the canonical path; use its
`FILE=` override after relocation. The Bash launcher/eject paths themselves are
quoted and derive the current volume.

## Limits and remaining M7 gates

Periodic identity checks are not an atomic filesystem transaction and do not
prove every possible removal/race timing. Backup copies retain their separate
pinned-descriptor guarantees. The native image test validates macOS mount/eject
behavior, not USB power loss, physical reconnection or replacement hardware.
Simulated homes validate path assumptions, not a real alternate UID, APFS
ownership, keychain or macOS application approvals. Runtime stop signals were
mocked; the native image contained no running UI/Ollama process.

The image remains ejected; its synthetic data and separate synthetic snapshot
are retained under `/private/tmp/offline-kit-portability-r6zi_2jj`. The user's
persistent encrypted backup remains unchanged. Target-M1 host installation,
physical remount/recovery, final memory/timing measurements, CI/security/license
release checks and rollback evidence remain. No commit, push or merge performed.

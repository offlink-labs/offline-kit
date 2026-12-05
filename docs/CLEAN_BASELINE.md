# Clean repository baseline

This source tree reconciles the primary SSD working snapshot with the default
branch reviewed on 2026-11-23. The repository is named
`arelis-offlink/offline-kit-v0-20261124`; the product and canonical runtime folder
remain OFFLINE-KIT and `/Volumes/OFFLINE-KIT/offline-kit`.

The reconciliation preserves the responsive desktop UI, maps import/search/package
work, translation adapter and onboarding from main. It also preserves the SSD's
bounded extraction worker, pinned-directory download staging, path validation,
launcher fixes and M8 research tools. Downloads combine pinned staging with reads
bounded by the remaining file and transfer budgets.

The other SSD worktree's explicit-root indexing and portable acceptance preparation
are retained. `apps/pwa/` preserves a standalone experimental phone-map prototype;
it is not loaded by the desktop app and does not establish phone acceptance.
Older experimental candidates, generated bundles, untracked device screenshots,
runtime logs and recovery map copies remain in the private backups instead of
being promoted into this source tree. Models, installed content, environments and
credentials are not included.

Historical documentation and evidence retain their original scope. Some personal
identifiers and local home paths have been anonymized, so original evidence-file
hashes may refer to the private archived originals. Old PR/commit references are
historical context, not objects promised to exist in this repository. None of the
reconciliation work upgrades an experimental or hardware acceptance claim.

The fresh Git repository starts with a neutral initial commit. The rollback check
uses a bundled source-only fixture rather than requiring a historical commit.
See [rollback validation](RELEASE_ROLLBACK.md). Build-time advisory mitigation
continues to expire on 2026-12-13 and requires the enforced build path and fresh
evidence; the expiry has not been extended.

The original SSD checkout and its verified local/history/worktree backups remain
separate. Keep those backups private and copy the complete set to a second drive
before retiring the old repository or runtime folder.

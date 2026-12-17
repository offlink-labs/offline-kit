# Recovery manifest limit validation

Implementation: `2ec2ab835a64ffb66a72f91d1d9f55efc39c4c72` on the prerequisite release-quality branch. This fixes the backup reliability finding from the final review of PR #56. It does not merge or close #40, enroll production keys, or grant physical or independent acceptance.

Backup creation and reading now share a 16 MiB serialized-byte limit. Creation computes the exact manifest size from selected paths, sizes, modes and fixed-width hashes before staging or copying. It bounds encoding again before publication. Reading checks the initial size and bounds the actual read, including growth after the size check. Existing manifest formatting and both backup schemas remain supported.

[Validation](validation.json) records four regressions covering both backup scopes, the exact boundary, one-byte overflow, unexpected final growth and reader growth. The original 10,000-file Unicode-path reproduction now refuses creation before staging or copying. No backup is published and source files remain intact. This is a refusal test, not a claim that the previously oversized backup can now be restored.

All 1,790 prerequisite tests pass with no failures or skips. The [small workspace rehearsal](workspace-rehearsal.json) restores synthetic data while the original source path is unavailable and verifies the promised data. The prior 20 GiB rehearsal evidence remains unchanged; it was not repeated for this manifest-only correction.

Both 56-page handbooks build. Offline Chrome passes eight required chapters, search and 476 local targets without external requests or browser failures. All 11 archive release-gate tests pass; both editions retain 54 matching source attachments. Inventory, source/license checks, traceability, shell syntax and read-only plans pass. Hosted CI and release-target safeguards remain separate checks.

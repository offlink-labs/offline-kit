# M7 final review and acceptance evidence

2026-11-14. [M1 report](../../M7_M1_ACCEPTANCE.md) distinguishes user-reported
functional passes from unrecorded quantitative hardware measurements.

- `local-checks.json`: final development-M5 checks, exact commands and outcomes.
  Application source remains at `f87fc2d`; the follow-up only changes docs/evidence.
- `rollback.json`: fresh network-denied M6/candidate/M6 synthetic compatibility
  rehearsal, source hashes and preserved data. No production service was stopped.
- Final hosted checks and merge outcome: [private PR #25](https://github.com/offlink-studio/offline-kit/pull/25).
  Earlier CI head-specific evidence is preserved in the existing dated records.

The local suite passed 287 tests in 39.194 seconds with zero skips using isolated
Python 3.12.16 and OS network denial. The first attempt could not apply a nested
sandbox; it ran no tests. The approved rerun applied macOS network denial and
passed. Release/license checks covered 230 dependency entries and three font
notices; shell syntax, read-only plans and whitespace checks passed. Staged M1
inventory still verified 13/13 artifacts for macOS 27.2 on the development Mac.

Final review revisited the developer-tools follow-up and prior release findings;
no new blocking code issue was found. No application changes were needed.
This is a bounded review with regression evidence, not a guarantee of absence
of defects. Existing npm advisory applicability limits remain in force.

No raw personal histories, backup manifests or process environments were saved.
The actual M1 checks are user-reported; this development run does not fill in
missing M1 response times, peak memory or swap readings. M7 remains acceptance
pending for those measurements. No tag, release or visibility change is included.

Subsequent target evidence: the [M1 report review](../m7-m1-acceptance/README.md)
closes the then-open measurement gate, retaining warning-pressure and swap-growth
caveats. This directory's original development-only evidence remains historical.

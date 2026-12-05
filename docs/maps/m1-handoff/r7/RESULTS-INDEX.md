# Revision 7 · M1 desktop Maps results index

Build `408e21df6dc8cdc4927aed1937306eda845aea0a`. Copy this file into a fresh revision 7 session as described in [the operator checklist](OPERATOR-CHECKLIST.md). Use a role label for attribution. Record paths relative to the SSD or to the saved session. For each retry add a row and retain the original evidence.

| Session record | Observed value |
| --- | --- |
| Session ID, start/end and time zone | Pending |
| Chip, RAM, macOS version/build, Chrome, Python and Node | Pending |
| Commit, checksum result, free space, background load | Pending |
| Offline interval, adapters checked, network restored | Pending |
| Operator role, reviewer role and review date | Pending |

| Gate | Evidence to index | Actual evidence path or run ID | Technical verdict | Manual or review verdict |
| --- | --- | --- | --- | --- |
| MAP-01 worldwide viewer | browser.json, preflight.json, manual-checks.json, M4 query, screenshots, pressure and remount observations | — | Unrun | Unreviewed |
| MAP-02 regional maps | m1-report.json, browser/report.json, trace, manual-results.json, screenshots, restored-file preflight | — | Unrun | Unreviewed |
| MAP-03 initial import | evaluation.json and run/ including range timings, browser, source preservation, M4 and app checks | — | Unrun | Unreviewed |
| MAP-03 remount | Same evaluation.json and resume directory, volume and digest match, hash-specific decision and scope | — | Unrun | Unreviewed |
| MAP-05 search | api.json, browser.json, 49 cases, active edition and independent fixture decision | — | Unrun | Unreviewed |
| MAP-05 interaction and recovery | keyboard.json, recovery.json, VoiceOver notes, DNS trace, per-scope memory baseline/peak, physical loss and recovery | — | Unrun | Unreviewed |

Use **Pass**, **Fail** or **Incomplete** after each attempt. Record an exit code, the first failed threshold or missing observation, and the relevant evidence. A technical pass can coexist with a pending manual or distribution decision. Award overall acceptance only when every required gate for that milestone is evidenced and reviewed.

| Milestone | Overall verdict | Failure, missing evidence or decision | Follow-up / reviewer role |
| --- | --- | --- | --- |
| MAP-01 | Unrun | | |
| MAP-02 | Unrun | | |
| MAP-03 | Unrun | | |
| MAP-05 | Unrun | | |

## Preparation evidence on the M5

The [offline production build](preparation/ui-build.txt) used the merged checkout. The [MAP-02 preflight](preparation/map02-preflight.txt) verifies the private region packages, bundled app, Node, Playwright, Chrome and SSD Python. The [desktop prerequisites](preparation/desktop-prerequisites.json) cover the worldwide overview, Portugal import and M4 check. The [MAP-05 inventory](preparation/map05-inventory.json) verifies the installed base packages and identifies the mounted SSD. The v4 import is staged for the operator update. The [disposable MAP-05 rehearsal](preparation/map05-rehearsal.json) passed 49/49 queries and the [focused regression suite](preparation/tests.txt) passed 65 tests.

The initial [MAP-02 browser run](preparation/map02-browser/report.json) exposed a region-boundary expectation in the test harness. The [final browser report](preparation/map02-browser-final/report.json) passed with the boundary-aware harness across Atlanta, Valencia and Portugal. All 9 warm zooms, 15 directional/zoom-out probes and 81 fixed views completed. The browser recorded zero external application requests and zero failed map requests. Use the [build record](preparation/build.json) and [checksums](preparation/candidate.sha256) to identify this package. Save target-device results in a fresh session.

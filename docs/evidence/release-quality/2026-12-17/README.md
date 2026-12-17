# Release quality validation — 17 December 2026

Implementation revision: `164a8edd68e17235948e13957b9a7db4cdf103b6`. These results cover the development checkout and disposable fixtures. No distributable release archive was nominated or approved by this work. Hosted CI has not run for this local branch. Independent reader acceptance remains open; #37 and #40 were not closed.

## Verified results

- [Regression suite](unit-tests.json): 1,743 tests passed, no failures, errors or skips.
- Website and offline handbook: 56 pages each. Eight required chapters, offline search and 475 local targets passed browser checks with no external requests or browser errors. All 11 negative handbook gates passed.
- [Documentation counts](documentation-counts.json): 24 active pages and 20,829 words, versus the corrected baseline of 50 and 37,963. The expanded #40 cohort includes the full update compatibility reference and procedures folded into testing. Generated evidence and pointer stubs are excluded. This is not a new classification of every pre-existing repository document.
- [Data journeys](data-journeys.json): disposable setup, chat, indexing, export, update and metadata restore traces passed. Native process capture and real inference are outside that harness.
- [Large workspace recovery](workspace-recovery-large.json): 10,000 documents and 20 GiB of fully written assets. Input, backup and restored inventories match. Synthetic SQLite search, settings and private records reopened. Missing and tampered backups were rejected. Backup took 31.17 seconds; restore took 39.01 seconds. Total rehearsal took 137.88 seconds, including generation and verification. Observed allocation across three copies was 64,575,180,800 bytes; the capacity precheck required 64,815,824,896 bytes. Temporary data was removed.
- Production-bundle diagnostics and recovery browser flows passed with synthetic local services. Source scanning, inventory drift checks, generated status, shell syntax and read-only installation/content plans passed. [Validation metadata](validation.json) binds the preserved evidence.

The large rehearsal renamed the original fixture away before restoration, on one host filesystem. It does not prove separate-drive recovery, physical disconnect behavior, real model inference or all application schemas. Separate smaller tests exercised actual UI state, pack receipts and catalog search.

## Scope still open

| Work | Remaining acceptance or implementation |
| --- | --- |
| #37–39 privacy | Real process/browser/model capture, connected and disconnected journeys, explicit-download payload review and independent exact-archive evidence. The observation checker never grants acceptance. |
| #40–42 documentation | Two independent readers must complete the timed handbook tasks. Generated status continues to report the nominated RC2 record; current checkout tests do not approve that archive. |
| #43, #44, #46 startup | Packaged startup now shares dispatch preflight. Legacy entry-point consolidation, physical launch/stop cycles and VoiceOver acceptance remain. |
| #45 first use | The twelve-participant USB/SSD first-use study remains. |
| #18, #47–48 updates | UI schema guards and the existing Alpha.4 helper are hardened. A general authenticated Beta updater, complete supported-transition migrations, every durable-transition fault case and physical USB/SSD interruption trials remain. Publisher trust must be established before package authentication can be implemented honestly. |
| #49 recovery | Workspace backup is implemented and tested locally. Separate physical drives, original disconnected, supported-release reopen checks and media-specific space/time acceptance remain. |
| #50 packages | Versioned inventories and handbook-derived source packaging are implemented. Upgrade consumers, retirement of historical per-release file lists and Builder/app catalog acceptance remain. |
| #16–17 release | Licensing, supported-hardware evidence, current dependency/build review, exact-artifact approval and authorized publication remain. |

No fixture result is a waiver of these gates. See the maintained [release acceptance guide](../../../RELEASE_ACCEPTANCE.md) and [update compatibility reference](../../../reference/UPDATE_COMPATIBILITY.md).

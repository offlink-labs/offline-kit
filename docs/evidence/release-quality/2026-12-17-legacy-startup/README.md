# Legacy startup and release automation validation

Implementation revision: `565276a5380e3559c23454b1e5180f3936ce47f7`. Local development evidence, not approval of a release archive. Hosted CI has not run for this unpushed branch. Physical trials and independent acceptance remain open.

## Changes verified

Shell, direct Python CLI and lazy Uvicorn compatibility entrypoints use the same read-only legacy preflight. Missing runtime/interface assets stop startup; missing catalog/model assets permit the recovery UI. Direct CLI help works without third-party packages, and missing dependencies give repair guidance without a traceback. Chat-only bootstrap applies shared storage policy before folder creation or listener startup. Native packaged setup retains its own identity and lifecycle contract.

The canonical acceptance validator now requires reviewer attribution on every check, including deferrals. Changing attribution invalidates the approval ID. New records start with pending reviewers; old rejected records were not rewritten. Collection consumes the versioned package inventory and binds its digest. A supplied inventory is checked against independently scanned archive contents and the expected release identity before reports are published. Inventory consistency does not authenticate the publisher.

Rollback checks prior shipped files and redundant saved interface/handbook copies even when later user edits are retained. New disposable tests cover corruption, missing/linked retained trees, persistence/publication failures, disappearing source/destination folders and repeated retries. Matching corruption in both redundant copies remains outside that comparison; physical APFS behavior is not qualified by simulations.

## Results

[All 1,786 tests passed](unit-tests.json), with no failures, errors or skips. Both handbooks built successfully; eight required chapters, offline search and 476 local targets passed browser checks with zero external requests or browser errors. All eleven negative handbook gates passed. Source checks, inventory checks, generated release status, six disposable data journeys, shell syntax and read-only plans passed. [Validation metadata](validation.json) records commands and evidence hashes.

The [expanded documentation audit](documentation-counts.json) counts 24 active pages and 21,671 words against the corrected baseline of 50 and 37,963. That is a 52% page reduction and 42.92% word reduction, within the agreed caps. It includes the entire update compatibility and trust-policy reference. There are no exact duplicate groups, broken local links or missing legacy anchors. The historical comparison still identifies only the earlier #53 licensing revision, not a change made here.

## Publisher recommendation and remaining scope

The [Beta trust policy proposal](../../../reference/UPDATE_COMPATIBILITY.md#recommended-beta-publisher-trust-policy) recommends TUF, separate root/release key custody with two-of-three thresholds, scoped automation keys, authenticated bootstrap/rotation, expiry enforcement and preserved rollback state. It retains the existing exact-artifact human approval. No keys were created or activated; the recommendation is not an implemented authentication mechanism.

The general authenticated Beta updater, full supported application/data migration matrix and replacement of historical per-release file lists remain implementation work. Real process/network capture, physical USB/SSD trials, independent reader/first-use acceptance, licensing and exact-release approval remain open. The previous large recovery rehearsal was not repeated: production recovery copying code did not change in this slice. No release was published and no issue was closed.

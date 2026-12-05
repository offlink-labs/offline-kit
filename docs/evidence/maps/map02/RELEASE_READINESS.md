# MAP-02 release readiness — 2026-11-22

**Technical acceptance complete; public release blocked on two outstanding gates.**

| Item | Result | Evidence / next action |
| --- | --- | --- |
| M1 offline, recovery, labels and coverage review | Passed | [Technical acceptance](TECHNICAL_ACCEPTANCE.md) |
| Three candidate archives: hash, size, structure, bounds, zoom and immutable URL/key consistency | Passed | [Fresh local validation](release-plan-validation-2026-11-22.json) |
| Collected notice material integrity | Seven of seven recorded hashes match | [Packet audit](notice-packet-audit-2026-11-22.json); integrity is not inventory completeness |
| Written counsel approval for each hash | Pending | Existing [counsel brief](../../../maps/MAP_02_COUNSEL_BRIEF.md) contains exact hashes and decision fields |
| Complete build-specific notices and access offer | Pending | [Draft packet](../../../maps/map02-release-notices/README.md); exact upstream 20261116 inputs and required offer must be resolved |
| Publication, public GET/HEAD/206/CORS/full hash, real hosted install | Not run; depends on above | [Release procedure](../../../maps/MAP_02_RELEASE.md) |

The release plan now records the three accepted technical gates as true and leaves the two unresolved gates false. The production catalog is still empty; no objects were uploaded and no messages were sent.

Search on 2026-11-22 covered all three connected Gmail accounts for recent MAP-02/PMTiles/Protomaps messages, with a focused counsel/clearance search in the account containing the correspondence. The focused results contained outgoing requests, including the November 21 follow-up, and no final decision. This is a search finding, not proof that no approval exists elsewhere. If counsel supplied a decision through another channel, attach it for review against all three exact hashes.

## Remaining action order

1. Counsel returns a written decision tied to the three hashes in the brief, including classification, intended free worldwide distribution, notice requirements and any source/method access offer.
2. Engineering pins the exact upstream build inputs and implements those conditions in per-release NOTICE/license/source-access files. Hash those files and assign immutable public locations. Review offline display and recipient terms against the decision.
3. Product owner approves the concrete release package. Publish only the approved objects and notices, then run the prepared delivery verifier and a real browser install. Activate the production catalog only after delivery checks pass.

## Local validation

`python -B -m unittest tests.test_map02_release tests.test_map02_delivery tests.test_run_map03_m1_acceptance tests.test_map_imports -q`: 29 tests passed using the staged r7 Python environment. The fresh release validator passed all three archives. These are local tests, not public delivery or physical remount evidence.

MAP-03 preparation and operator commands are in [the M1 handoff](../../../maps/MAP_03_NEXT_RUN.md). MAP-03 is not accepted by this checklist.

## Notice preparation update — 2026-11-22

A [concrete per-package notice/access packet](../../../maps/map02-release-notices/release-candidate/README.md) now includes official ODbL and CC-BY texts, exact archive notices and extraction records, proposed recipient/access terms, source-build metadata, and planned immutable notice URLs. All 21 artifacts matched the three package manifests. Upstream build metadata confirms the recorded source BLAKE3 and version but omits exact input revisions; the complete-build-notices gate remains false pending those facts and counsel review. No publication was performed.

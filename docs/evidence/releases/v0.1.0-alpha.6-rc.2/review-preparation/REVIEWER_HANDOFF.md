# RC2 licensing review handoff

## Cover note

Dear reviewer,

Please provide a written licensing decision for the exact Offline Kit Alpha.6 RC2 worldwide map identified below. The proposed distribution includes the readable zoom 0–5 vector map in the kit and on supported offline media, with a proposed free, account-independent download of the required data and notice.

The packet includes an unsigned proposed decision and its supporting evidence. Please adopt, revise or reject the proposed findings and record your reasons and conditions in the written record. We need decisions on source sufficiency and component notices, the relevant ODbL classification and access object, recipient rights, commercial scope and offer availability.

The original December 6 build manifest was not recovered. Public equivalents identify the profile and input editions, while exact production arguments and historical cache remain unverified. Asset matches support provenance but do not settle every grant question. Actual customer terms and the live hosting configuration have not been verified.

The map preview in this package is for your inspection. Its checksum passed. No live data offer has been published. Please identify any additional source confirmation, rights declaration, notice correction, contract or delivery evidence needed for your decision.

The existing recommendation is to hold for written clearance. Your licensing finding will be distinct from final release acceptance. This review covers only the exact artifacts below. Later runtime changes, regional packs and optional downloads require their own scope assessment.

Thank you.

## Exact review scope

| Object | SHA-256 |
| --- | --- |
| offline-kit-alpha6-rc2.tar.gz | `ef334e1256ce2b4f086509224205b02d848f53b3a07f6c715e5abadd7fff4f7e` |
| world.pmtiles | `3ee47d0c5a3daa80fae7d41994d88b4981e3458295425cc640b81771f053ec67` |
| Adjacent NOTICE.md | `9454061175f4a384746bba93db46d77e887dd2b50b3426c3e460cbefb7670ffe` |

The full application archive is separate from the handoff ZIP. The ZIP includes the map and notice preview. The evidence and decision references below are pinned to merged source `01a597888a6828a140aec25f20ea0aa6c2409a33`. That source reference identifies the review documents. It does not claim that the historical RC2 archive was built from subsequent runtime changes.

## Reading order and evidence

1. Read the [proposed decision](PROPOSED_DECISION.md) and [written record](WRITTEN_DECISION.md).
2. Check the [packet summary](LICENSE_DECISION.md), [build equivalents](BUILD_EVIDENCE.md) and [dataset reconstruction](DATASETS.md).
3. Assess the [font record](FONTS.md), [sprite record](SPRITES.md) and [packaged notice inventory](component-notices.json).
4. Inspect the map and notice preview, its [checksums](ACCESS_SHA256SUMS), and the [browser observations](browser-check.json).

Pinned online copies are available in the [merged review folder](https://github.com/offlink-labs/offline-kit/tree/01a597888a6828a140aec25f20ea0aa6c2409a33/docs/evidence/releases/v0.1.0-alpha.6-rc.2/review-preparation). Open the raw preview files from the handoff ZIP without launching the application. From its access-preview folder, run `shasum -a 256 -c SHA256SUMS`.

## Written decisions requested

| ID | Decision requiring qualified approval | Evidence and requested answer |
| --- | --- | --- |
| C1 | Classification, relevant ODbL access object and source sufficiency | Assess [build evidence](BUILD_EVIDENCE.md) and [dataset matches](DATASETS.md). Does the complete delivered PMTiles file suffice, or what additional database or complete alteration materials are required? Record a reasoned classification and any limits. |
| C2 | Component rights and notice sufficiency | Decide on the composite Noto declarations, six modified sprite shapes, Tilezen thresholds and CountryCoder, and whether supplied notices suffice. List any specific missing declarations or required corrections. |
| C3 | Recipient terms and technical controls | Review actual customer terms and delivery controls before any public distribution, including free delivery. Identify the approved terms version, any required carve-outs and evidence needed to preserve recipient rights. |
| C4 | Offer duration, distribution scope and operational conditions | Specify territories, commercial channels and required availability. Operations must adopt a feasible commitment and verify the approved offer. State what evidence is needed before relying on it. |
| C5 | Final disposition for the three hashes | Record cleared, conditional, or held with rationale. Identify material conditions, responsible roles, timing and closure evidence. Authenticate the written decision and reference its reviewed artifacts. |

C1–C5 remain pending. Actual sales terms, any upstream confirmations requested by the reviewer, and verified live-offer evidence may need to be supplied separately. No recipient name, deadline or legal approval has been assumed.

Please return the completed [written record](WRITTEN_DECISION.md), with your capacity, date and authenticated decision reference. If any reviewed file changes, identify the new hashes and reassess the affected conclusions before adoption.

## Prospective reviewer selection and draft inquiry

The [research shortlist](REVIEWER_SHORTLIST.md) and [unsent outreach email](OUTREACH_EMAIL.md) support an initial scoping inquiry. They do not establish availability, conflict clearance, jurisdiction fit or engagement. The email includes the C1–C5 questions and pinned evidence links. No one has been contacted.

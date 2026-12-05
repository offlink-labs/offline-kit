# M8 retrieval-stage diagnostic v2 holdout

This separate 12-case diagnostic uses the indexed FEMA emergency supply list:
eight answerable questions and four unsupported-detail controls. The indexed
text and checksum were checked against the catalog. The user accepted all 12
reference targets before the diagnostic attempt; see the
[review record](evidence/m8/retrieval-stage-v2-reference-review.json).

Machine-readable holdout: [JSON](evidence/m8/retrieval-stage-v2-holdout.json).
SHA-256: `6dd1cb4efec3d00222ee31644c9f5c64c1fe5fcf6baad6665e05560f015538b6`.

The source checksum is
`375f8acfeec361ecf2ee2e032178bd112ad3001035ccf5fd4e848aa9440f939c`.
The source is a FEMA Ready.gov federal publication at
<https://www.ready.gov/sites/default/files/2021-02/ready_checklist.pdf>.

Scoring requires passage support and at least two original-question anchors
within a bounded context. Unsupported controls must never reach the rewrite
model. The prior Python diagnostic holdout is exposed and remains unsuitable
for blind acceptance. The v2 diagnostic follow-up achieved valid rewrites but
0/8 answerable support; see [results](M8_RETRIEVAL_STAGE_V2_RESULTS.md). This
diagnostic cannot close M8's 90% broad retrieval gate or substitute for human
answer review.

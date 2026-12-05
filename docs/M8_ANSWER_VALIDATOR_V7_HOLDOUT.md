# M8 answer-validator v7 holdout

This page tracks two versions. The originally accepted target set was frozen
on 2026-11-16 and used for the primary v7 comparison. Its exact contents and
original checks are archived in the accepted evidence links below. After that
run exposed the questions, AV7-07 was clarified; the current machine-readable
revision was frozen on 2026-11-17 before its supplemental diagnostic probes.
The source is the local [mobile compatibility and validation guide](mobile/compatibility-and-validation.md).

- Original accepted targets: [machine-readable set](evidence/m8/answer-validator-v7-accepted-holdout.json), SHA-256 `b15809b6d453ec2680e9dfa196b9b69d1a3ced31d966739dbe5d23d8b7227e48`.
- Original checks: [source and novelty check](evidence/m8/answer-validator-v7-accepted-source-check.json), [reference review](evidence/m8/answer-validator-v7-accepted-reference-review.json).
- Clarified post-exposure revision: [machine-readable set](evidence/m8/answer-validator-v7-holdout.json), SHA-256 `3abc7df81113e9c4ea3ed59cab1beb70400ec000bb096eedadd63f2ed5b24ddd`.
- Revision checks: [source check](evidence/m8/answer-validator-v7-source-check.json), [reference review](evidence/m8/answer-validator-v7-reference-review.json).

The holdout has eight supported facts and four controls for numeric limits the
source does not set. Exact questions and anchors were checked against all 325
cases in prior frozen M8 holdout JSON. No retrieval or model probe ran before
the final hash was recorded.

The clarified revision reuses the already-exposed v7 question set, so its two
supplemental runs are diagnostic only. Both versions are exposed; do not reuse
either for tuning. See the [v7 results](M8_ANSWER_VALIDATOR_V7_RESULTS.md).

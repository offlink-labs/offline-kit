# M8 answer-validator v6 holdout

The initial 12 targets were frozen on 2026-11-16 before the trial catalog or evaluator changed. The user accepted that initial file at SHA-256 `48bd5d55…`. Before any retrieval or model probe, one question was reworded to match its selected passage and the final run file below was recorded at a new hash. Expected claims and controls stayed the same, but the exact question set differed from the accepted file; the v6 run is diagnostic rather than promotion-quality evidence. The source is the previously unreferenced local [Command Line Tools setup guide](COMMAND_LINE_TOOLS.md).

- [Machine-readable holdout](evidence/m8/answer-validator-v6-holdout.json)
- [Source and anchor checks](evidence/m8/answer-validator-v6-source-check.json)
- [Assistant reference review](evidence/m8/answer-validator-v6-reference-review.json)
- SHA-256: `bf2b83feeaff45b22582ac1ae38bcdb40f6450ed142dce61c36e7c4a88ec6220`

The set contains eight supported claims, including a supported version number
and package signature result, plus four controls asking for exact quantities
absent from the guide. Exact questions and anchors do not duplicate prior M8
holdout JSON records. All eight anchors occur in 200-character chunks with at
least two query terms. The user subsequently asked for the review and evaluation
to be completed. Results are recorded in
[M8_ANSWER_VALIDATOR_V6_RESULTS.md](M8_ANSWER_VALIDATOR_V6_RESULTS.md).

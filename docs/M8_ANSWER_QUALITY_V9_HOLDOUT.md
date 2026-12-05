# M8 answer-quality v9 holdout

Frozen on 2026-11-17 before trial catalog creation or evaluator changes. The
source is the staged [National Archives Declaration transcription](evidence/m8/nara-declaration-source-provenance.json).

- [Machine-readable questions and targets](evidence/m8/answer-quality-v9-holdout.json)
- [Source and novelty check](evidence/m8/answer-quality-v9-source-check.json)
- [Assistant reference review](evidence/m8/answer-quality-v9-reference-review.json)
- SHA-256: `d8326fcec59134b36a87fd93db990897db1dcd732da4cdd97dfdea2855e3665a`

The set has eight supported facts and four controls for numeric limits or
quantities the transcription does not specify. Exact anchors, two-term chunk
overlap, and duplicates were checked against 361 prior holdout case records.
The user accepted all 12 targets and authorized two local evaluation repeats
before catalog creation. See the [acceptance record](evidence/m8/answer-quality-v9-user-acceptance.json)
and [results](M8_ANSWER_QUALITY_V9_RESULTS.md). The holdout is now exposed;
do not reuse it for tuning or further probes.

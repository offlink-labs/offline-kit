# M8 answer-quality v10 holdout

Frozen on 2026-11-17 before trial catalog creation or evaluator changes. The
source is the staged [National Archives transcription](evidence/m8/nara-emancipation-source-provenance.json).

- [Machine-readable questions and targets](evidence/m8/answer-quality-v10-holdout.json)
- [Source and novelty check](evidence/m8/answer-quality-v10-source-check.json)
- [Assistant reference review](evidence/m8/answer-quality-v10-reference-review.json)
- SHA-256: `1c71ed4eedfa4f12e80dc412dc5bfeb572a46310a368985a5ec77858c6efe877`

The set has eight supported claims and four controls for numeric details not
specified in the transcription. The exact anchors, same-chunk question-term
overlap, and novelty were checked against 373 cases in 33 prior holdout files.
The user accepted this exact hash and authorized two local evaluation repeats
before catalog creation. See the [acceptance record](evidence/m8/answer-quality-v10-user-acceptance.json).
Two authorized local repeats are complete. The candidate failed the
predeclared quality gate; this exposed holdout must not be reused for tuning.
See [results](M8_ANSWER_QUALITY_V10_RESULTS.md) and the
[manual answer review](evidence/m8/answer-quality-v10-answer-review.json).

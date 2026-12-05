# M8 answer-quality v8 plan

The fresh v8 candidate uses the staged National Archives transcription of the
U.S. Constitution, with source provenance recorded in
[`nara-constitution-source-provenance.json`](evidence/m8/nara-constitution-source-provenance.json).
The source was not used in v7. It was used in two local runs before the
acceptance record was written, so the frozen 12-case holdout is now exposed.
The source and novelty checks are linked from the
[holdout record](M8_ANSWER_QUALITY_V8_HOLDOUT.md).

The isolated catalog and both answer-generation runs predated the recorded
user-acceptance artifact. Those runs are pre-acceptance diagnostics and do not
count as approved evaluation. The set is exposed and retired; do not run
another pass or tune on it. See the [exposure review](evidence/m8/answer-quality-v8-exposure-review.json)
and [diagnostic results](M8_ANSWER_QUALITY_V8_RESULTS.md).

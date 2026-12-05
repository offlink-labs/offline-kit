# M8 answer-quality v10 plan

The v10 candidate uses a fresh, bounded National Archives transcript of the
Emancipation Proclamation. Its provenance, source check, and frozen 12-case
holdout are linked from the [holdout record](M8_ANSWER_QUALITY_V10_HOLDOUT.md).
The holdout SHA-256 was accepted and the user authorized two local repeats
before catalog creation; see the [acceptance record](evidence/m8/answer-quality-v10-user-acceptance.json).

After acceptance, stage the source in a fresh isolated evaluation workspace
and run strict FTS and IDF-weighted RRF twice using the existing local model and
fixed prompt/context settings. Apply the output validator to the same
weighted-RRF answers without additional model calls. Require at least 7/8
correct-and-cited positives and 4/4 clear control declines in each repeat,
with no material hallucination or positive-answer regression against strict
FTS. Keep retrieval and validator changes out of production unless every gate
passes.

The two authorized repeats are complete. The assistant reviewed both private
answer reports against the frozen claims and source. Repeat 1 scored 6/8
correct-and-cited positives and 1/4 clear control declines; repeat 2 scored
7/8 and 2/4. The paired validator safely replaced each unsupported vessel
count with a generic refusal, but generic refusals do not meet the explicit
clear-decline rule. The candidate failed the gate and remains unintegrated.
See [results](M8_ANSWER_QUALITY_V10_RESULTS.md), the
[machine-readable results](evidence/m8/answer-quality-v10-results.json), and
the [manual review](evidence/m8/answer-quality-v10-answer-review.json).

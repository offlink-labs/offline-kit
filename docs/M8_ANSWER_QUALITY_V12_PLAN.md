# M8 answer-quality v12 evaluation plan

The v12 targets are frozen in the [holdout](M8_ANSWER_QUALITY_V12_HOLDOUT.md).
Their exact SHA-256 is `52aebf46d4118b4aa87a336e7f7f50de0f5f34d8308389fb0c606ec447dd4b9a`.
The source provenance, source/novelty checks, and reference review are linked
there. This set tests the quantity guard with numeric ranges as well as
unsupported-detail controls and tests the evaluation-only two-query-term
context selector.

The user accepted all 12 targets and authorized exactly two local repeats; see
the [acceptance record](evidence/m8/answer-quality-v12-user-acceptance.json).
Create a fresh isolated catalog from the verified HTML snapshot, run strict FTS
and IDF-weighted RRF twice using the existing `gemma3:1b` configuration, and
apply the updated validator to the saved weighted-RRF answers without extra
model calls. Keep the prompt, model, context limits, and production settings
fixed.

The gate is at least 7/8 correct-and-cited positive answers and 4/4 clear
unsupported-detail declines in each repeat, no material hallucinations, and no
positive-answer regressions against strict FTS. Even a pass would only support
this stored NWS page and this evaluation candidate; it would not validate
current-warning answers or justify production integration by itself.

Both authorized repeats are complete. Weighted RRF scored 6/8 and 7/8 positive
answers, but 0/4 clear control declines in either repeat. Paired validation
rejected no answers, and both runs included unsupported numeric responses. The
candidate failed and the exposed v12 set is retired; see the [results](M8_ANSWER_QUALITY_V12_RESULTS.md).

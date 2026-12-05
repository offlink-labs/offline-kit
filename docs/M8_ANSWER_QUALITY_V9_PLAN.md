# M8 answer-quality v9 plan

The v9 candidate uses a fresh, bounded National Archives transcription source.
Its provenance, source check, and frozen 12-case holdout are linked from the
[holdout record](M8_ANSWER_QUALITY_V9_HOLDOUT.md). The user accepted all 12
targets and authorized the two repeats; see the
[acceptance record](evidence/m8/answer-quality-v9-user-acceptance.json).

After acceptance, build the v9 catalog from the staged source and run strict
FTS and IDF-weighted RRF twice using the existing local model and fixed
prompt/context settings. Apply the output validator to the same weighted-RRF
answers without additional model calls. Require at least 7/8 correct-and-cited
positives and 4/4 clear control declines in each repeat, with no material
hallucination or positive-answer regression against strict FTS. Keep all
retrieval and validator changes out of production unless every gate passes.

The two authorized repeats are complete and failed the answer-quality gate.
See the [results](M8_ANSWER_QUALITY_V9_RESULTS.md). The holdout is exposed and
must not be reused for tuning or another probe.

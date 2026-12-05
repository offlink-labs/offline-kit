# M8 answer-output validator v7 plan

The v7 holdout uses a local mobile compatibility and validation guide that has
not appeared in prior M8 evidence. The primary run used the accepted frozen
[target set](evidence/m8/answer-validator-v7-accepted-holdout.json). A later
AV7-07 clarification produced a post-exposure revision; both versions and
their checks are tracked in the [holdout record](M8_ANSWER_VALIDATOR_V7_HOLDOUT.md).
User acceptance is recorded in
[evidence](evidence/m8/answer-validator-v7-user-acceptance.json).

Run strict FTS and weighted RRF twice with the current local model. Apply the
validator to the same weighted-RRF generations to avoid sampling differences.
The answer-quality gate is 7/8 positives and 4/4 controls on both repeats, with
no regression on positives strict FTS supports. Keep the validator and retrieval
changes out of production unless every gate passes.

The completed paired run failed the positive-answer threshold. See the
[results and manual answer review](M8_ANSWER_VALIDATOR_V7_RESULTS.md) before
designing a new holdout.

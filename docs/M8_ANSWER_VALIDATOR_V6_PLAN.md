# M8 answer-output validator v6 plan

The v6 holdout uses a previously unreferenced command-line tools guide. The
initial question set preceded evaluator changes, but one question was reworded
after the prototype changed and before any retrieval or model probe. The final
run is therefore diagnostic, not promotion-quality evidence. The final source
hash, questions, and control targets are recorded in the
[holdout](evidence/m8/answer-validator-v6-holdout.json).

The candidate was designed to reject answers exposing source-wrapper metadata
or asserting numeric values absent from selected passages. It was evaluated on
the v6 diagnostic set twice with strict FTS, weighted RRF, and paired
output-validation. No answer triggered the validator. The gate failed; see the
[v6 results](M8_ANSWER_VALIDATOR_V6_RESULTS.md). Do not integrate the validator
or weighted RRF.

The user accepted the initial 12 targets, but one question was edited before any
probe, so the final run file did not match the accepted hash. The `gemma3:1b`
model ran locally through a temporary cloud-disabled loopback server, which was
stopped after both repeats. Results are diagnostic only; do not rerun this
exposed set.

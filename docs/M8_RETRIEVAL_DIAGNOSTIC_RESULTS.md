# M8 retrieval-stage diagnostic

The user approved all 12 source targets in the frozen
[diagnostic holdout](M8_RETRIEVAL_DIAGNOSTIC_HOLDOUT.md); review evidence is
in [the review record](evidence/m8/retrieval-stage-diagnostic-review.json).

On the eight answerable cases, strict FTS returned **0/8** supporting passages.
The schema rewrite returned **0/8**. Seven cases reached query generation but
produced no term list accepted by the runner's validator. SD04, whose wording
contains “not both,” was blocked by the conservative negation guard before a
rewrite call. All four unsupported controls were correctly blocked before
model calls.

The diagnostic runner did not preserve invalid model responses or exceptions,
so it cannot distinguish malformed model output from a request or parsing
failure. This run is inconclusive about the rewrite stage and was not used to
change production retrieval. The runner must capture private per-case errors
and sanitized term-validation reasons before another diagnostic; the next
attempt requires a separately frozen holdout. No source excerpts were sent to
the model, and no index, model, or runtime setting changed.

## Separate-source follow-up

A distinct, user-approved 12-case holdout uses the indexed FEMA supply-list
PDF; see the [v2 holdout](M8_RETRIEVAL_STAGE_V2_HOLDOUT.md) and
[results](M8_RETRIEVAL_STAGE_V2_RESULTS.md). Sanitized failure logging is now
covered by focused tests. The corrected diagnostic produced valid rewrite
terms for 8/8 answerable cases, but supported 0/8 passages; all four
unsupported controls remained blocked. This failed diagnostic candidate is
not blind acceptance evidence and does not close the M8 retrieval gate.

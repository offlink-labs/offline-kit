# M8 v11 failure follow-up

The accepted v11 evaluation failed and is exposed. Its answers and holdout are
retired from tuning. This note records general evaluation-code changes prompted
by the reviewed failure classes; it does not claim that the changes improve
answer quality.

## Evaluation-only implementation changes

- Quantity validation now compares number-and-unit pairs in the answer with
  pairs in the selected excerpts. It recognizes common English number words
  through ninety, including hyphenated tens, decimal numerals, and shared-unit
  ranges joined by `to`, `and`, or a dash. It excludes extracted-PDF `[page N]`
  labels and ordered-list markers from quantity checks.
  This prevents an unrelated page number from supporting a deadline and avoids
  rejecting digit/word equivalents such as `6 functions` and `six functions`.
- Weighted-RRF paragraph selection now requires each selected chunk to match
  at least two distinct query terms before expanding it to a full paragraph.
  Paragraph citations use a preceding extracted `[page N]` marker when one is
  available; otherwise they retain the chunk locator.
- The implementation is in `scripts/m8_answer_quality_idf_rrf.py`. Production
  retrieval, answer validation, model settings, and application configuration
  are unchanged.

## Limits and next evidence

The quantity guard is intentionally narrow: it checks numbers with an adjacent
shared unit, not whether the surrounding claim is semantically supported. Bare
quantities, unusual number words, and quantities whose units are separated by
prose may not be caught. A list's cardinality is not inferred from its items.
Page citations depend on the extracted text containing the documented `[page
N]` marker format. Requiring two query-term hits can also omit valid evidence
expressed with only one query term.

No test suite was run for this change. The later accepted v12 evaluation
exercised these evaluation-only changes on a fresh source and failed its gate:
weighted RRF answered 6/8 and 7/8 positives, but 0/4 controls in both repeats;
the validator rejected no answers. See the [v12 results](M8_ANSWER_QUALITY_V12_RESULTS.md).
Both v11 and v12 are exposed and must not be reused for tuning. Keep the
candidate out of production. Further evaluation requires changes based on
general failure classes and a new accepted holdout. The separate seven-day M1
trial remains pending on the target device.

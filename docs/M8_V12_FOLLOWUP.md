# M8 v12 failure follow-up

The accepted v12 answer-quality run failed and is exposed. Its holdout and
answers are retired from tuning; see the [v12 results](M8_ANSWER_QUALITY_V12_RESULTS.md).
This follow-up records a new evaluation-only candidate prompted by general
failure classes. It has not been run against a holdout and is not production
behavior.

## Candidate changes

- For a numeric question, the weighted-RRF paragraph selector now requires
  each inferred requested measure to have a supporting number in the same
  paragraph. This is intended to prevent an unrelated warning time from being
  selected as evidence for a requested distance, count, or depth.
- The paired output validator now checks numeric answers against the measures
  requested by the question as well as against the selected excerpts. A
  quantity attached to a different measure, or a missing requested numeric
  answer, is converted to a scoped refusal. A clear decline without a numeric
  claim is allowed through.
- If weighted RRF finds no eligible paragraph for a numeric question, it
  returns a scoped refusal without calling the model. Strict FTS remains the
  comparison baseline.

The candidate is in `scripts/m8_answer_quality_idf_rrf.py`. It is limited to
the M8 evaluation harness and does not change production retrieval, prompts,
validation, model settings, or application configuration. The question-to-
measure matching is heuristic and may misclassify compound or unusual units,
counts, and questions that imply a quantity without naming its measure. The
two-query-term evidence threshold can still omit relevant wording. These
limits require a fresh evaluation and human inspection before any promotion.

The v12 set must not be used to tune or select this candidate. A fresh 12-case
v13 holdout was frozen from a selected text snapshot of an official USGS page.
The isolated catalog and two reports were created before exact-hash acceptance;
they are pre-acceptance diagnostics, not authorized repeats. See the
[v13 results](M8_ANSWER_QUALITY_V13_RESULTS.md).
The original HTML could not be saved because the shell fetch failed TLS
verification and received HTTP 403. The local snapshot checksum is not the
original HTML checksum, and the evaluation will not validate HTML ingestion.
The v13 candidate failed with no source-supported weighted-RRF positives in
either diagnostic, although it refused all four unsupported numeric controls.
Strict FTS answered 2/8 positives. Both v12 and v13 are exposed and retired
from tuning. Any next answer-quality candidate needs a general failure
analysis and another fresh accepted holdout. The separate seven-day M1 trial
remains pending on the target device.

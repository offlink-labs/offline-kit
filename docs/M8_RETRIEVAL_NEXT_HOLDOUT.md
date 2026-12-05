# M8 retrieval reliability holdout — schema rewrite candidate

Frozen before any retrieval or model probe. The machine-readable set is
[`retrieval-next-holdout.json`](evidence/m8/retrieval-next-holdout.json),
SHA-256 `f09ffac528e9ccd542163b52350e23ad58dee4beac412fbd39c9a6507eeae3ad`.

The set contains eight paraphrased answerable questions and four unsupported
numeric/detail controls. The sole staged source, Python 3.13 pathlib HTML,
matches its recorded SHA-256. All eight expected anchors were checked against
the already indexed extracted text. Topics were screened against prior M8
question and result files; this set does not reuse the exposed enumerate, zip,
iterdir, suffix-replacement, parent-index, home-expansion, or earlier
answer-quality examples.

No retrieval probe, model call, or retrieval implementation edit informed
preparation. The user reviewed and accepted all 12 reference targets on
2026-11-15; see [review evidence](evidence/m8/retrieval-next-holdout-review.json).
The pass bar is at least 90% supporting context on answerable cases (which
requires 8/8 for this set), all four unsupported controls declined before
rewriting, and same-passage support from at least two meaningful original-query
anchors. No source text is sent to the query rewriter.

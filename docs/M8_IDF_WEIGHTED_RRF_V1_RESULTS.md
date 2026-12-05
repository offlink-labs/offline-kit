# M8 corpus-IDF-weighted BM25 RRF v1 results

Both deterministic repeats met the narrow retrieval gate: weighted RRF scored
**8/8** exact supports with zero control false supports. Strict FTS scored
0/8, and equal-weight tokenwise RRF scored 6/8 in both runs. Per-case weighted
decisions matched across repeats.

The holdout was assistant-reviewed at the user's prior request and covers only
a small set of Python documentation facts. The diagnostic generated no answers
and made no model or network calls. This is promising retrieval evidence, not
proof of answer quality or a basis for production integration. The fresh cross-document holdout also passed 8/8 in two repeats; see the
[v2 results](M8_IDF_WEIGHTED_RRF_V2_RESULTS.md). Keep the current retriever
unchanged until a fresh answer-quality review confirms grounded answers and
unsupported controls.

Raw per-case reports remain private in ignored runtime storage. Their hashes,
methods, and aggregate scores are in the
[machine-readable result record](evidence/m8/idf-weighted-rrf-v1-results.json).
See the [frozen holdout](M8_IDF_WEIGHTED_RRF_V1_HOLDOUT.md) and
[fixed protocol](M8_IDF_WEIGHTED_RRF_V1_PLAN.md).

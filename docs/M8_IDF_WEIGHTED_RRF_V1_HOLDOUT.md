# M8 corpus-IDF-weighted BM25 RRF v1 holdout

Frozen on 2026-11-15 before retrieval probes or candidate implementation. The
machine-readable set is [here](evidence/m8/idf-weighted-rrf-v1-holdout.json),
SHA-256 `afbd1d984da27c5f547237e1a3c03b81cd6600cd92f729b95f9da8daad3d3f1a`.

The set contains eight answerable facts from Python 3.12/3.13 documentation
and four unsupported controls. All eight targets were verified in their
source-hash-matched files and in 200-character chunks with at least two
meaningful terms from their original questions. The assistant reviewed the
references at the user's prior request; this is not independent human review.

The candidate and scoring method were fixed before the holdout was frozen.
See the [plan](M8_IDF_WEIGHTED_RRF_V1_PLAN.md), [source check](evidence/m8/idf-weighted-rrf-v1-source-check.json), and [review](evidence/m8/idf-weighted-rrf-v1-review.json). No retrieval, model, or network probes have run on this set.

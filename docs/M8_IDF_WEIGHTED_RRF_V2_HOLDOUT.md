# M8 IDF-weighted RRF v2 cross-document holdout

Frozen on 2026-11-15 before any probe on these cases. The machine-readable
holdout is [here](evidence/m8/idf-weighted-rrf-v2-holdout.json), SHA-256
`9182f82771b5db1936cb94ec839a241e85336ada8d1bfb999e0e1f3dba3d1e6e`.

The fresh set has eight positive facts from the first chapter of *Pride and
Prejudice* and the FEMA emergency-supply checklist, plus four unsupported
controls. Source hashes match the approved catalog; every target appears in a
200-character chunk with at least two meaningful original-query terms. The
positive target strings do not duplicate previously scored answerable anchors.

References were assistant-reviewed at the user's prior request. This is not
independent human review. No retrieval, model, or network probes have run on
this set. See the [source check](evidence/m8/idf-weighted-rrf-v2-source-check.json), [review](evidence/m8/idf-weighted-rrf-v2-review.json), and [fixed method](M8_IDF_WEIGHTED_RRF_V1_PLAN.md).

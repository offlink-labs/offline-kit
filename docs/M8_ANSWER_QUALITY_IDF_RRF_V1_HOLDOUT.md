# M8 weighted-RRF answer-quality v1 holdout

Frozen on 2026-11-15 before retrieval probes or model calls. The machine-readable
set is [here](evidence/m8/answer-quality-idf-rrf-v1-holdout.json), SHA-256
`9ffa0a49de74ef8a33650c852f40eddae2af397c04e97d9712beccd40795bc11`.

It contains eight answerable questions from stored *Pride and Prejudice*, Python
3.12 documentation, and the FEMA emergency-supply checklist, plus four
unsupported controls. Source hashes matched the catalog; each positive anchor
was found in its expected source and in a 200-character chunk with at least two
meaningful question terms. No positive anchor duplicates a previously scored
target.

The assistant reviewed the references at the user's prior request; this is not
independent human review. No retrieval, model, or network probe has run on this
set. See the [source check](evidence/m8/answer-quality-idf-rrf-v1-source-check.json), [review](evidence/m8/answer-quality-idf-rrf-v1-review.json), and [evaluation protocol](M8_ANSWER_QUALITY_IDF_RRF_V1_PLAN.md).

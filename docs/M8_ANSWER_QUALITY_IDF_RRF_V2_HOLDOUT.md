# M8 evidence-use and abstention v2 holdout

Frozen on 2026-11-15 before retrieval or model probes. The machine-readable set
is [here](evidence/m8/answer-quality-idf-rrf-v2-holdout.json), SHA-256
`3918cad162a077cd8e6b3738d84fbc2682a9986e880977ae04f64e9cd01d9cc6`.

It has eight positive facts from Python 3.12 pathlib, Python data structures,
and the FEMA Ready checklist, plus four unsupported controls. Stored source
hashes match the catalog; each positive anchor occurs in its expected source
and a 200-character chunk with at least two original-query terms. No positive
anchor repeats an earlier scored target.

The assistant reviewed source support; this is not independent human review.
The user accepted all 12 targets before the two comparison repeats. The
acceptance record is [here](evidence/m8/answer-quality-idf-rrf-v2-user-acceptance.json).
See the [source check](evidence/m8/answer-quality-idf-rrf-v2-source-check.json), [review](evidence/m8/answer-quality-idf-rrf-v2-review.json), [run protocol](M8_ANSWER_QUALITY_IDF_RRF_V2_PLAN.md), and [results](M8_ANSWER_QUALITY_IDF_RRF_V2_RESULTS.md).

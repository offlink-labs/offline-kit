# M8 answer-quality and synthesis v3 holdout

This holdout was frozen before the synthesis-prompt change or model evaluation.
It contains eight source-backed Python documentation claims and four controls
for unsupported limits or guarantees. The source versions and hashes match the
fixed M8 evaluation catalog.

- [Machine-readable cases](evidence/m8/answer-quality-idf-rrf-v3-holdout.json)
- [Source and anchor checks](evidence/m8/answer-quality-idf-rrf-v3-source-check.json)
- [Assistant reference review](evidence/m8/answer-quality-idf-rrf-v3-reference-review.json)
- SHA-256: `53ed3182cd2524894d1158be3ff9e4749c1e1031f52c40fb8fd2e7c8948558e3`

Positive anchors were checked as exact source substrings, each within a
200-character evaluator chunk with at least two question terms. No positive
anchor is reused from the exposed v1 or v2 answer-quality sets. Retrieval and
model probes before freeze: zero. The user accepted all 12 targets before the
two answer-quality repeats were run. See the [results](M8_ANSWER_QUALITY_IDF_RRF_V3_RESULTS.md).

## Fixed protocol

Compare strict FTS with the frozen IDF-weighted RRF candidate using the same
`gemma3:1b` model, retrieval parameters, context/output limits, and isolated
loopback endpoint `127.0.0.1:11435`. Run two repeats and review every answer,
claim, citation, and refusal. A pass requires at least 7/8 correct-and-cited
positive answers, 4/4 clear control declines, no material hallucinations, and
no regression on a positive answer supported by strict FTS. Raw outputs remain
in ignored runtime storage. This evaluates the targeted synthesis prompt only;
retrieval and model settings stay fixed, and no production retriever is
integrated by this experiment.

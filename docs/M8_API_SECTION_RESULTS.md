# M8 exact API-section retrieval experiment — 2026-11-15

## Decision

Rejected. On a fresh, user-reviewed 12-case holdout, the frozen generic
API-heading route returned exact reviewed anchors for **4/8** answerable cases
and the expected source for **7/8**. The gate was 8/8 exact anchors in the
bounded context. All four unsupported controls had related material in the
candidate context. Production FTS alone returned exact anchors for 2/8 answerable
cases and related material for 0/4 controls.

No answers were generated, so this experiment makes no claim about synthesis,
citations in generated answers, or refusal behavior. Do not tune against this
exposed holdout. Broad retrieval remains unresolved and M8 is not complete.

## Method and limits

The frozen disposable prototype used an exact indexed HTML API-heading lookup
for one explicit API symbol and otherwise fell back to the unchanged three-way
RRF candidate (shortlist-scoped OR-FTS, semantic passages, and strict production
FTS passages). It used the read-only catalog snapshot identified by SHA-256
`986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064`, with
2,150 passages and the staged `all-minilm:l6-v2` embedder. On the development
M5, embedding took 11.025 seconds. The selected context was capped at four
passages and 6,000 characters. The local Ollama listener bound to
`127.0.0.1:11435` and was confirmed stopped after evaluation. No downloads or
network access occurred.

The user accepted the references before scoring. The holdout, review, and
aggregate report bind the exact targets, candidate hash, catalog hash,
production file hashes, case-level retrieval results, and side-effect checks.
The candidate passed a synthetic exact-symbol check before scoring but failed
the real holdout. No production code, runtime configuration, default model, or
refusal path changed. This was a retrieval-only run on M5 and is not M1 evidence.

See the [frozen holdout](evidence/m8/api-section-retrieval-holdout.json),
[user review](evidence/m8/api-section-retrieval-holdout-review.json), and
[aggregate result](evidence/m8/api-section-retrieval-results.json).

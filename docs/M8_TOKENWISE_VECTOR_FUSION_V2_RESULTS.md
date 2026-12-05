# M8 tokenwise vector-fusion v2 results — 2026-11-16

## Outcome

The assistant source-reviewed the frozen [v2 holdout](M8_TOKENWISE_VECTOR_FUSION_V2_HOLDOUT.md)
at the user's prior request. The 200-character/40-overlap method completed
two identical retrieval-only runs.
The raw fused score was **7/8** in both runs; tokenwise BM25 was 7/8, vector-only
6/8, and strict FTS 0/8. A post-run audit found that target M8-VF2-04's exact
anchor chunk contains only one meaningful original-question term (`range`),
below the predeclared two-term minimum. It is not a valid scorable case under
this protocol. The other seven answerable cases all passed fusion (7/7
scorable cases). Fusion did not improve the lexical lane on those cases.

All four unsupported controls had related-source hits, but none was classified
as exact support. No answers were generated. Since the holdout contains one
unscorable answerable target, the candidate gate is **inconclusive**, not
passed or rejected. The set is now exposed and must not be reused to tune a
candidate or count as blind acceptance.

## Execution and limits

The `all-minilm:l6-v2` model was already staged on the SSD. Each run embedded
1,720 source chunks and 12 query vectors on an isolated Ollama 0.40.15 service
bound to `127.0.0.1:11435`, with cloud disabled. The service was stopped after
the second run; the existing port-11434 listener was left unchanged. No
download or production runtime/retrieval change occurred. Local source text was
sent to the approved on-device embedder; no answers were generated.

Private reports remain under the ignored runtime:

- `runtime/m8-evaluation-ncfs4ist/runtime/m8-tokenwise-vector-fusion-64ty_i_l/report.json`
- `runtime/m8-evaluation-ncfs4ist/runtime/m8-tokenwise-vector-fusion-239gnmky/report.json`

Aggregate outcomes and hashes are in
[machine-readable evidence](evidence/m8/tokenwise-vector-fusion-v2-results.json).
The source-only overlap issue is detailed in the
[post-run audit](evidence/m8/tokenwise-vector-fusion-v2-overlap-audit.json).

**Decision: inconclusive; do not integrate.** A fresh holdout needs a
predeclared per-case check that each expected anchor chunk contains at least
two original-question terms. M8's broad retrieval and target-M1 seven-day trial
gates remain open.

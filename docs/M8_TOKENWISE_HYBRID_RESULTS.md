# M8 per-token BM25 retrieval diagnostic

## Outcome

Per-token FTS5 BM25 rank fusion was evaluated twice on the reviewed
[12-case holdout](M8_TOKENWISE_HYBRID_HOLDOUT.md). The candidate returned
ranked passages on all 12 cases. Strict all-term FTS achieved **0/8** exact
supporting passages; per-token BM25 achieved **6/8** on each repeat. Both runs
missed M8-TW03 (the `_` wildcard) and M8-TW08 (identity comparison for
`True`, `False`, and `None`). The 8/8 gate was not met, so the candidate is
rejected and not integrated.

All four unsupported controls ranked a related source in the top four. None
passed the predeclared exact-reference support verifier. No answers were
generated; related-source ranking does not establish answerability or safe
refusal behavior.

The already-approved vector embedder was absent from the local model inventory,
so this run isolates the lexical lane. It does **not** measure vector fusion or
show a hybrid gain. No model was downloaded. The holdout is exposed and must
not be reused for tuning. Any further candidate requires a new independently
reviewed holdout.

Production retrieval, index, model settings, context limits, and refusal
behavior remain unchanged. The runs used an in-memory FTS5 chunk index and made
zero model or network calls. The private per-case reports remain under the
ignored runtime. See [aggregate evidence](evidence/m8/tokenwise-hybrid-results.json)
and the [fixed protocol](M8_TOKENWISE_HYBRID_PLAN.md).

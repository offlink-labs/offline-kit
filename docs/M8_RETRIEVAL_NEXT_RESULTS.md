# M8 schema-constrained retrieval experiment

## Outcome

The schema-constrained local query rewrite was evaluated against the frozen
[12-case holdout](M8_RETRIEVAL_NEXT_HOLDOUT.md). It retrieved **0/8** expected
supporting passages; strict FTS also retrieved **0/8**. All four unsupported
numeric/detail controls were blocked before a model call. The candidate failed
the preset 90% answerable-context gate and was not integrated.

The experiment made eight query-only calls to the already installed
`gemma3:1b` model through loopback Ollama. The model returned syntactically
valid JSON-schema-constrained terms for all eight queries, but none produced a
source and same-passage context satisfying the expected anchor and two original
query anchors. No answer generation was scored. The source set and local index
were unchanged; no model, download, or runtime-setting change occurred.

See [aggregate evidence](evidence/m8/retrieval-next-results.json) for the
frozen-set hash and outcomes. Human reference review of this assistant-authored
holdout is pending, so the experiment is diagnostic, not acceptance evidence.
Broad retrieval remains an open M8 gate.

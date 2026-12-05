# M8 Chat query-rewrite experiment

## Outcome

The existing `gemma3:1b` model was evaluated as a Chat-only query-term rewriter
against the frozen [12-case holdout](M8_QUERY_REWRITE_HOLDOUT.md). The candidate
retrieved **0/8** answerable cases with a supporting passage and at least two
original-query anchors in the same bounded context. The strict baseline also
retrieved **0/8**. All four unsupported numeric/detail controls were blocked
before any rewrite call. One answerable case containing “no action” was also
blocked by the conservative negation guard.

The candidate was discarded; production `scripts/ai.py` was restored to
SHA-256 `b43cfd9dae3eefe6a9efa7699f07f4d9b27db5a78d6281d8383195730b25be07`.
No index, model, source, runtime setting, or Search behavior changed. The
machine-readable aggregate is
[`query-rewrite-results.json`](evidence/m8/query-rewrite-results.json).

## Method and limits

The experiment made seven bounded query-rewrite calls and one separate
diagnostic call to the already-installed local model at `127.0.0.1:11434`.
Only synthetic questions were sent; no source excerpts were included. The
diagnostic showed the model could return nine terms, including an underscore
term, outside the strict output allowlist. The candidate rejected such output
and failed closed. No final answer generation was part of the scored run.

This result measures retrieval only, not answer correctness. The holdout is
assistant-authored and human reference review remains pending. The failed
candidate does not change the broad-retrieval M8 acceptance status.

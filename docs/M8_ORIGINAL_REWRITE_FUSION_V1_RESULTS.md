# M8 original-query plus rewrite-term fusion v1 — 2026-11-15

## Outcome

**Rejected; no production integration.** The user accepted all 12 targets before
the two local retrieval-only runs. The frozen holdout hash is
`9922f760a0214dba231aef621923e8ce20a60f474b3db7d483b4752d817a5418`.

| Retrieval lane | Run 1 | Run 2 |
| --- | ---: | ---: |
| Strict FTS | 1/8 | 1/8 |
| Original-query tokenwise BM25 RRF | 6/8 | 6/8 |
| Rewrite-only FTS | 0/8 | 1/8 |
| Original plus rewrite-term RRF | 6/8 | 6/8 |

The hybrid candidate matched the original-query lane and missed the same two
answerable cases in both runs: Mrs Bennet learning that Mr Bennet paid the
visit, and the identity returned by pathlib owner lookup. All eight answerable
questions produced valid rewrite terms in both runs. All four unsupported
controls were blocked before rewrite generation; there were no control false
supports. Only synthetic questions were sent to the local `gemma3:1b` model; no
source text was sent and no answers were generated.

Ollama 0.40.15 ran temporarily on `127.0.0.1:11435` with cloud disabled and was
stopped after the second run. The ordinary application port `11434` was not
used. The first incomplete attempt, made before the isolated service was
available, is not counted as a result. Raw per-case reports remain private in
the evaluation workspace; their hashes and aggregate results are recorded in
the [machine-readable evidence](evidence/m8/original-rewrite-fusion-v1-results.json)
and [run status](evidence/m8/original-rewrite-fusion-v1-run-status.json).

This candidate failed its 8/8 retrieval gate. Broad fresh-question retrieval
and the seven-day target-M1 trial remain open; this diagnostic did not assess
generated-answer correctness or M1 performance.

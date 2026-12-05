# M8 weighted-RRF answer-quality v1 results

The answer-quality gate failed. With strict FTS, 0/8 positive answers were
correct and cited, though all four controls were safely declined. With the
weighted-RRF candidate, 3/8 positive answers were correct and cited, and only
2/4 controls were appropriately declined. Weighted retrieval supplied an exact
supporting passage for 5/8 positives versus 1/8 for strict FTS, but the current
answer path often missed, contradicted, or failed to use that evidence.

Reviewed defects included a false claim that the source omitted Austen's age,
a wrong “No” for a question whose cited documentation said “True,” an incorrect
claim that the `mkdir` permission rule was absent, incomplete answers to the
publication interval and lambda syntax questions, and failure to decline an
exact-day request. Full per-case review is in the
[answer-review record](evidence/m8/answer-quality-idf-rrf-v1-answer-review.json).

The isolated, cloud-disabled Ollama server ran at `127.0.0.1:11435` and was
stopped after the evaluation. The existing listener on `11434` was left
untouched. Raw answers and excerpts remain in ignored local runtime storage;
the [aggregate result](evidence/m8/answer-quality-idf-rrf-v1-results.json)
records the report hash. No production code or configuration changed.

Do not integrate or tune against this exposed holdout. M8 remains open. The next
step is a separate fresh answer-quality holdout focused on evidence use and
abstention, before changing prompts, models, or retrieval.

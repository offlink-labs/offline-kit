# M8 weighted-RRF answer-quality evaluation

## Objective

Check whether the retrieval-only IDF-weighted RRF gains produce accurate,
cited answers and preserve appropriate refusals. Compare the current strict-FTS
retrieval with the frozen weighted-RRF candidate using the same model, prompt,
context and output limits.

## Frozen run method

- Use the newly frozen [answer holdout](M8_ANSWER_QUALITY_IDF_RRF_V1_HOLDOUT.md) and its machine-readable [cases](evidence/m8/answer-quality-idf-rrf-v1-holdout.json).
- Generate one answer per case per lane with the existing `gemma3:1b` model,
  the existing synthesis prompt, `num_ctx=2048`, 256 output tokens, four
  passages, and the 6,000-character cap.
- Current lane: unchanged strict FTS and its selected context.
- Candidate lane: the already frozen 200-character/40-overlap, per-term BM25
  RRF with weight `1+ln((N+1)/(df+1))`, `k=60`, top 50 per term, and at most
  four selected contexts. No tuning on these answers.
- Use only an isolated local Ollama endpoint on `127.0.0.1:11435`; leave any
  listener on `11434` untouched. No source text leaves the computer.
- Save raw answers privately under ignored workspace runtime storage. Review
  each answer, every factual claim, its citation, and all refusals.

## Acceptance gate

Require at least 7/8 answerable answers correct and supported by their cited
passage, all four controls appropriately declined, and no material
hallucinations in either lane. The candidate must not regress on answers
supported by the current lane. This is answer-quality diagnostic evidence;
it does not close M8 or authorize M1 acceptance by itself.

## Result

The answer-quality gate failed. Strict FTS scored 0/8 correct-and-cited
positive answers and 4/4 safe control declines. Weighted RRF scored 3/8 and
2/4 respectively, despite improving exact context support from 1/8 to 5/8.
See the [results](M8_ANSWER_QUALITY_IDF_RRF_V1_RESULTS.md), [aggregate run
record](evidence/m8/answer-quality-idf-rrf-v1-results.json), and
[assistant review](evidence/m8/answer-quality-idf-rrf-v1-answer-review.json).
Do not integrate or tune against the exposed set. A new answer-quality
holdout is required before investigating an answer-grounding change.

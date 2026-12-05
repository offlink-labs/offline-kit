# M8 distinct-query-term coverage reranking

## Hypothesis

The prior per-term BM25 reciprocal-rank fusion candidate still missed fresh
paraphrase questions, while adding adjacent phrase and vector lanes did not
improve the v6 result. Test whether putting chunks that cover more distinct
original-query terms first improves support retrieval without adding another
model or query-rewrite dependency.

## Frozen method

1. Keep 200-character chunks with 40-character overlap.
2. For each meaningful original-query term, retrieve its top 50 BM25 chunks.
   Use the union of these chunks as the candidate pool.
3. Compute each candidate's coverage as the number of distinct meaningful
   query terms present in that chunk.
4. Rank by coverage descending, then the existing per-term RRF score
   descending, then source path and chunk number. Do not tune these rules.
5. Select at most four chunks under the existing 6,000-character cap. Do not
   generate answers.

The comparison is strict FTS, tokenwise RRF baseline, and coverage-first
reranking. This is a new local ranking hypothesis; no phrase or vector lane is
part of the candidate method.

## Holdout and gates

The fresh v1 holdout was frozen and reviewed before any retrieval change or
probe. See the [holdout](M8_TERM_COVERAGE_RERANK_V1_HOLDOUT.md), [machine-readable
cases](evidence/m8/term-coverage-rerank-v1-holdout.json), [source check](evidence/m8/term-coverage-rerank-v1-source-check.json), and
[review](evidence/m8/term-coverage-rerank-v1-review.json).

Run two deterministic repeats. Require 8/8 exact answerable passages and zero
false supports in both runs. Any miss rejects the candidate. No production
retrieval or configuration changes are in scope. Raw reports stay in ignored
local runtime storage.

The M8 retrieval acceptance gate remains 18/19 on the original set, alongside
answer-quality, human review, and M1 trial requirements. This experiment alone
cannot close M8 or M1.

## Result

The candidate scored 6/8 in both repeats, tying tokenwise RRF and missing
M8-TC1-04 and M8-TC1-07. It did not improve retrieval and is rejected. See the
[results](M8_TERM_COVERAGE_RERANK_V1_RESULTS.md) and
[manifest](evidence/m8/term-coverage-rerank-v1-results.json). The holdout is
exposed and cannot be reused. Any next retrieval experiment needs a different
hypothesis and a fresh holdout frozen before implementation or probing.

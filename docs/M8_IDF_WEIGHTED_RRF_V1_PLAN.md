# M8 corpus-IDF-weighted per-term BM25 fusion

## Hypothesis

Equal-weight tokenwise BM25 RRF gives every query term's ranking the same
influence, even when a term appears in most chunks and carries little
information. Weighting each term list by smoothed corpus inverse document
frequency may give distinctive query terms more influence while retaining the
original terms and deterministic local retrieval.

## Frozen method

1. Use the approved catalog and 200-character chunks with 40-character
overlap. Build an in-memory FTS5 index.
2. For each unique meaningful original-query term, retrieve its top 50 BM25
chunks. No query rewriting, embeddings, model calls, or source text transfer.
3. Let `N` be the total chunk count and `df(t)` the number of chunks containing
term `t`. Set `w(t) = 1 + ln((N + 1) / (df(t) + 1))`. Score each candidate chunk
as the sum over term lists of `w(t) / (60 + rank_t)`. Break ties by canonical
source path and chunk number.
4. Compare strict FTS, unweighted tokenwise RRF, and weighted RRF. Select at
most four passages under the existing 6,000-character limit. Generate no
answers.

## Holdout and gate

The fresh holdout was source-checked and assistant-reviewed before candidate
implementation or retrieval probes. See the [holdout](M8_IDF_WEIGHTED_RRF_V1_HOLDOUT.md), [machine-readable cases](evidence/m8/idf-weighted-rrf-v1-holdout.json), [source check](evidence/m8/idf-weighted-rrf-v1-source-check.json), and [review](evidence/m8/idf-weighted-rrf-v1-review.json).

Run two deterministic repeats. Require 8/8 exact answerable support and zero
control false supports in both runs. Any miss rejects the candidate. Keep
production retrieval, catalog, configuration, and refusal behavior unchanged.
Store raw per-case reports only in ignored local runtime storage.

This diagnostic measures retrieval only. It cannot close M8 or the M1 trial.

## Result

The candidate scored 8/8 in each of two repeats with zero control false
supports, compared with 6/8 for equal-weight tokenwise RRF and 0/8 for strict
FTS. It is not integrated. See the [results](M8_IDF_WEIGHTED_RRF_V1_RESULTS.md)
and [aggregate evidence](evidence/m8/idf-weighted-rrf-v1-results.json). A fresh
independent broader holdout and answer-quality review are needed before any
production retrieval change.

## Fresh cross-document validation holdout

The v1 set has been exposed. A separate eight-positive, four-control
cross-document holdout was frozen and reviewed before any v2 probe. Apply the
same unchanged candidate and v1 gate. See the [v2 holdout](M8_IDF_WEIGHTED_RRF_V2_HOLDOUT.md), [machine-readable cases](evidence/m8/idf-weighted-rrf-v2-holdout.json), [source check](evidence/m8/idf-weighted-rrf-v2-source-check.json), and [review](evidence/m8/idf-weighted-rrf-v2-review.json).

The v2 cross-document holdout also passed 8/8 in two repeats with zero control
false supports. Equal-weight tokenwise RRF scored 7/8 on v2. See the
[v2 results](M8_IDF_WEIGHTED_RRF_V2_RESULTS.md) and
[aggregate evidence](evidence/m8/idf-weighted-rrf-v2-results.json). The weighted
candidate remains unintegrated pending a fresh answer-quality evaluation with
citation and unsupported-control review.

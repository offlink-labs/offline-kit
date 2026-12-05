# M8 tokenwise and adjacent phrase fusion

## Candidate

Evaluate an added lexical lane that retrieves quoted adjacent 2- and 3-word
phrases from the original query. Keep at most 16 windows with at least two
meaningful terms and retain the top 50 BM25 chunks per phrase. Fuse each
phrase ranking with the fixed tokenwise BM25 and local vector rankings using
RRF `k=60`. Chunking remains 200 characters with 40-character overlap; the
context cap remains 6,000 characters and the selected context is at most four
chunks. The model remains the approved local `all-minilm:l6-v2`.

The evaluation-only implementation is [the runner](../scripts/m8_tokenwise_phrase_fusion.py).
It does not generate answers or change production retrieval/configuration.

## Holdout and gate

The fresh cross-document v5 holdout was frozen before any retrieval or model
probe. Source hashes, exact references, query overlap, and phrase-window
coverage passed source-only checks. The case references and four unsupported
controls were reviewed by the assistant at the user's prior request. See the
[holdout](M8_TOKENWISE_PHRASE_FUSION_V5_HOLDOUT.md),
[source check](evidence/m8/tokenwise-phrase-fusion-v5-source-check.json), and
[review](evidence/m8/tokenwise-phrase-fusion-v5-review.json).

Run two repeats. Require 8/8 exact supports on answerable cases and zero
unsupported details classified as supported in each run. Any miss rejects the
candidate. Keep the evaluation server isolated on 127.0.0.1:11435, with cloud
disabled, and leave the existing 11434 listener untouched. Raw passage reports
remain in ignored local runtime storage.

This is development-machine retrieval evidence only. It does not establish
generated-answer correctness or close the M1 trial. A failed candidate is
rejected, not tuned against this exposed holdout.

## Result

Both runs passed the narrow v5 gate at 8/8 fused supports and zero false
supports. Tokenwise BM25 and phrase-only lanes also independently scored 8/8,
so this holdout did not demonstrate incremental benefit from phrase fusion.
Do not integrate the phrase lane based on this result. See the
[results](M8_TOKENWISE_PHRASE_FUSION_V5_RESULTS.md) and
[manifest](evidence/m8/tokenwise-phrase-fusion-v5-results.json).

The next phrase-transfer check used a fresh v6 holdout whose answer-anchor
chunks contained no phrase window from their question. The unchanged candidate
scored 6/8 in both runs; tokenwise BM25 also scored 6/8, while phrase-only
scored 0/8. This rejects phrase fusion as a broad paraphrase fix. See the
[v6 holdout](M8_TOKENWISE_PHRASE_TRANSFER_V6_HOLDOUT.md),
[results](M8_TOKENWISE_PHRASE_TRANSFER_V6_RESULTS.md), and
[manifest](evidence/m8/tokenwise-phrase-transfer-v6-results.json). The next
experiment needs a different retrieval hypothesis and another fresh holdout;
neither v5 nor v6 may be reused for tuning.

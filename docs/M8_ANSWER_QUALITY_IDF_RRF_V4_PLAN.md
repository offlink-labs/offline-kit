# M8 answer-quality context-selection v4

The v3 review found that 200-character candidate chunks can be returned as
standalone evidence, leaving split statements, partial examples, and clipped
answers. This candidate keeps weighted-RRF ranking fixed and expands a located
ranked hit to the complete paragraph in its source before synthesis. Unlocated
fragments are omitted. Strict FTS, model, prompt, and generation limits remain
the baseline settings.

The [v4 holdout](M8_ANSWER_QUALITY_IDF_RRF_V4_HOLDOUT.md) was source-checked and
frozen before the candidate selector changed or any retrieval/model probes ran.
Two repeats are planned at the cloud-disabled local endpoint. Every response,
citation, and control will be reviewed against the frozen claim targets.

## Result

The two-repeat gate failed. Weighted RRF scored 2/8 positives and 1/4 controls
in repeat 1, then 3/8 positives and 2/4 controls in repeat 2. Strict FTS scored
1/8 positives and safely declined all four controls. Reject the candidate.

The experimental selector's approximate `chunk_number * 160` source offset and
LF-only paragraph delimiter mapped some hits to unrelated passages. CRLF text
expanded to an entire book passage and yielded a Jane Austen quotation for a
Python timing question. The candidate was evaluation-only; production retrieval
remains unchanged. Do not tune on this exposed holdout. See the [results](M8_ANSWER_QUALITY_IDF_RRF_V4_RESULTS.md)
and [answer review](evidence/m8/answer-quality-idf-rrf-v4-answer-review.json).

# M8 answer-quality context-selection v5

The v4 candidate was retired after its approximate `chunk_number * 160` source
offset and LF-only paragraph delimiter selected unrelated paragraphs. V5
keeps weighted-RRF ranking fixed while carrying exact character spans from the
existing chunker and expanding ranked hits to complete LF- or CRLF-delimited
paragraphs. The evaluator verifies that its offset-aware chunk text is byte for
byte identical to the existing chunker output before continuing.

The [v5 holdout](M8_ANSWER_QUALITY_IDF_RRF_V5_HOLDOUT.md) was source-checked and
frozen before changing this candidate selector or running retrieval/model
probes. Strict FTS remains the baseline; the model, synthesis prompt, retrieval
ranking, and generation settings stay fixed. Run two repeats and review every
answer, source context, and citation.

## Result

The offset-aware chunker passed its equivalence guard and the CRLF-aware
paragraph splitter returned bounded front-matter passages. The answer gate
still failed: weighted RRF scored 3/8 positives and 2/4 controls, then 5/8 and
2/4 in the second repeat. Strict FTS scored 0/8 positives and 4/4 safe control
refusals. Keep the candidate out of production. See the [results](M8_ANSWER_QUALITY_IDF_RRF_V5_RESULTS.md)
and [answer review](evidence/m8/answer-quality-idf-rrf-v5-answer-review.json).

The run used separate port 11436 because port 11435 was owned by another
worktree's service. No process in that worktree was changed. The host was an
Apple M5, not the target M1.

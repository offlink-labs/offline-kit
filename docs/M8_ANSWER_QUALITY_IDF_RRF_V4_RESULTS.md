# M8 answer-quality context-selection v4 results

The paragraph-expanded context candidate failed in both repeats. A later audit
found the questions had appeared in an earlier retrieval-only holdout, though
that earlier run generated no answers; v4 was not a fully fresh retrieval set. Weighted RRF
scored **2/8** positives and **1/4** controls in repeat 1, then **3/8** positives
and **2/4** controls in repeat 2. Strict FTS scored **1/8** positives and safely
retrieval-refused all **4/4** controls in both repeats. The candidate missed
both answer-quality gates and is rejected.

Review found two defects in the experimental selector: it approximated source
offsets from chunk number despite variable chunk boundaries, and it searched
only for LF blank-line boundaries. On CRLF book text, it expanded an unrelated
hit to a large chapter and produced a *Pride and Prejudice* quotation in answer
to a Python timing question. The candidate also gave an unsupported nesting
limit of four. Context expansion did not make answer generation reliable even
when the relevant paragraph appeared in the context.

The selector lived only in the evaluation harness; no production retrieval or
answer code changed. See the [frozen v4 holdout](M8_ANSWER_QUALITY_IDF_RRF_V4_HOLDOUT.md),
[source check](evidence/m8/answer-quality-idf-rrf-v4-source-check.json),
[answer review](evidence/m8/answer-quality-idf-rrf-v4-answer-review.json), and
private raw reports referenced by the review. This ran on an Apple M5, not the
target M1, and assistant review is not independent human review.

Do not tune against this now-exposed holdout. A future candidate would need
source offsets recorded during chunking and newline-normalized paragraph
boundaries, followed by a fresh holdout before any evaluation. Weighted RRF
remains unintegrated and M8 answer quality remains open.

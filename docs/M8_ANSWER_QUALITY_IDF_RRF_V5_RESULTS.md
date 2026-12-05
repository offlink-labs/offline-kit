# M8 answer-quality context-selection v5 results

The exact-offset, CRLF-aware candidate fixed the two v4 selector defects: the
chunk text matched the existing chunker across the catalog, and selected book
front-matter passages stayed paragraph-sized. Answer quality still failed the
gate. Weighted RRF scored **3/8** positives and **2/4** controls in repeat 1,
then **5/8** positives and **2/4** controls in repeat 2. Strict FTS retrieved no
positive anchors and safely declined all **4/4** controls in both repeats.

The model answered two questions with neighboring facts instead of the
requested fact, exposed a raw chunk locator in one answer, altered a dedication
quote, invented a 68-page count in both repeats, and returned two unsupported
print quantities. Complete paragraphs alone did not prevent synthesis errors
or unsupported answers.

The candidate remains evaluation-only. No production retrieval or answer code
changed. See the [frozen holdout](M8_ANSWER_QUALITY_IDF_RRF_V5_HOLDOUT.md),
[source check](evidence/m8/answer-quality-idf-rrf-v5-source-check.json),
[answer review](evidence/m8/answer-quality-idf-rrf-v5-answer-review.json), and
private raw reports referenced there. Port 11436 was used because 11435 was
occupied by a service in another worktree; that service was left untouched.
The run was on an Apple M5 and does not validate target M1 performance.

Do not tune against v5. The next experiment should test an answer-output
validator that rejects unsupported numeric claims and source-wrapper leakage,
using another holdout frozen before the validator changes.

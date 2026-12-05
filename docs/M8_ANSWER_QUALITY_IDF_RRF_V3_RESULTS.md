# M8 answer-quality and synthesis v3 results

The targeted synthesis-prompt candidate failed the fresh v3 gate in both
repeats. Weighted RRF achieved **4/8** correct-and-cited positive answers and
**2/4** clear control declines each time, below the required 7/8 and 4/4.
Strict FTS answered **0/8** positive cases; its control scores were 3/4 and
2/4. Neither lane passed.

The prompt clarification did not prevent the main failure patterns: the model
used an example value (`20`) as an unsupported maximum, invented an ordering
claim, emitted a raw `SOURCE:` wrapper, and gave malformed, incomplete, or
incorrect positive answers. The candidate was rejected and the production
prompt was restored unchanged. Weighted RRF remains unintegrated.

See the [frozen holdout](M8_ANSWER_QUALITY_IDF_RRF_V3_HOLDOUT.md), [source
check](evidence/m8/answer-quality-idf-rrf-v3-source-check.json), [manual answer
review](evidence/m8/answer-quality-idf-rrf-v3-answer-review.json), and private
raw reports referenced from the review. The reports are in ignored runtime
storage and are not committed. The local Ollama log identified the evaluation
host as an Apple M5, so these results do not establish performance on the
target M1.

The set's strict-FTS lane retrieved none of its eight positive anchors, so it
did not provide a meaningful positive no-regression comparison. These results
reject the prompt candidate and do not justify integrating or further tuning
weighted RRF on this exposed set.

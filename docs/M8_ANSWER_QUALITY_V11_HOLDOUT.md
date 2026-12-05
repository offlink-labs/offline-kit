# M8 answer-quality v11 holdout

Frozen on 2026-11-18 before evaluation catalog creation, evaluator changes,
retrieval, or model probes. The source is NIST CSWP 29, *The NIST Cybersecurity
Framework (CSF) 2.0*, published February 26, 2024. See the [source
provenance](evidence/m8/nist-csf2-source-provenance.json), [machine-readable
holdout](evidence/m8/answer-quality-v11-holdout.json), [source and novelty
check](evidence/m8/answer-quality-v11-source-check.json), and [reference
review](evidence/m8/answer-quality-v11-reference-review.json).

- SHA-256: `6893bfb57767d813d3b75968ab120f678a04fbf0f3ef531c253d0e49cc01103c`
- Eight supported claims and four unsupported numeric-detail controls.
- Checked against 34 prior holdout files containing 385 cases; no duplicate source ID, case ID, or exact question was found.
- NIST's policy requests attribution and notes that some NIST publications may include third-party works. This copy is retained only for local evaluation; the source PDF and extracted text are ignored by Git.
- The 1,518,858-byte PDF is above the product indexer's 512,000-byte per-file limit. To prepare source passages, pypdf 7.1.0 extracted 32/32 pages in layout mode to a private, whitespace-normalized text derivative. Any evaluation will use that derivative and will not validate normal PDF ingestion.

The targets ask only what this 2024 publication states; they do not establish current regulatory obligations or implementation requirements. The user accepted all 12 targets and authorized exactly two local strict-FTS vs IDF-weighted-RRF comparisons with paired output validation. See the [acceptance record](evidence/m8/answer-quality-v11-user-acceptance.json). The two repeats are complete and the candidate failed; the exposed holdout must not be reused for tuning. See the [results](M8_ANSWER_QUALITY_V11_RESULTS.md) and [manual review](evidence/m8/answer-quality-v11-answer-review.json).

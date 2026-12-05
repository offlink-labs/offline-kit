# M8 answer-quality v22 plan

Status: complete under exact-hash acceptance and exactly two authorized local
repeats. The candidate failed the positive and scope gates, is rejected for
integration, and its exposed holdout is retired from tuning.

## Candidate changes

The candidate adds two narrow evaluation-only protections based on v20's
failure classes:

1. Parse unit phrases within the `how many ...` target phrase so a referenced
   input unit is not also treated as a requested output unit.
2. If a generated answer is rejected for a numeric mismatch, use a source value
   only when the selected passages contain exactly one value in the requested
   unit. If the weighted-RRF answer remains rejected and strict FTS has an
   answer that passes the same validator, retain the validated strict-FTS
   answer as a fallback.

The candidate logic was frozen at SHA-256
`b510b4706b9778ad2ccbc352bb36aa187fdaefbcc9a353a6f0530c4be0fb414b`. These
changes are isolated to the M8 evaluator; they do not change production
retrieval, prompts, models, or runtime settings.

## Source and holdout

The source is the USGS Water Science School [Facts About Water](https://www.usgs.gov/water-science-school/science/facts-about-water), dated August 24, 2026. The user approved capture of up to 20 KB of selected text. The resulting 2,690-byte browser-rendered text snapshot has SHA-256
`15067a88c95ec4535c48ba338bbc5240b93ef7ad76979b8a808b2c96905e9372`. Its
provenance records the USGS attribution policy, capture method and exclusions.
The 12-case holdout SHA-256 is
`950a0b8479b125d42d65d9df170b8ec46afa54c164da541f87fc584b44f80332`.
It has 8 source-backed positives and 4 unsupported numeric controls, including
unit-conversion and comma-delimited section-scope questions. All positive
anchors pass the source and two-query-term chunk checks; no normalized question
duplicates were found among 587 prior M8 JSON question records. See the
[frozen targets](M8_ANSWER_QUALITY_V22_HOLDOUT.md), [snapshot](evidence/m8/water-facts-v22.txt), [provenance](evidence/m8/water-facts-v22-provenance.json), and [audit](evidence/m8/answer-quality-v22-source-check.json).

## Results and decision

Exactly two repeats ran from the accepted one-source catalog on cloud-disabled
loopback Ollama. Weighted RRF scored 2/8 correct supported positives in each
repeat and 4/4 clear control declines. Strict FTS retrieved no positive
answers, so there was no observed per-case regression, but the 7/8 positive
gate failed. The four comma-scoped targets produced 0/4 correct answers in
both repeats. Neither unit repair nor strict-FTS fallback was exercised. See
[v22 results](M8_ANSWER_QUALITY_V22_RESULTS.md), [machine-readable results](evidence/m8/answer-quality-v22-results.json), and [case-level review](evidence/m8/answer-quality-v22-answer-review.json).

**Decision:** reject v22 for integration and retire its exposed holdout from
tuning. The new repair and fallback logic remain unvalidated by this set;
production behavior is unchanged. The separate seven-day target-M1 trial
remains open and cannot be satisfied by an M5 evaluation.

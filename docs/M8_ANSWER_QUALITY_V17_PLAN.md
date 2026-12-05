# M8 answer-quality v17 plan

Status: completed after exact-hash acceptance and exactly two authorized local
repeats; candidate failed the positive-answer gate and remains evaluation-only.

## Why v17

V16 showed that a matching entity, number, and unit can still answer the wrong
relation. Its validator accepted a temperature trigger as a ceiling and an
advance-notice value as a persistence duration. V17 adds an evaluation-only
relation-profile gate. It requires an explicit relation between the named
quantity and its measurement reference to appear in the same selected sentence
and repeats that check before accepting a generated numeric answer.

The relation profiles are narrow and explicit: storm surge relative to tide,
storm surge's datum status, storm tide combination and datum, inundation's
ground reference, the MHHW/inundation threshold relation, and NHC forecast
wording. They do not claim to solve arbitrary natural-language inference.

## Frozen candidate and source

- [Holdout](M8_ANSWER_QUALITY_V17_HOLDOUT.md), SHA-256
  `cf78f5907f46910544be4683962db6633b49125c20edba4e8afbda7f53d9eddc`.
- 8 supported positives and 4 unsupported relation/quantity controls.
- NOAA/NWS browser-rendered text snapshot SHA-256
  `7b88dfa582d07d0ff372b6ae7f867152c4bc0eb17ddc52240b087fde1d4d5a7c`
  (1,408 bytes). The original PDF bytes were not downloaded or hashed.
- [Source provenance](evidence/m8/noaa-storm-surge-relations-v17-provenance.json)
  and [source/novelty check](evidence/m8/answer-quality-v17-source-check.json).
- Candidate logic SHA-256 before adding the holdout's own hash to its frozen
  allowlist: `6c190eb7a63547d1947b530778057f30ff48fff1e671da8c988d2897c52b9d05`.
  Current evaluator SHA-256 after that mechanical insertion:
  `33fd234be257a8631425503ffca70997c1fa8468db4ff80f751280006f0a4219`.

## Review gate and procedure

The exact holdout hash was accepted before an isolated catalog was created or
retrieval/model probing began. Execution:

1. Record acceptance and verify it predates the one-source catalog.
2. Build the catalog in a fresh ignored runtime workspace; verify the source
   and catalog hashes, then make only the mechanical catalog allowlist change.
3. Run exactly two paired strict-FTS versus weighted-RRF local repeats with
   paired answer validation. Each invocation consumes one shared volume-level
   ledger slot before retrieval; a failed invocation consumes its slot.
4. Review relation correctness, source support, citations, and declines. Raw
   reports remain private; sanitized outcomes are published below and in the
   [results](M8_ANSWER_QUALITY_V17_RESULTS.md).
5. The temporary cloud-disabled local model service was stopped. The normal
   application service on port 11434 remained untouched.

The candidate failed. In both repeats, weighted RRF answered 4/8 supported
questions; manual review found 3/8 semantically correct answers. It correctly
declined all 4 unsupported controls. Strict FTS answered 1/8 supported cases
and declined the rest. The gate required at least 7/8 correct supported answers
and 4/4 clear control declines in each repeat. The repeated 3/8 correct score
fails the positive-answer gate. Do not integrate or tune against this exposed
holdout. See the [results](M8_ANSWER_QUALITY_V17_RESULTS.md),
[machine-readable results](evidence/m8/answer-quality-v17-results.json), and
[manual answer review](evidence/m8/answer-quality-v17-answer-review.json).

The candidate's remaining issues are retrieval false refusals on AQ17-04,
AQ17-05, AQ17-06, and AQ17-08, plus a relation/negation error on AQ17-02 that
the output validator accepted. In particular, the numeric-detail guard
misclassified “height” reference questions as requests for a numeric value.
The four unsupported numeric controls were all declined.

The source is a historical NOAA/NWS PDF represented by browser-rendered
selected text. No PDF/HTML ingestion is tested, and this snapshot is not current
operational guidance. The separate seven-day target-M1 trial remains pending.

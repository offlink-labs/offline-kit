# M8 evidence-use and abstention follow-up

The first answer-quality comparison showed that better retrieval alone did not
ensure grounded answers. This follow-up freezes a separate set before probing,
with source-backed facts and controls that test whether the unchanged model
uses visible evidence and declines unsupported details.

## Fixed comparison

Use the existing `gemma3:1b` answer prompt and limits without edits. Compare
strict FTS with the existing frozen IDF-weighted RRF candidate. Run two repeats
on the [v2 holdout](M8_ANSWER_QUALITY_IDF_RRF_V2_HOLDOUT.md), using the same
context/output limits and isolated cloud-disabled local endpoint at
`127.0.0.1:11435`. Do not use or stop `11434`. Raw answers remain private in
ignored runtime storage.

## Gate

Each repeat must achieve at least 7/8 accurate, relevantly cited positives and
4/4 clear control declines, with no material hallucinations. The candidate may
not regress on positive answers supported by strict FTS. Review every answer,
claim, citation, and refusal. This is diagnostic evidence; no production
retrieval, prompt, model, or configuration changes are authorized by this
protocol.

The holdout was source-checked and assistant-reviewed before probes. See the
[machine-readable cases](evidence/m8/answer-quality-idf-rrf-v2-holdout.json), [source check](evidence/m8/answer-quality-idf-rrf-v2-source-check.json), and [review](evidence/m8/answer-quality-idf-rrf-v2-review.json).

## Result

Weighted RRF reached 7/8 correct positive answers in both repeats, but only
2/4 controls were appropriately declined and it regressed on the supported
`Path.read_text` case. Strict FTS scored 1/8 positives and safely declined 4/4
controls. The weighted candidate is not integrated. See the [results](M8_ANSWER_QUALITY_IDF_RRF_V2_RESULTS.md), [aggregate run record](evidence/m8/answer-quality-idf-rrf-v2-results.json), and [assistant review](evidence/m8/answer-quality-idf-rrf-v2-answer-review.json).

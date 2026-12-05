# M8 answer-quality v23 plan

Status: complete. The accepted holdout was evaluated in exactly two authorized
local repeats. The candidate failed and is rejected for integration; the
exposed holdout is retired from tuning. See [results](M8_ANSWER_QUALITY_V23_RESULTS.md).

## Candidate and source

The candidate is the existing evaluation-only v22 logic, frozen at `b510b4706b9778ad2ccbc352bb36aa187fdaefbcc9a353a6f0530c4be0fb414b`. It includes requested-unit validation/repair and validated strict-FTS fallback. V22 failed on its exposed source. This fresh fixture checks retrieval and source-grounded answer/refusal behavior; a pass would not promote the candidate or validate unit repair, which this source does not directly exercise.

The source is the official USGS FAQ [“How Do Volcanoes Erupt?”](https://www.usgs.gov/faqs/how-do-volcanoes-erupt). The selected text is 1648 bytes; media and related-page text were excluded. See [provenance](evidence/m8/usgs-volcano-eruptions-v23-provenance.json).

## Holdout and gates

Holdout SHA-256: `285b7458954067bba6516410f39b053495c351e83360f47fae1efb14821046f5`. It has eight supported positives and four unsupported numeric controls. Static checks confirm each positive anchor is present in a candidate-sized chunk with at least two query terms and no normalized duplicate among 599 earlier M8 questions. See [holdout](M8_ANSWER_QUALITY_V23_HOLDOUT.md), [machine cases](evidence/m8/answer-quality-v23-holdout.json), and [audit](evidence/m8/answer-quality-v23-source-check.json).

The user accepted the exact hash and authorized exactly two repeats; see the
[acceptance](evidence/m8/answer-quality-v23-user-acceptance.json). The
one-source catalog passed source/hash preflight and the two attempts completed.
Weighted RRF scored 6/8 correct supported positives in each repeat, below the
7/8 gate, while declining all four unsupported controls and showing no
per-case regression against strict FTS. It gave one wrong-relation answer that
the validator did not catch. The candidate failed and remains unintegrated;
see the [results](M8_ANSWER_QUALITY_V23_RESULTS.md) and [manual review](evidence/m8/answer-quality-v23-answer-review.json).

The separate seven-day target-M1 trial remains open.

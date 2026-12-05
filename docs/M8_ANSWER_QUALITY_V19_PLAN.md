# M8 answer-quality v19 plan

Status: completed after exact-hash acceptance and exactly two authorized
repeats. The v19 candidate failed the positive gate and is rejected for
integration; the holdout is retired from tuning. See the [results](M8_ANSWER_QUALITY_V19_RESULTS.md).

## Candidate changes

V18 falsely treated the qualitative wording “at what depth” as a request for a
numeric measurement. The evaluation-only extent classifier now requires an
explicit quantity cue such as “how deep,” “exact depth,” or “measured depth.”
A bare “what depth” or “at what depth” question no longer triggers the generic
length-unit requirement. Explicit units and count nouns still identify numeric
requests. This change is confined to the M8 evaluator; production retrieval,
answer validation, prompts, model, and configuration are unchanged.

For the new source, the evaluation-only validator adds one narrow relation
profile: a question about a permanent dark side requires the answer to preserve
NASA's explicit “no permanent dark side” relation. This does not claim to solve
open-domain negation or semantic entailment.

The fresh source is NASA's official [Top Moon Questions](https://science.nasa.gov/moon/top-moon-questions/)
page. The approved capture is 3,293 bytes, SHA-256
`068083dda6c49b4f3ebe5a2afd0f019537a73e2abc9b29e954f51acdee96a353`.
NASA states that there is no permanent dark side of the Moon and that the far
side receives as much sunlight as the near side. The selected-text capture
excludes images, video, captions, and third-party media; NASA is credited. NASA
last updated the page February 12, 2026. The original HTML was not downloaded
or hashed.

The frozen 12-case holdout SHA-256 is
`e9822da6f772e5b4c7edbac1e1ad95b5796e489910b63ff92dd438938c7e1782`.
It contains 8 supported positive targets and 4 unsupported numerical controls.
All 8 positive anchors are present in the capture and each has at least two
distinct query terms; the 551 prior M8 question strings scanned had no exact
or normalized duplicate. The exact source URL was absent from prior M8
evidence. See the [frozen targets](M8_ANSWER_QUALITY_V19_HOLDOUT.md),
[machine-readable holdout](evidence/m8/answer-quality-v19-holdout.json),
[source snapshot](evidence/m8/moon-top-questions-v19.txt),
[provenance](evidence/m8/moon-top-questions-v19-provenance.json), and
[source/novelty audit](evidence/m8/answer-quality-v19-source-check.json).

## Required gates

1. Bounded source capture, provenance, novelty audit and holdout freeze are
   complete. The user accepted the exact holdout hash and authorized two
   repeats. The acceptance and catalog evidence are recorded in
   [machine-readable results](evidence/m8/answer-quality-v19-results.json).
2. The two local repeats completed; both shared attempt slots are consumed.
   Manual review scored weighted RRF 6/8 correct supported positives in each
   repeat and clear declines for all four controls. It failed the 7/8 gate and
   regressed on a positive strict-FTS case. Do not rerun or tune on v19.
3. Any further answer-quality candidate needs a fresh, source-checked holdout,
   exact-hash acceptance, and its own bounded attempt authorization. The
   seven-day M1 trial remains separate.

## Limits

NASA's public media guidance distinguishes NASA content from third-party
credited material. This evaluation is about the captured textual statements,
not a full-page HTML-ingestion test, lunar mission data, or current scientific
updates. The seven-day M1 trial remains a separate open M8 gate and cannot be
measured from the current M5 host.

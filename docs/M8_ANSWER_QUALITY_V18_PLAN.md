# M8 answer-quality v18 plan

Status: completed after exact-hash acceptance and exactly two authorized
local repeats. The candidate failed the positive-answer gate and remains
evaluation-only.

## Candidate changes

V17 exposed two narrow failures in the evaluation-only selector and validator:

1. A dimension word such as “height” alone was treated as a request for a
   numeric value. Generic length detection now requires explicit extent wording
   such as “how high,” “exact height,” or “measured depth.” Explicit units and
   count nouns still identify numeric questions.
2. The output validator checked that a selected passage contained a requested
   relation but did not ensure that the answer preserved its negative
   polarity. For the explicit storm-surge datum profile, answers that describe
   the source as silent are now rejected; an answer must state the negative
   relation or directly answer “no.”

The narrow negative-relation checks cover groundwater versus underground
rivers and the statement that not all confined aquifers produce artesian
water. They do not claim to solve open-domain semantic entailment. These
changes are limited to the M8 answer-quality evaluator. No production
retrieval, prompt, model, or configuration was changed. The exposed v17
holdout is retired from tuning.

## Fresh holdout preparation

The approved source is the USGS Water Science School article [Groundwater Flow
and the Water Cycle](https://www.usgs.gov/water-science-school/science/groundwater-flow-and-water-cycle).
The 2,599-byte selected-text snapshot has SHA-256
`ca9e6de8cd3f5d430428fce71e2abfd0ee0a3d1cae5b579cfc5fa72fbe059ed8`. USGS
reuse guidance supports public-domain use of USGS-authored text in the United
States with attribution; third-party images and media were excluded. The
original HTML was not downloaded or hashed.

The frozen 12-case holdout is SHA-256
`11fdb4f1bd0d7eb325b01e72eeae7e2031fdc373c2860a5afcbd7e04bc3015b4`; it has
8 supported positives and 4 unsupported numeric controls. Source and target
checks found every positive anchor in the snapshot, at least four query terms
in each anchor, no exact or normalized duplicate question in the scanned M8
JSON evidence, and no earlier use of this exact article URL. The USGS agency
has appeared in earlier M8 source work; this exact article and target content
are new to the answer-quality holdouts.

The set tests whether a question about depth can request an explanation without
an invented number, whether an answer preserves explicit “not” relations, and
whether numeric controls receive clear declines. See the [holdout targets](M8_ANSWER_QUALITY_V18_HOLDOUT.md),
[machine-readable holdout](evidence/m8/answer-quality-v18-holdout.json),
[source snapshot](evidence/m8/usgs-groundwater-relations-v18.txt),
[provenance](evidence/m8/usgs-groundwater-relations-v18-provenance.json), and
[source/novelty audit](evidence/m8/answer-quality-v18-source-check.json).

The exact holdout hash was accepted before catalog creation and probing. The
two authorized repeats completed; raw reports remain private. See the
[results](M8_ANSWER_QUALITY_V18_RESULTS.md),
[machine-readable results](evidence/m8/answer-quality-v18-results.json), and
[manual answer review](evidence/m8/answer-quality-v18-answer-review.json).

The candidate declined the four numeric controls in both repeats and
preserved the two tested negative relations. It still falsely refuses the
qualitative depth question in both repeats, and the answer to the movement
question was incomplete in repeat 2. Manual scores were 7/8 and 6/8; the
7/8-per-repeat gate failed. Do not integrate or tune against this exposed
holdout. A fresh holdout is required for further evaluation.

## Remaining M8 work

The seven-day real-use trial is still pending on the target MacBook Air M1.
This checkout is running on an M5 and cannot produce target-device evidence.
The instructions and recorder are in [M8_TRIAL.md](M8_TRIAL.md); a trial day
requires the M1, the disconnected operating context, normal UI use, and
operator-recorded functional checks.

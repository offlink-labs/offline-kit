# M8 v13 failure analysis

## Decision

The v13 IDF-weighted RRF candidate failed and remains unintegrated. Its exposed
holdout is retired. Two diagnostics scored weighted RRF at 0/8 supported
positives; strict FTS scored 2/8. Weighted RRF declined all four numeric
controls, but its answers and retrieval did not meet the positive gate. See the
[v13 results](M8_ANSWER_QUALITY_V13_RESULTS.md) and
[case review](evidence/m8/answer-quality-v13-answer-review.json).

## Failure classes

1. **Evidence selection and answerability:** the weighted lane failed to select
   answer-bearing context for multiple supported questions. Numeric measure
   filtering also refused some positive cases. Retrieval refusal does not
   establish that the source lacks the answer.
2. **Incomplete or incorrect synthesis:** generated answers omitted requested
   example values, returned unrelated scale text, and contradicted the source
   on which magnitude scale is more accurate.
3. **Unsupported attribution:** both repeats supplied a wrong historical name
   and year. The paired validator did not catch the year because a plain “when?”
   question did not create a year measure group.
4. **Narrow validator boundary:** unit-linked numeric checks caught one invented
   magnitude response in one repeat. They do not establish semantic support for
   names, scale comparisons, or other qualitative claims.
5. **Process ordering:** the isolated catalog and reports predated the explicit
   exact-hash acceptance. The runs are pre-acceptance diagnostics, not valid
   authorized repeats; they exposed v13, which must not be rerun or tuned.

## Bounded candidate change

The evaluation-only runner now recognizes “how many times” as a multiplier,
not a count of the following noun, and rejects Arabic numeric values absent from
selected evidence, including standalone years. This is a general validator
correction, not a solution for semantic grounding or retrieval selection. The
candidate is frozen by the source hash in the fresh v14 holdout. Production
retrieval, prompts, model settings, and configuration are unchanged.

## Remaining limits and next gate

The fresh v14 holdout used a new NOAA source and has eight supported questions
and four unsupported numeric controls. Source, novelty, and anchor checks are
recorded in [evidence](evidence/m8/answer-quality-v14-source-check.json). Its
hash is `b8fbd8d53bd6aa024bba2c88280d75bf957541e4c6063d9b42f8b7bea1383608`.
The catalog and two reports were created before the exact-hash acceptance
record; the user accepted afterward. These are pre-acceptance diagnostics, not
authorized repeats, and they exposed the holdout. Weighted RRF scored 5/8
positives and declined 4/4 controls in both reports; strict FTS scored 3/8.
The candidate failed the 7/8 positive gate. Do not rerun or tune on v14. See
[v14 diagnostic results](M8_ANSWER_QUALITY_V14_RESULTS.md).

The runner now checks for matching exact-hash acceptance evidence that
predates the isolated catalog. A sentence-level context selector is an
unvalidated evaluation-only candidate change; it must use a fresh holdout,
never v14. The seven-day M1 trial remains separate and still requires the
target device.


## V14 follow-up diagnostic

The pre-acceptance v14 diagnostics confirm that numeric presence is insufficient: the
answer can select a quantity from the wrong clause within a paragraph. Weighted
RRF scored 5/8 positives, missing the 7/8 threshold, and the paired validator
rejected no answers. In particular, it substituted the distant-source 7-8-hour
example for local arrival time and the crest interval for dangerous-current
duration. The user accepted v14 only after the reports were recorded; that does
not retroactively authorize them. This exposed set is retired; do not tune against it. See
[v14 results](M8_ANSWER_QUALITY_V14_RESULTS.md).

## V15 candidate and holdout

The next candidate changes context selection from complete paragraphs to one
highest-overlap sentence and checks numeric measures within that sentence. It
is frozen against a new NOAA Climate.gov archived article and fresh targets;
the set includes distinct adjacent depth-specific numeric rates and controls
for unsupported counts, percentages, years, and joules. The exact holdout hash
and source limitations are documented in
[v15 readiness](M8_ANSWER_QUALITY_V15_HOLDOUT.md).


## V15 result

Sentence-focused context selection reached 8/8 supported positives in both
repeats, compared with 1/8 for strict FTS. Both weighted repeats returned a
source-present ocean percentage for a question asking for a land percentage
without explicitly declining. That fails the control gate; the paired validator
did not catch it. The candidate remains unintegrated and v15 is retired. See
[v15 results](M8_ANSWER_QUALITY_V15_RESULTS.md).


The v15 authorization covered exactly two inference repeats. Later reports also
appeared in a separate ignored workspace and are excluded from the authorized
score; the extra artifacts are recorded by hash and further expose the set.

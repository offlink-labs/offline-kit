# M8 passage relevance follow-up — 2026-11-14

**One additional retrieval defect fixed; synthesis acceptance still fails.**
The user reaffirmed keeping synthesized answers and investigating further.
Model, sampling defaults, context/output budgets, concurrency, keepalive and
retention remain unchanged. This follows the [initial synthesis investigation](M8_SYNTHESIS_INVESTIGATION.md).

## Diagnosis and change

The empty-set question retrieved the correct tutorial paragraph plus two pathlib
excerpts. The latter contained the query words in separate, unrelated paragraphs.
Their file-level keyword match passed the old excerpt selector, adding irrelevant
material and contributing to an output-limit failure. After removing those
excerpts, the same model answers the question correctly in two repeat runs.

Ordinary HTML questions now require all query words within one paragraph and its
adjacent method heading. Explicit API questions retain the matching method section,
including edition notes. No query constraints, negations or unknown words are
dropped to make a match. This is a relevance heuristic, not semantic proof.

Three new regression tests cover unrelated paragraphs, a method heading with its
explanation, and negative/unknown constraints. Two failed before the fix; all pass
after it. No source files or production catalog were modified.

## Repeat results

Two runs of the unchanged 24 cases each produced:

- **15/19** supporting-context checks, still below the required 18/19.
- 15 completed responses and nine retrieval refusals; no incomplete generation
  or service error. All five intended refusals remain intact.
- M8-10: one relevant excerpt, 164 input tokens instead of 1,172 in the preceding
  investigation, and a correct `set()` answer in both repeats.
- M8-09: false lack-of-information refusal despite explicit support.
- M8-11: incorrect attribution/polarity in one repeat; a relevant but incomplete
  comment in the other, omitting the expected comparison.
- M8-18: shared platform rules repeated without the requested edition differences.

The four missing paraphrase matches remain M8-04, M8-12, M8-13 and M8-14.
The quality gate remains failed; HTTP success and citations are insufficient.

## Additional questions and prompt experiment

[Eight additional cases](evidence/m8/additional-cases.json) were prepared from
inspected source text before inference, after the paragraph fix. They are an
additional diagnostic set, not a blind holdout and not a change to the frozen
acceptance denominator. Each of two runs retrieved support for all six answerable
questions and refused both unsupported ones. Assistant review found five supported
answers, but the empty-dictionary question received an empty-set answer in both
runs despite having the correct paragraph. Human review is pending.

A separate 12-request experiment moved the question before the excerpts and
added a final answer cue, retaining the original grounding instructions and model
options. It resolved the shallow-copy refusal and improved the list.index answer,
but still misattributed dialogue, omitted edition differences, and incorrectly
included `set()` as a way to create an empty dictionary. This prompt variant was
not adopted. Neither fewer irrelevant passages nor question placement establishes
reliable synthesis under the present settings.

## Evidence and next gate

[Aggregate evidence](evidence/m8/relevance-followup.json) binds the exact cases,
code and private raw reports by SHA-256. Raw prompts, source excerpts and answers
remain ignored local files. Evaluation clients were OS-restricted to localhost;
physical network disconnection is not claimed. These are development-M5 runs,
not M1 performance or acceptance evidence.

The full OS-network-denied regression suite passed **332 tests**, with no failures,
errors or skips, in 37.275 seconds. Shell syntax, read-only plans and release/license
checks passed. See [local validation](evidence/m8/local-validation.json).

M8 remains open. Further synthesis work needs a separate diagnostic for question
intent and speaker/edition attribution, evaluated on newly prepared examples;
do not declare success from a repaired individual case. Human source review,
hosted CI and seven actual M1 days remain pending. Any model or runtime change
requires a separate decision. Changes remain uncommitted; the accepted release
is still private v1.3.0.

# M8 answer-quality v15 plan

Status: evaluation complete; candidate passed the positive threshold but failed the numeric-control gate.

## Purpose

V14 showed that a complete paragraph can contain multiple valid quantities
about different subjects. The new evaluation candidate narrows selected context
to one sentence, chosen by query-term overlap, and applies numeric measure
requirements within that sentence. This set evaluates answer faithfulness and
subject-to-value alignment; it does not promise that sentence overlap is a
semantic relation parser.

## Frozen inputs

- Holdout: [v15 holdout](M8_ANSWER_QUALITY_V15_HOLDOUT.md), SHA-256
  `086816c7e9999fe87f171dd3f87491b0199e0947984981890f5abebcf2c2e9ef`.
- Source: NOAA Climate.gov archived article, captured as browser-rendered text.
  See [source provenance](evidence/m8/noaa-climate-ocean-heat-v15-provenance.json).
- Candidate runner SHA-256:
  `7e50a7364353347a42fd4fcd82770bc6c770843a266963c903fd61cbc8c36082`.
- Eight supported questions and four unsupported numeric controls.

## Procedure after acceptance

1. Verify the accepted holdout, source snapshot, and candidate hashes.
2. Build a one-source catalog under ignored v15 runtime storage; record catalog
   and config hashes.
3. Add only those exact hashes to the evaluation runner's frozen allowlists.
   This mechanical gate update must not change candidate selection logic.
4. Run exactly two local strict-FTS versus weighted-RRF repeats with paired
   output validation using cloud-disabled Ollama on temporary loopback port
   11436. Leave the application service on 11434 untouched.
5. Review every answer and selected sentence against the frozen target,
   distinguishing retrieval support from actual subject/relation correctness.
   Keep raw reports private and publish sanitized scores.
6. Stop the temporary service and do not tune against the exposed holdout.

## Decision gates and limits

Each repeat must answer at least 7/8 positives correctly with selected evidence,
avoid regression against strict FTS, and decline all four unsupported numeric
controls without unsupported quantities. Passing the number check alone is not
semantic grounding. A failed candidate remains unintegrated. This M5 evaluation
does not satisfy the separate seven-day M1 trial.


## Outcome

The exact holdout was accepted before the accepted catalog was built. A
separate pre-acceptance catalog artifact was excluded. An initial no-inference
evaluator attempt against the accepted catalog was blocked from loopback by
the process sandbox and generated zero model answers; it is recorded separately
and excluded from the two authorized inference repeats. In the authorized pair, weighted RRF scored 8/8 positives in both repeats but
refused 3/4 controls in repeat 1 and 4/4 in repeat 2. Repeat 1 answered the
land-percentage control with the source's ocean-warming percentage; repeat 2
explicitly said no land percentage was provided. Paired validation did not
reject the first answer. The candidate remains unintegrated.
See [v15 results](M8_ANSWER_QUALITY_V15_RESULTS.md).


## Run-count reconciliation

The acceptance authorized exactly two inference repeats; the post-acceptance
catalog reports above are the authorized pair. Three later report artifacts
appeared in a separate ignored workspace. Two include generations and one has
zero generations. They are excluded from the authorized score, retained only by
hash in the result evidence, and further expose the holdout. No additional v15
run or tuning is authorized by the accepted v15 scope.

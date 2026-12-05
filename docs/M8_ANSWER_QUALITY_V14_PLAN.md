# M8 answer-quality v14 plan

Status: pre-acceptance diagnostics complete; candidate failed its
positive-answer gate. The holdout is exposed and must not be reused.

## Purpose

Re-evaluate strict FTS versus the evaluation-only IDF-weighted RRF lane with
paired numeric output validation after the failed v13 diagnostic. The goal is
to determine whether the bounded validator correction improves numeric
faithfulness without regressing supported answers. No production behavior is
being changed.

## Frozen inputs

- Holdout: [v14 holdout](M8_ANSWER_QUALITY_V14_HOLDOUT.md), SHA-256
  `b8fbd8d53bd6aa024bba2c88280d75bf957541e4c6063d9b42f8b7bea1383608`.
- Source: NOAA, [Tsunami Inundation](https://www.noaa.gov/jetstream/tsunamis/tsunami-inundation),
  captured as browser-rendered text. See source provenance for the limitations
  and NOAA public-information terms.
- Candidate logic SHA-256 frozen in the holdout:
  `6d22f8b0506a9bc1d312d5e74c69598defe032b78df14d652e6bbcd49984e8d7`.
  The runner used for the diagnostics had SHA-256
  `eeecdef4e6352a72badba772affdaa8b9fa6214b359748f39765b90d564f805c` after
  commit `a810e98` added only v14 holdout/catalog allowlist entries.
- Eight supported questions and four unsupported numeric-detail controls.

## Intended procedure after acceptance

1. Verify the accepted holdout hash, source hash, and candidate runner hash.
2. Build an isolated one-source catalog outside the production `index/` and
   `knowledge/` paths; record catalog and configuration hashes.
3. Run exactly two local strict-FTS versus weighted-RRF comparison repeats with
   paired output validation. Keep the model endpoint at loopback and cloud use
   disabled; do not alter production Ollama or runtime settings.
4. Stop the temporary evaluation service and review all answerable cases for
   correctness and evidence support, separately from automated validator
   outcomes.
5. Record raw report hashes privately, publish sanitized results, and do not
   tune against the exposed v14 set.

## Decision gates and limits

Each repeat must answer at least 7/8 supported questions correctly with selected
passage support, avoid regression against strict FTS, and decline all four
unsupported numeric controls without unsupported quantities. Numeric validator
success is not semantic grounding: the known wrong-scale and attribution class
still requires direct case review. A failed candidate stays evaluation-only.
This evaluation on the development M5 does not complete the separate seven-day
M1 trial.


## Outcome

The two pre-acceptance diagnostics scored weighted RRF 5/8 supported positives
in each run, below the required 7/8; strict FTS scored 3/8. Weighted RRF
declined 4/4 unsupported numeric controls, while the paired validator rejected
no outputs and missed wrong-subject answers. The user accepted v14 afterward,
but that does not retroactively validate the run order. See
[the results](M8_ANSWER_QUALITY_V14_RESULTS.md). This exposed holdout is retired.

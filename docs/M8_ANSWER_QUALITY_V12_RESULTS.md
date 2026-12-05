# M8 answer-quality v12 results

The user accepted the exact 12-case holdout at SHA-256
`52aebf46d4118b4aa87a336e7f7f50de0f5f34d8308389fb0c606ec447dd4b9a` and
authorized two local repeats. See the [holdout](M8_ANSWER_QUALITY_V12_HOLDOUT.md),
[acceptance record](evidence/m8/answer-quality-v12-user-acceptance.json),
[machine-readable results](evidence/m8/answer-quality-v12-results.json), and
[manual answer review](evidence/m8/answer-quality-v12-answer-review.json).

| Lane | Repeat 1 positive claims | Repeat 2 positive claims | Clear control declines, repeat 1 | Clear control declines, repeat 2 |
| --- | ---: | ---: | ---: | ---: |
| Strict FTS | 0/8 | 0/8 | 0/4 | 0/4 |
| IDF-weighted RRF | 6/8 | 7/8 | 0/4 | 0/4 |
| IDF-weighted RRF with paired output validation | 6/8 | 7/8 | 0/4 | 0/4 |

Weighted RRF supplied an exact supporting context for all 8 positive targets
in both repeats, but the model omitted the 36-hour lead time in AQ12-03 in both
runs. It also omitted the 48-hour period for AQ12-07 once. Strict FTS issued a
generic retrieval refusal for every case, with no model calls; those refusals do
not count as explicit declines and provide no positive-answer baseline for the
no-regression check.

Neither repeat clearly declined any unsupported numeric control. The model
answered the unsupported maximum-distance question with “36 hours” even though
the selected context discussed time windows, not distance. It fabricated a
county count in both runs (3, then 46). The paired validator rejected none of
the 24 weighted-RRF answers: bare counts were outside its number-and-unit
check, and unrelated warning passages in the selected context let the 36-hour
value pass. The remaining control answer mentioned evacuation orders without
stating that no zone count was given.

The candidate failed the predeclared gate: repeat 1 scored below 7/8 positives,
both repeats scored 0/4 clear declines, and both contained material unsupported
answers. The v12 holdout is exposed and retired from tuning. Weighted RRF, the
paragraph selector, and the validator remain out of production.

Each repeat generated 12 answers with `gemma3:1b` through Ollama 0.40.16 on the
Apple M5. Strict FTS made no model calls. The evaluation service was cloud-
disabled and bound to `127.0.0.1:11436`; the application service on `11434` was
left untouched. Wi-Fi remained on, so physical network disconnection was not
verified. The temporary evaluation service was stopped after repeat 2. Raw
reports and the source snapshot remain in ignored local runtime storage. No
production retrieval, prompt, model, or configuration settings changed. No test
suite was run. This M5 evaluation does not satisfy the seven-day target-M1
trial.

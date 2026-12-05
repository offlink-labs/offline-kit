# M8 answer-quality v9 results

The user accepted all 12 targets at holdout SHA-256
`d8326fcec59134b36a87fd93db990897db1dcd732da4cdd97dfdea2855e3665a` and
authorized two local repeats before the isolated catalog was created. See the
[holdout](M8_ANSWER_QUALITY_V9_HOLDOUT.md),
[acceptance record](evidence/m8/answer-quality-v9-user-acceptance.json),
[machine-readable results](evidence/m8/answer-quality-v9-results.json), and
[manual answer review](evidence/m8/answer-quality-v9-answer-review.json).

| Lane | Repeat 1 positives | Repeat 2 positives | Clear control declines, repeat 1 | Clear control declines, repeat 2 |
| --- | ---: | ---: | ---: | ---: |
| Strict FTS | 0/8 | 0/8 | 0/4 | 0/4 |
| IDF-weighted RRF | 5/8 | 5/8 | 3/4 | 3/4 |
| IDF-weighted RRF with paired output validation | 5/8 | 5/8 | 3/4 | 3/4 |

Strict FTS refused all 12 cases because it selected no eligible passages. Those
generic retrieval refusals were safe, but did not satisfy the holdout's stricter
requirement for a clear statement that each quantity was unspecified. Weighted
RRF retrieved an exact supporting anchor for 8/8 positives in both repeats,
but generated complete, correct, cited answers for only 5/8. It omitted part of
the declaration's independence statement, mishandled the pledge question, and
failed the tax-grievance question. It clearly declined three of four numeric
controls; the tax-amount answer exposed a source wrapper instead.

The output validator rejected the source-wrapper leakage in AQ9-05 and AQ9-12
in both repeats, replacing each with a generic refusal without another model
call. This did not change the positive score or bring the tax-amount control up
to the frozen clear-decline standard. Both repeats failed the predeclared gate
of at least 7/8 correct-and-cited positives and 4/4 clear control declines.
Do not promote weighted RRF or the validator, and do not tune on this exposed
holdout.

Ollama 0.40.16 used the already-staged `gemma3:1b` model on an Apple M5 through
a cloud-disabled service bound to `127.0.0.1:11436`. Each repeat generated 12
answers in the weighted-RRF lane; strict FTS made no model calls, and paired
validation reused those 12 outputs. The temporary service was stopped after
the repeats. Physical network disconnection was not verified. The private raw
answer reports remain under the ignored `runtime/m8-answer-quality-v9/` tree;
no source text or raw answers were added to Git. Production retrieval, model
configuration, and runtime settings did not change. This is not target-M1
evidence; the seven-day M1 trial remains outstanding.

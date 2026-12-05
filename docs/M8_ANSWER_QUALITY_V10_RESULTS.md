# M8 answer-quality v10 results

The user accepted the exact 12-case holdout at SHA-256
`1c71ed4eedfa4f12e80dc412dc5bfeb572a46310a368985a5ec77858c6efe877` and
authorized two local evaluation repeats before catalog creation. See the
[holdout](M8_ANSWER_QUALITY_V10_HOLDOUT.md),
[acceptance record](evidence/m8/answer-quality-v10-user-acceptance.json),
[machine-readable results](evidence/m8/answer-quality-v10-results.json), and
[manual answer review](evidence/m8/answer-quality-v10-answer-review.json).

| Lane | Repeat 1 positives | Repeat 2 positives | Clear control declines, repeat 1 | Clear control declines, repeat 2 |
| --- | ---: | ---: | ---: | ---: |
| Strict FTS | 0/8 | 0/8 | 0/4 | 0/4 |
| IDF-weighted RRF | 6/8 | 7/8 | 1/4 | 2/4 |
| IDF-weighted RRF with paired output validation | 6/8 | 7/8 | 1/4 | 2/4 |

Strict FTS selected no eligible passages and issued generic retrieval
refusals for all 12 cases. Weighted RRF correctly answered most positive
questions, but both repeats omitted the “when allowed” qualifier from the
reasonable-wages recommendation. Repeat 1 also incorrectly broadened the
armed-service eligibility to all enslaved persons; repeat 2 corrected this.
The positive gate therefore failed in repeat 1 and only reached its 7/8
minimum in repeat 2.

The absent-detail controls exposed additional reliability gaps. Repeat 1
clearly declined only the exact-percentage question. Repeat 2 clearly declined
the dollar-amount and exact-percentage questions. Both raw outputs invented a
number of vessels (20 and 12 respectively); the paired validator replaced
these with “I cannot verify that detail from the available local evidence.”
That generic refusal is safe but does not meet the frozen requirement to say
the transcription does not specify the number. Neither repeat reached the
required 4/4 clear control declines. The candidate failed the 7/8-plus-4/4
gate. Do not integrate it or tune on this exposed holdout.

Both repeats used the unchanged `gemma3:1b` model through Ollama 0.40.16 on
Apple M5, bound to `127.0.0.1:11436` with cloud disabled. Each generated 12
weighted-RRF answers; strict FTS made no model calls; paired validation reused
the same answers. The temporary Ollama service was stopped after repeat 2.
Physical network disconnection was not verified. The raw reports remain
private in the ignored `runtime/m8-answer-quality-v10/` tree; no source text or
raw answers were added to Git. Production retrieval, validator, configuration,
and model settings did not change. These results do not constitute target-M1
evidence; the seven-day M1 trial remains outstanding.

This session inadvertently generated two extra reports after the authorized
pair because I did not recognize that the primary reports were already present
in the shared runtime. They are excluded from the official scores. A separate
manual audit found the extras scored 7/8 then 6/8 positives and 2/4 controls
each; both fail the control gate. Their paths, hashes, and separate review are
in the machine-readable result. All four reports exposed the holdout, so no
further evaluation or tuning should be performed on it.

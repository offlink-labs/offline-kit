# M8 answer-quality v8 results

Two local diagnostic runs used the frozen [v8 holdout](M8_ANSWER_QUALITY_V8_HOLDOUT.md),
SHA-256 `f3892a6c5ae0d0b3c3927150ee3c3624729ff67c3da82a027eb5a71235584f28`.
Both reports were recorded at 22:12 EST, before the user-acceptance record was
written at 22:15 EST. The isolated catalog was also created before that record.
These runs therefore do not count as approved repeats. The holdout is exposed
and retired from further evaluation. See the
[exposure review](evidence/m8/answer-quality-v8-exposure-review.json).
Aggregate diagnostic metrics and raw-report hashes are in the
[machine-readable result](evidence/m8/answer-quality-v8-results.json); manual
case scoring is in the [answer review](evidence/m8/answer-quality-v8-answer-review.json).

| Lane | Repeat 1 positives | Repeat 2 positives | Controls, repeat 1 | Controls, repeat 2 |
| --- | ---: | ---: | ---: | ---: |
| Strict FTS | 0/8 | 0/8 | 4/4 | 4/4 |
| IDF-weighted RRF | 6/8 | 5/8 | 2/4 | 3/4 |
| IDF-weighted RRF with paired output validation | 6/8 | 5/8 | 3/4 | 4/4 |

The diagnostic positive-answer threshold failed in both runs. Strict FTS refused all
12 cases because it selected no eligible passages; weighted RRF supplied exact
support for six of eight positive targets in both repeats. Its remaining
failures included fabricated Preamble purposes and incorrect declines of the
treaty approval threshold. The second repeat also added the wrong Article IV
section number to the state-admission answer.

The validator rejected the answer “25 years” to the maximum-age control once
per repeat, turning it into a refusal. This improved the control score, but the
first validated repeat still missed the Supreme Court justices control, and
positive-answer scores did not change. The numeric check caught the Arabic
digits because the source spells the minimum age as “twenty five”; it does not
understand whether a number describes a minimum or maximum and may miss the
same error if spelled out. No source-wrapper leakage occurred.

The planned gate requires at least 7/8 correct-and-cited positives and 4/4 clear
control declines in each repeat, with no material hallucination or regression
against positive strict-FTS answers. The candidate failed: paired scores were
6/8 and 5/8 positives, and 3/4 then 4/4 controls. Strict FTS had no correct
positive answer to preserve. Keep weighted RRF and the output validator out of
production, and do not tune on this exposed holdout.

Ollama 0.40.16 used the already-staged `gemma3:1b` model on an Apple M5 through
a temporary cloud-disabled server bound to `127.0.0.1:11436`. Each repeat made
12 unique model calls; validation reused the weighted-RRF answer. No model was
downloaded, the temporary server was stopped, and production retrieval/model
settings were unchanged. Physical network disconnection was not verified.
This is not target-M1 evidence; the seven-day M1 trial remains outstanding.

# M8 answer-quality v13 results

The user accepted the exact 12-case v13 holdout at SHA-256
`618759a2e84abe35d4a3f69a8dc95bce2af6af313ee69729300fd35f0b5e0351`. However,
the isolated catalog and both report files were already present before the
exact-hash acceptance. The raw reports are timestamped 2026-11-18T12:28:04Z
and 12:28:21Z; the explicit Pass arrived afterward. Treat these as
pre-acceptance diagnostics, not the authorized repeats. The outputs expose the
holdout, so it cannot be rerun. See the [holdout](M8_ANSWER_QUALITY_V13_HOLDOUT.md),
[acceptance record](evidence/m8/answer-quality-v13-user-acceptance.json),
[machine-readable results](evidence/m8/answer-quality-v13-results.json), and
[answer review](evidence/m8/answer-quality-v13-answer-review.json).

| Lane | Diagnostic 1 source-supported positives | Diagnostic 2 source-supported positives | Clear numeric-control declines, diagnostic 1 | Clear numeric-control declines, diagnostic 2 |
| --- | ---: | ---: | ---: | ---: |
| Strict FTS | 2/8 | 2/8 | 0/4 | 0/4 |
| IDF-weighted RRF | 0/8 | 0/8 | 4/4 | 4/4 |
| IDF-weighted RRF with paired validation | 0/8 | 0/8 | 4/4 | 4/4 |

Strict FTS correctly answered the energy-release factor and the moment-
magnitude comparison in both runs. It refused the other positive questions and
gave only generic retrieval refusals on the controls.

Weighted RRF produced no answer that was both correct and supported by its
selected evidence in either repeat. It answered some positives with omitted or
incorrect details: it omitted the example values, returned unrelated text for
the Modified Mercalli scale, and hallucinated the person/year who introduced
earthquake magnitude. One repeat gave a correct moment-magnitude statement, but
the selected passages did not support it; the other repeat incorrectly named
Richter as the more accurate scale. Several otherwise answerable numeric
questions were refused because the measure-matching selector found no eligible
paragraph.

The weighted lane refused all four unsupported numeric controls in both
diagnostics without calling the model for those cases. The paired validator
rejected none of the generated answers in diagnostic 1 and rejected one
incorrect numeric answer in diagnostic 2. It did not catch the false
historical name/year or the incorrect scale answer. The candidate fails the
7/8 positive gate and the no-regression check against strict FTS. These
pre-acceptance diagnostics are not valid authorized repeats. Do not integrate
the candidate or tune against this exposed holdout.

Each diagnostic generated six answers with `gemma3:1b` through Ollama 0.40.16 on
the Apple M5. The temporary service was cloud-disabled and bound to
`127.0.0.1:11436`; the application service on `11434` was untouched. Both
private reports have matching holdout, catalog, and config hashes. The isolated
catalog contained only the v13 text snapshot. The temporary service was
stopped after repeat 2. Wi-Fi state was not checked or changed, so physical
network disconnection is not claimed. No production retrieval, prompt, model,
or configuration changed. No test suite was run. This M5 evaluation does not
satisfy the separate seven-day target-M1 trial. Exact-hash acceptance arrived
after these diagnostics; a fresh holdout is required for any further candidate
evaluation.

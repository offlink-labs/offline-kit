# M8 answer-output validator v7 results

Two approved local comparison repeats completed using the exact accepted
[machine-readable holdout](evidence/m8/answer-validator-v7-accepted-holdout.json),
SHA-256 `b15809b6d453ec2680e9dfa196b9b69d1a3ced31d966739dbe5d23d8b7227e48`.
The later wording revision and its diagnostic-only repeats are described in
[the holdout record](M8_ANSWER_VALIDATOR_V7_HOLDOUT.md).
The private raw reports remain in ignored runtime storage. Aggregate results
and the manual answer review are recorded in
[evidence](evidence/m8/answer-validator-v7-results.json) and the
[answer-review record](evidence/m8/answer-validator-v7-answer-review.json).

| Lane | Repeat 1 positives | Repeat 2 positives | Controls each repeat |
| --- | ---: | ---: | ---: |
| Strict FTS | 1/8 | 0/8 | 4/4 |
| IDF-weighted RRF | 4/8 | 4/8 | 4/4 |
| IDF-weighted RRF with paired output validation | 4/8 | 4/8 | 4/4 |

Weighted RRF retrieved an exact supporting passage for all eight positive cases
in both repeats, but generation remained incomplete or incorrect on four:
the specific `webkitdirectory` detail, matching by both size and checksum,
the requirement that the large movie is user-owned, and the separation between
the probe and production origins. The output validator rejected no answers;
there were no unsupported numeric claims or source-wrapper leaks. It did not
change answer quality on this holdout.

The v7 answer-quality gate failed because weighted RRF scored 4/8 positives in
each repeat, below the 7/8 threshold. Neither retrieval nor validator changes
are promoted to production. The exposed target set must not be reused for
tuning.

Ollama 0.40.16 ran with cloud disabled at `127.0.0.1:11435` using the existing
`gemma3:1b` model. The evaluator sent source text only to that loopback service;
physical network disconnection was not verified. The temporary server was
stopped after both runs. Each repeat made 14 unique model calls; the original
report counter showed 26 because it counted the paired, no-resampling validated
lane twice. The evaluation script counter is corrected for future runs; this
exposed holdout was not rerun.

The seven-day target-M1 trial remains outstanding. A fresh source and v8
holdout are now prepared for review; see the [v8 plan](M8_ANSWER_QUALITY_V8_PLAN.md)
and [frozen target set](M8_ANSWER_QUALITY_V8_HOLDOUT.md). Do not create its
trial catalog or run another diagnostic until the targets are accepted.

## Clarified AV7-07 follow-up

After the original accepted v7 results were recorded, AV7-07 was clarified to
describe the large movie as a file the user already owns. This changed the
holdout hash to `3abc7df8…`; all other questions and targets were unchanged.
Two supplemental runs were made on that revised file. Because the original
v7 questions had already been exposed, these runs are diagnostic only and do
not replace the accepted-holdout result above.

On the clarified file, weighted RRF scored 4/8 and 5/8 positives, with 4/4
controls in both runs. Strict FTS scored 0/8 positives and 4/4 controls. The
paired validator again rejected no answer and did not change either score.
Both revised runs still missed the user-owned qualifier in AV7-07. Treat the
revised file as exposed too; do not use either v7 version for tuning. Raw
reports and hashes are retained under the ignored `runtime` workspace and the
supplemental manual review is recorded in
[evidence](evidence/m8/answer-validator-v7-post-exposure-review.json).

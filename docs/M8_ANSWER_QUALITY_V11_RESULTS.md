# M8 answer-quality v11 results

The user accepted the exact 12-case holdout at SHA-256
`6893bfb57767d813d3b75968ab120f678a04fbf0f3ef531c253d0e49cc01103c` and
authorized two local repeats. See the [holdout](M8_ANSWER_QUALITY_V11_HOLDOUT.md),
[acceptance record](evidence/m8/answer-quality-v11-user-acceptance.json),
[machine-readable results](evidence/m8/answer-quality-v11-results.json), and
[manual answer review](evidence/m8/answer-quality-v11-answer-review.json).

| Lane | Repeat 1 positive claims | Repeat 2 positive claims | Clear control declines, repeat 1 | Clear control declines, repeat 2 |
| --- | ---: | ---: | ---: | ---: |
| Strict FTS | 3/8 | 2/8 | 0/4 | 0/4 |
| IDF-weighted RRF | 5/8 | 4/8 | 4/4 | 3/4 |
| IDF-weighted RRF with paired output validation | 4/8 | 3/8 | 4/4 | 3/4 |

The candidate failed the predeclared gate of at least 7/8 correct-and-cited
positive answers and 4/4 explicit declines in both repeats, with no material
hallucination. Strict FTS issued generic retrieval refusals for every control;
these are safe but do not count as clear declines. Weighted RRF improved positive
coverage but still returned wrong or incomplete answers. The paired validator
rejected one and then two positive answers, including correct numeric answers
where the source wrote the number as a word or gave a list without a digit.

Both repeats contained a material hallucination. Repeat 1 added an unsupported
immediate-reporting requirement to a control response. Repeat 2 invented a
seven-day deadline for profile gap analysis; the numeric validator missed it
because the digit appeared elsewhere in selected text. Do not integrate the
candidate or tune on this holdout; it is exposed and retired.

Each repeat used `gemma3:1b` through Ollama 0.40.16 on the Apple M5, bound to
`127.0.0.1:11436` with cloud disabled. Each report records 17 generated answers
(12 weighted-RRF and 5 strict-FTS answers); validator checks reused those exact
weighted outputs. Physical network disconnection was not verified. The
temporary service was stopped after repeat 2. The initial setup invocation
failed before retrieval or inference at source identity validation, generated
no report, and is excluded from the two authorized repeats.

The NIST CSF 2.0 PDF is 1,518,858 bytes, above the product indexer's 512,000-byte
limit. The evaluation used the documented private extracted-text derivative;
it does not validate PDF ingestion. Raw reports and source text remain ignored
local files. No production retrieval, validator, model, or configuration
settings changed. This M5 evaluation does not satisfy the seven-day target-M1
trial.

The [follow-up implementation note](M8_V11_FOLLOWUP.md) records subsequent
evaluation-only changes to quantity validation, paragraph selection, and page
citations. Those changes were not evaluated on v11 and must not be tuned using
its exposed answers. Weighted RRF and validation remain out of production.

# M8 answer-quality v20 plan and results

Status: complete. The user accepted the exact holdout hash and authorized
exactly two local comparison repeats. Both repeats are complete; the candidate
failed and is rejected for integration. Its exposed holdout is retired from
tuning.

## Candidate change

After v19, the evaluation-only query-scope parser was changed to treat comma,
semicolon, and colon as boundaries after a fronted prepositional scope before
the following question clause. This addresses a diagnosed false refusal. The
candidate was frozen at SHA-256
`f3b35103c6a788376bc4917e4b5db14fcfff521682613819b02d6246acbf0227`. It does
not change production search or answer behavior.

## Source and accepted holdout

The source is NASA Science's [Moon Facts](https://science.nasa.gov/moon/facts/)
page, last updated February 12, 2026. The approved selected-text snapshot is
3,753 bytes, SHA-256
`bbcca3858134ce171a38fece6834974ceebca98811d70663addc8c3820d6d481`. The
frozen 12-case holdout SHA-256 is
`9eb30d2d832d7189fe0789a76e62305529a1cd1e85f43afc7dcbdb280f39a77b`.
It contains 8 supported positives and 4 unsupported numeric controls; four
positives use comma-delimited fronted scopes. The original HTML was not
captured or hashed. See the [holdout](M8_ANSWER_QUALITY_V20_HOLDOUT.md),
[source snapshot](evidence/m8/moon-facts-v20.txt), [provenance](evidence/m8/moon-facts-v20-provenance.json), and
[source/novelty audit](evidence/m8/answer-quality-v20-source-check.json).

## Execution and decision

The acceptance record predates the isolated, one-source catalog; its source
identity and hash were checked before probing. Exactly two authorized repeats
ran against cloud-disabled localhost Ollama with `gemma3:1b`; raw reports stay
in ignored private runtime storage. Weighted RRF scored 4/8 and 5/8 correct
supported answers, below the required 7/8 in each repeat. It clearly declined
all four unsupported controls in both repeats. It regressed on a positive
strict FTS answered in both repeats, and also regressed on another case in
repeat 1. The candidate fails the positive and no-regression gates. Details
are in the [results](M8_ANSWER_QUALITY_V20_RESULTS.md), [machine-readable
results](evidence/m8/answer-quality-v20-results.json), and [case-level review](evidence/m8/answer-quality-v20-answer-review.json).

**Decision:** reject v20 for integration and retire the exposed holdout from
tuning. The evaluation-only change remains unpromoted; production retrieval,
answer validation, prompts, model selection, and settings were unchanged. The
next answer-quality evaluation needs a fresh, unexposed source and holdout and
should address unit matching and supported-answer refusals. The separate
seven-day target-M1 trial remains open.

# M8 answer-quality v23 results

Status: complete after exact-hash acceptance and exactly two authorized local
repeats. The evaluation candidate failed the positive-answer gate and is
rejected for integration; the exposed holdout is retired from tuning.

## Inputs and execution

- Accepted holdout SHA-256:
  `285b7458954067bba6516410f39b053495c351e83360f47fae1efb14821046f5`.
- Selected USGS text SHA-256:
  `8dbe56622c844066b78aa88c93f4f833d4b3bc5e054cc8cd6aa5b9a0797a11e5`.
- Isolated one-source catalog SHA-256:
  `5fa078e6de340d5fb749130fd5363afcabc614dea654886cd21c313a8a75f7a0`.
- Acceptance predates catalog creation; the source identity and checksum
  passed preflight. See the [catalog record](evidence/m8/answer-quality-v23-catalog.json).
- Exactly two shared attempt slots were reserved and completed. The ledger is
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/285b7458954067bba6516410f39b053495c351e83360f47fae1efb14821046f5.json`.
- Ollama 0.40.16 used the existing `gemma3:1b` model on temporary cloud-disabled
  loopback port `127.0.0.1:11436`. Source text was sent only to localhost. The
  temporary service was stopped; the existing service on port 11434 was left
  untouched. This run was on an M5, not the target M1.
- Raw reports remain private in ignored runtime storage. Their attempt IDs and
  hashes appear in the [machine-readable results](evidence/m8/answer-quality-v23-results.json).

## Findings

Weighted RRF returned correct, source-supported answers for **6/8 positives in
each repeat**, below the required 7/8. It clearly declined all four unsupported
numeric controls in both repeats. Strict FTS answered 2/8 positives in each
repeat, and weighted RRF did not regress on either strict-FTS answer.

The candidate missed the source-backed magma definition in both repeats. It
also answered the “what happens when thin, runny magma erupts?” question with a
true but nonresponsive fact about gases escaping. The paired validator did not
reject that answer. The other six supported questions were answered correctly.
Neither requested-unit repair nor validated strict-FTS fallback ran.

**Decision:** reject this candidate for integration and retire v23 from tuning.
Production retrieval, answer validation, prompts, model selection, and settings
were unchanged. This selected-text fixture does not validate raw HTML ingestion
or the unit-repair and fallback paths. The separate seven-day target-M1 trial
remains open. See the [case-level review](evidence/m8/answer-quality-v23-answer-review.json).

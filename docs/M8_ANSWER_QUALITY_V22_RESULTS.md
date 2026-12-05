# M8 answer-quality v22 results

Status: complete under exact-hash acceptance and exactly two authorized local
repeats. The candidate failed the positive-answer gate and is rejected for
integration. The accepted holdout is exposed and retired from tuning.

## Inputs and execution

- Accepted holdout SHA-256:
  `950a0b8479b125d42d65d9df170b8ec46afa54c164da541f87fc584b44f80332`.
- Selected USGS text SHA-256:
  `15067a88c95ec4535c48ba338bbc5240b93ef7ad76979b8a808b2c96905e9372`.
- Isolated one-source catalog SHA-256:
  `a0dcd0fea3885c8d97ee081206fc9fc45f5796182f1d13cb4e141f3c4d2dbc67`.
- The acceptance predates catalog creation. The catalog contained exactly one
  indexed file and its source identity/hash matched the holdout. See the
  [catalog preflight](evidence/m8/answer-quality-v22-catalog.json).
- Exactly two shared attempt slots were reserved and completed; both are
  consumed. Attempt IDs, report hashes, and the ledger are in the
  [machine-readable results](evidence/m8/answer-quality-v22-results.json).
- Ollama 0.40.16 ran `gemma3:1b` at `127.0.0.1:11436` with cloud disabled.
  Source text went only to that loopback endpoint. The temporary service was
  stopped; the application service on port 11434 stayed running and untouched.
- Raw answer reports remain in ignored private runtime storage.

## Findings

After manual answer review and paired validation, weighted RRF scored **2/8
correct supported positives in each repeat**, below the required 7/8. Strict
FTS retrieved no positive answers in either repeat, so there was no observed
per-case regression; that does not offset the failed positive gate. The
weighted-RRF lane clearly declined all four unsupported quantity controls in
both repeats. One control's generated wording was converted to a validated
refusal because it repeated the unsupported 10,000-foot quantity while saying
that value was not in the source; manual review still counted it as a clear
decline.

The corrected answers were the universal-solvent explanation and the meaning
of cohesion. The sea-level boiling question produced a false refusal. The
other five supported questions received retrieval refusals. No requested-unit
repair or validated strict-FTS fallback was exercised: the unit-targeted
questions had no weighted-RRF passage, and strict FTS refused every question.
The four scoped cases also failed to produce the required supported answers.

**Decision:** reject v22 for integration and retire its exposed holdout from
tuning. The new unit parsing, source-value repair, and strict-FTS fallback
remain unvalidated by this set. Production retrieval, answer validation,
prompts, model selection, and settings were unchanged. The selected text is a
2,690-byte browser-rendered capture; original HTML was not downloaded or
hashed. This evaluation does not test full-page ingestion or water-quality
claims. See the [case-level review](evidence/m8/answer-quality-v22-answer-review.json).

The separate seven-day target-M1 trial remains open. Any further evaluation
needs a fresh holdout and a candidate that can retrieve the relevant facts
before its unit-repair or fallback behavior can be assessed.

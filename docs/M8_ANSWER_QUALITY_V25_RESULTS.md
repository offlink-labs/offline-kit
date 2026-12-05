# M8 answer-quality v25 results

Status: complete after acceptance of the frozen target hash and exactly two
authorized local repeats. The evaluation candidate failed its supported-answer
gate and is rejected for integration. The exposed v25 holdout is retired from
tuning.

## Inputs and execution

- Accepted holdout SHA-256:
  `e78004a299ce0ae2f076c72986e6e1f1e4eaf6545c713c879a68c6a43f20bb64`.
- Selected USGS text SHA-256:
  `299c4bc174ec3da6761cd22f20e96daaf3596a68d691621765df3ad5241b9163`.
- Isolated catalog SHA-256:
  `a6341c38f53b4480b585775baf105842d2ab6a8d4b56bf7bea6b0c0b95ab6b08`.
- The catalog was created after the acceptance record and contained exactly
  the one accepted source; production catalog/configuration were untouched.
  See the [catalog record](evidence/m8/answer-quality-v25-catalog.json).
- Exactly two shared attempts were reserved and completed. The ledger is
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/e78004a299ce0ae2f076c72986e6e1f1e4eaf6545c713c879a68c6a43f20bb64.json`.
- Ollama 0.40.16 used the existing `gemma3:1b` model (ID
  `97558784bdc9`) on temporary cloud-disabled loopback port
  `127.0.0.1:11436`. Ten model answers were generated across the two
  repeats. The temporary service was stopped; port 11434 was not used.
  Source text was sent to localhost only.
- The run was on an Apple M5, not the target M1. Private raw reports and their
  hashes are in the [machine-readable results](evidence/m8/answer-quality-v25-results.json).

## Findings

The validated weighted-RRF lane scored **3/8 supported expected points in
each repeat**, below the 7/8 gate. It clearly declined all four unsupported
numeric controls in each repeat. Strict FTS scored 0/8 and refused every case;
weighted RRF did not regress on a strict-FTS correct answer, but still missed
five supported points.

The candidate repeatedly refused the definition, mass-wasting meaning, and
listed triggers. It also treated the supported “five modes” list as an
unsupported quantity and the validator converted the generated answer to a
refusal. On the underwater-landslide target, the model failed to provide the
requested term “submarine.” It correctly preserved the gravity/strength
relation and tsunami outcome in both runs. The validator did not enforce
responsiveness to the requested name. See the [case-level review](evidence/m8/answer-quality-v25-answer-review.json).

**Decision:** reject this candidate for integration and retire v25 from tuning.
The evaluation does not validate raw HTML ingestion or the radar-specific
relation checks. Production retrieval, prompts, validation, and runtime
settings remain unchanged. The seven-day target-M1 trial remains open.

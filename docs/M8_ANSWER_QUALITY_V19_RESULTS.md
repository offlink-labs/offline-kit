# M8 answer-quality v19 results

Status: complete under exact-hash acceptance and exactly two authorized
repeats. The candidate failed the supported-positive gate and is rejected for
integration.

## Inputs and execution

- Accepted holdout SHA-256:
  `e9822da6f772e5b4c7edbac1e1ad95b5796e489910b63ff92dd438938c7e1782`.
- Selected NASA text SHA-256:
  `068083dda6c49b4f3ebe5a2afd0f019537a73e2abc9b29e954f51acdee96a353`.
- Isolated one-source catalog SHA-256:
  `38044ab42c2ba18bf430613e3317d1c3349d6a5b4d7eeed3b0e41ce700caec81`.
- Exactly two attempts were reserved and completed. Both shared ledger slots
  are consumed:
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/e9822da6f772e5b4c7edbac1e1ad95b5796e489910b63ff92dd438938c7e1782.json`.
- Ollama 0.40.16 ran `gemma3:1b` on `127.0.0.1:11436` with cloud disabled.
  The temporary listener was stopped after the two runs; the separate service
  on port 11434 remained listening and was not changed. The local model was
  absent, so the previously approved 806 MB model was fetched from Ollama's
  official library.
- Raw answer reports remain in ignored private runtime storage. Their hashes
  and ledger attempt IDs are in the [machine-readable results](evidence/m8/answer-quality-v19-results.json).

## Findings

Weighted RRF produced correct, source-supported answers for 6/8 positive cases
in each repeat, below the required 7/8. It clearly declined all four
unsupported numeric controls in both repeats. The paired validator rejected
no answers. Its positive gate failed, and it regressed on M8-AQ19-07: strict
FTS answered that the Moon has no permanent dark side and that the far side
gets as much sunlight as the near side, while weighted RRF selected no passage
and refused in both repeats. M8-AQ19-06 was also a false refusal in both
repeats; its crescent-phase relation is present in the source. The detailed
[answer review](evidence/m8/answer-quality-v19-answer-review.json) records all
case-level judgments.

For M8-AQ19-07, code inspection points to a sentence-boundary mismatch: the
candidate relation profile requires the negative “no permanent dark side” and
the equal-sunlight statement in the same sentence, while NASA presents them in
two adjacent sentences. This is the likely reason the context selector
returned no passage. The negative-answer validator therefore was not exercised
for this question. The exposed v19 holdout must not be rerun or used to tune a
new candidate.

**Decision:** reject v19 for integration. The correct-positive scores were
6/8 and 6/8, and there was a per-case regression against strict FTS. The four
numeric controls passed. Production retrieval, answer validation, prompts,
model selection and settings remain unchanged. The selected text is a fixed
NASA educational page capture, not current lunar ephemeris data or an HTML
ingestion test.

The separate seven-day target-M1 trial remains pending and cannot be completed
on this M5 host; see [M8 trial instructions](M8_TRIAL.md).

# M8 answer-quality v16 results

Status: completed under the exact-hash acceptance; candidate rejected because
it failed the positive-answer and unsupported-control gates.

## Inputs and execution record

- Accepted holdout: SHA-256
  `d94c7c6ec0b34c5b85a2ea31377d39a17585280c8147a15b148e17c61f66213a`.
- Accepted source snapshot: SHA-256
  `347ed614ee222de714e6f58805f3b5ad278761a645b4be472c633e37d1780034`.
- Isolated one-source catalog: SHA-256
  `33dc46343080cbb77fdfe25bfa02f5bb5ca26171412992841d69d33d61e16c8a`.
- Candidate logic at freeze: SHA-256
  `1551ca5c31cdbccc49d35a2c8e23e227dea94fd56566be7242d6f32c8b357e97`.
- Exactly two attempts were authorized and consumed. Ledger:
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/d94c7c6ec0b34c5b85a2ea31377d39a17585280c8147a15b148e17c61f66213a.json`.
- Ollama 0.40.16 used local `gemma3:1b` on `127.0.0.1:11436` with cloud
  disabled. The temporary service was stopped. The service on port 11434 was
  left untouched.
- Raw reports remain private in ignored runtime storage. Their SHA-256 values,
  catalog/config identities, attempt numbers, and per-case statuses are in the
  [sanitized machine-readable results](evidence/m8/answer-quality-v16-results.json).

## Findings

Both repeats retrieved the matching source sentence for all 8 positives and
the 4 controls. Strict FTS retrieved no eligible sentence and refused all 12
cases. Weighted RRF's raw answers were correct and supported on all 8 positives
in both repeats. Paired validation retained only 6/8 positive answers in
repeat 1 because it incorrectly refused two concise lead-time answers, below
the 7/8 positive gate. It retained 8/8 in repeat 2.

The candidate clearly declined only 1/4 unsupported controls in each repeat.
It transferred the Warning's 105°F trigger into an answer about an upper
temperature ceiling, and transferred Watch/Advisory advance-notice windows into
answers about how long those products remain active. The paired validator
accepted all three wrong-relation answers because their numbers and units
appeared in the selected source sentences. This fails the 4/4 control gate and
shows that subject-term matching alone does not validate the requested
relation. The candidate failed both the positive-answer gate (after paired
validation) and the unsupported-control gate. See the [manual answer
review](evidence/m8/answer-quality-v16-answer-review.json).

**Decision:** reject this candidate for integration and retire the exposed v16
holdout from tuning. Production retrieval, answer validation, prompts, model,
and configuration remain unchanged. Do not run another v16 attempt; both
authorized ledger slots are consumed.

The source is a fixed browser-rendered NWS Atlanta page snapshot. Its raw HTML
was not acquired or checksummed, the evaluation does not test HTML ingestion,
and the snapshot is not current operational weather guidance. The separate
seven-day target-M1 trial remains pending.

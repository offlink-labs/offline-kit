# M8 answer-quality v21 results

Status: complete after exact-hash acceptance and exactly two authorized local
repeats. The comma-bounded candidate failed the positive-answer, no-regression,
and scope gates; reject it for integration.

## Inputs and execution

- Accepted holdout SHA-256:
  `76145d8b505bf64749979bf021b96b40e1ea3b89facfe3dbeda3b64a9cabdc0e`.
- Selected USGS text SHA-256:
  `03d6ef8da7620671f34d2ac1ce35605bd8d8dc3ea939d71bb45031cb8779deec`.
- Isolated one-source catalog SHA-256:
  `ff65cfda0940f1124834112411b4dedfe552b1a1f4d63ced508b24d0ec7d51b0`.
  See the [catalog preflight](evidence/m8/answer-quality-v21-catalog.json).
- User acceptance predates catalog creation. Two shared attempt slots were
  reserved and completed; the ledger is at
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/76145d8b505bf64749979bf021b96b40e1ea3b89facfe3dbeda3b64a9cabdc0e.json`.
- The frozen evaluator commit was `1b00ccc2abb4806d533f6cec693914d6601033a0`
  with script SHA-256 `60af6fd44fba51e4fdea2a6c70620aa9b47995ea79637fd65928784cb74a6374`.
  After acceptance, only the v21 holdout and catalog hashes were added to the
  runner's allowlists; scoring and retrieval logic remained unchanged. The
  evaluator file after those gate-only edits hashes to
  `2d8865296dc5938445e5343ab2432ad2088d2b34348db98539a475d4ff860c60`.
- Ollama 0.40.16 ran local `gemma3:1b` on a temporary cloud-disabled listener
  at `127.0.0.1:11436`. The evaluation host was Apple M5, not the target M1.
  The temporary listener was stopped afterward; the existing service at port
  11434 was left untouched. Source text was sent only to loopback.
- Raw reports remain in private runtime storage. Attempt IDs and report hashes
  are recorded in the [machine-readable results](evidence/m8/answer-quality-v21-results.json).

## Findings

Weighted RRF produced source-supported correct answers for 4/8 positives in
each repeat, below the required 7/8. It declined all four unsupported controls
in both repeats. Strict FTS also scored 4/8 positives in each repeat. RRF
regressed on M8-AQ21-01, -02, and -05, where strict FTS answered correctly and
RRF refused. RRF improved three cases that strict FTS refused (M8-AQ21-03,
-06, and -07); both lanes missed M8-AQ21-04, and both answered M8-AQ21-08.

Only one of the four comma-delimited fronted-time questions was answered
correctly by weighted RRF in either repeat. This fails the scope gate as well.
The [case-level review](evidence/m8/answer-quality-v21-answer-review.json)
records each positive and control outcome. It was a manual assistant review,
not independent human review.

**Decision:** reject this candidate for integration and retire the exposed v21
holdout from tuning. Production retrieval, answer validation, prompts, model
selection, and settings were unchanged. This result does not close the M1
trial or M8; it was run on an M5 host and the source is a historical text
fixture rather than current lunar reference material.

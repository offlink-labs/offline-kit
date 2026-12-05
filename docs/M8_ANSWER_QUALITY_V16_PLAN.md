# M8 answer-quality v16 plan

Status: two authorized repeats complete; candidate rejected at the positive
answer and unsupported-control gates. Do not rerun or tune against v16.

## Purpose

V15 showed that numeric checks and sentence selection could preserve a correct
number while assigning it to the wrong subject. V16 tests an evaluation-only
subject/relation selector on a separate NWS Atlanta snapshot. It requires
explicit named product entities and requested actor, relation, or scope terms
to match the selected sentence before the answer model sees it.

## Frozen inputs

- Holdout: [v16 holdout](M8_ANSWER_QUALITY_V16_HOLDOUT.md), SHA-256
  `d94c7c6ec0b34c5b85a2ea31377d39a17585280c8147a15b148e17c61f66213a`.
- NWS snapshot SHA-256:
  `347ed614ee222de714e6f58805f3b5ad278761a645b4be472c633e37d1780034`.
- Candidate/evaluator source SHA-256 before adding the holdout's own hash to
  the allowlist: `1551ca5c31cdbccc49d35a2c8e23e227dea94fd56566be7242d6f32c8b357e97`.
- Candidate/evaluator SHA-256 with the mechanical allowlist entry:
  `a136063864a043af13ec16a4959224dcd03011024731e0a6e60e34bc8a1c83b1`.
- Final evaluator SHA-256 after mechanically allowlisting the accepted catalog:
  `cecf5d0086119c2521976a62f7c53959b336a93ad1fdb332c6b35ccf009e2e2c`.
- Eight supported positives and four unsupported numeric controls.

## Authorization and run cap

The user accepted the exact holdout and authorized two paired repeats. The
acceptance record predates the isolated catalog. The evaluator atomically
reserved exactly two slots in
`/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/`. This ledger is shared
across evaluator workspaces on this volume. Every invocation consumes one of
the two slots, including an invocation that fails after reservation. Both runs
completed; no further v16 attempt is authorized.

## Execution and outcome

The isolated catalog contains only the accepted 938-byte NWS text snapshot and
has SHA-256
`33dc46343080cbb77fdfe25bfa02f5bb5ca26171412992841d69d33d61e16c8a`. The two
cloud-disabled local repeats used Ollama 0.40.16 on `127.0.0.1:11436`; the
temporary service was stopped afterward and port 11434 remained untouched.
Weighted RRF retrieved the expected source sentence for all 12 cases and gave
correct raw answers on 8/8 positives in each repeat. Paired validation retained
6/8 positives in repeat 1 and 8/8 in repeat 2, below the 7/8 positive gate in
the first repeat. It clearly declined only 1/4 controls in each repeat,
confusing a trigger with a ceiling and advance notice with active duration.
The candidate failed both gates and remains unintegrated. See
[v16 results](M8_ANSWER_QUALITY_V16_RESULTS.md),
[machine-readable results](evidence/m8/answer-quality-v16-results.json), and
[manual review](evidence/m8/answer-quality-v16-answer-review.json).

## Decision gates and limits

Each repeat must answer at least 7/8 positives correctly with selected evidence,
avoid regression against strict FTS, and clearly decline all four unsupported
controls. A source-present value assigned to a different product property,
relation, or measure is a control failure even when lexical overlap is high.
The candidate remains evaluation-only if any gate fails. This fixed M5 snapshot
is not operational weather guidance, does not test HTML ingestion, and does not
complete the separate seven-day M1 trial.

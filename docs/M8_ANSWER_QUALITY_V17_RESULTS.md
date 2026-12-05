# M8 answer-quality v17 results

Status: completed under the exact-hash acceptance; candidate rejected because
it failed the supported-positive answer gate.

## Inputs and execution record

- Accepted holdout: SHA-256
  `cf78f5907f46910544be4683962db6633b49125c20edba4e8afbda7f53d9eddc`.
- Accepted NOAA/NWS selected-text snapshot: SHA-256
  `7b88dfa582d07d0ff372b6ae7f867152c4bc0eb17ddc52240b087fde1d4d5a7c`.
- Isolated one-source catalog: SHA-256
  `27141c9bbaf426b294fbd40102e0377d1c4e902411c11291b18c472671a78f67`.
- Candidate logic at freeze: SHA-256
  `6c190eb7a63547d1947b530778057f30ff48fff1e671da8c988d2897c52b9d05`.
- Exactly two repeats were authorized and completed. The shared ledger is at
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/cf78f5907f46910544be4683962db6633b49125c20edba4e8afbda7f53d9eddc.json`.
- Ollama 0.40.16 used local `gemma3:1b` on `127.0.0.1:11436` with cloud
  disabled. The temporary listener was stopped; the service on port 11434 was
  left untouched.
- Raw reports remain private in ignored runtime storage. Report hashes,
  per-case statuses, and execution identities are in the
  [sanitized machine-readable results](evidence/m8/answer-quality-v17-results.json).

## Findings

Both repeats had the same outcome. Weighted RRF produced answers for 4/8
supported questions, but manual review found only 3/8 semantically correct.
For AQ17-02, it said the source did not specify whether storm surge uses a
vertical or tidal datum. The source explicitly says storm surge is not
referenced to either datum, and the output validator accepted the weaker,
incorrect answer. Weighted RRF also falsely refused four supported questions:
AQ17-04, AQ17-05, AQ17-06, and AQ17-08. The numeric-detail guard treated
reference questions containing “height” as requests for an unsupported
numeric value. Strict FTS answered one positive case and refused the other
seven in each repeat.

The candidate clearly declined all 4/4 unsupported controls in both repeats,
meeting that gate. The positive gate required at least 7/8 correct answers in
each repeat; the 3/8 score fails. See the [manual answer review](evidence/m8/answer-quality-v17-answer-review.json).

**Decision:** reject v17 for integration and retire this exposed holdout from
tuning. Production retrieval, validation, prompts, model, and configuration
remain unchanged. Both authorized ledger slots are consumed; do not rerun v17.

The source is a fixed 1,408-byte browser-rendered selected-text snapshot of a
NOAA/NWS PDF. The original PDF bytes were not downloaded or checksummed, so this
does not test PDF or HTML ingestion. The snapshot is terminology material, not
current operational guidance. Evaluation took place on the M5; the separate
seven-day target-M1 trial remains pending.

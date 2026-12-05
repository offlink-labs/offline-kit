# M8 answer-quality v31 results

Status: both approved paired runs completed; v31 failed the positive-answer
gate and is retired from tuning. Production behavior and runtime settings did
not change.

- Approved manifest SHA-256:
  `db7fb781dfe755de611119931d782388724e75da9e50d1bd0daeee655be0b363`.
- Frozen candidate SHA-256:
  `476d5926393756ec97698a24476a543e9ffe2b9b3ea0ce4a930249405c27d1d5`.
- Each run scored 6/8 correct supported answers, below the 7/8 threshold, and
  declined all 4/4 unsupported numeric controls.
- Both runs missed the solar-wind definition: the candidate returned a
  tautological/incomplete description that omitted gas and its source. Both
  runs refused the supported particle-to-aurora question. The validated path
  recovered the corona-origin question through strict-FTS fallback; remaining
  supported answers were correct.
- No per-case regression against strict FTS was found in the validated answer
  selection. The positive-answer threshold still failed, so the candidate is
  rejected for this gate and v31 cannot be rerun or used for tuning.
- Attempt IDs, report hashes, counts, and source/catalog provenance are in the
  [machine-readable results](evidence/m8/answer-quality-v31-results.json),
  [answer review](evidence/m8/answer-quality-v31-answer-review.json), and
  [catalog record](evidence/m8/answer-quality-v31-catalog.json). Raw reports
  remain in the ignored runtime workspace.
- The isolated catalog contained one selected NASA Space Place text source.
  The paired runs used `gemma3:1b` at `127.0.0.1:11435` on the development
  Apple M5; Ollama cloud features were disabled. The temporary listener was
  stopped after the second run. No production catalog or configuration
  changed.

The broad M8 quality gate remains open, as does the seven-day target-M1 trial.

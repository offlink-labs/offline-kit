# M8 answer-quality v30 results

Status: both approved paired runs completed; v30 failed and its holdout is
retired from tuning. Production behavior and runtime settings did not change.

- Approved holdout SHA-256:
  `874c59db1baec4cadc9cc7656b6e9f3a2ac35b0f4d4f9f85c90293c5c817e47a`.
- Frozen candidate SHA-256:
  `6138bb69c6e1850544f3e972152809746e4c794517a148d8412caa41cb1de409`.
- In each run, the candidate answered 4/8 supported questions correctly and
  refused all 4/4 unsupported numeric controls. It failed the 7/8 positive
  threshold and the no-regression gate.
- Both runs refused the supported “what causes auroras?” and gas-color
  questions. The candidate answered the magnetic-field shielding question
  with a different magnetic-field fact, while strict FTS answered it
  correctly. For the particle-path question, the candidate gave only the
  trapping step; strict FTS included the energy gain and path into the
  atmosphere.
- The candidate correctly answered both pole-name questions and the coronal
  mass ejection question. The numeric controls asked for duration, speed,
  altitude, and percentage absent from this selected capture; all were
  declined.
- Report hashes, attempt IDs, and counts are recorded in the
  [machine-readable aggregate](evidence/m8/answer-quality-v30-results.json).
  Raw reports remain in the ignored runtime workspace.
- The isolated loopback service ran with cloud features disabled and was
  stopped after the second run. No production catalog, config, or model
  settings changed.

Do not rerun v30 or tune against its exposed questions. Follow-up
evaluation-only changes add synthetic checks for distinct magnetic-field
relations, cause-language recall, and answers that combine adjacent
sentences. The full suite passes 531 tests; 53 optional web dependency tests
were skipped.

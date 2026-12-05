# M8 answer-quality v29 results

Status: the two approved paired runs completed; v29 failed and its holdout is
retired from tuning. Production behavior and runtime settings did not change.

- Approved holdout SHA-256:
  `44ca6f1d74b240637db67a009cb0fc3163843849f4343d8df5a60e6e1aca2da9`.
- Frozen candidate SHA-256:
  `6b9584c7d30a17316b3fe00a2a42c1226a9d904bf9364b9c6ed8c594b303b9fc`.
- In both runs, the candidate produced 5/8 correct supported answers and
  declined 3/4 unsupported numeric controls. It failed both the 7/8 positive
  gate and the all-controls-refused gate.
- The main errors were repeatable: the candidate refused the Venus day-length
  question, identified Mercury as both the shortest and longest day, and
  answered an unsupported Jupiter orbital-period question with the Jupiter
  day-length value. The approved text had a heading and multiple labeled rows
  in one paragraph, so the rows were not separated; the candidate also lacked
  a distinct relation profile for orbit duration versus day length.
- Strict FTS answered three supported definition/duration cases that the
  candidate also answered correctly. Candidate gains were Mars and the
  solar-day definition. No production code or defaults changed.
- Private report hashes, attempt IDs, and aggregate counts are in the
  [machine-readable results](evidence/m8/answer-quality-v29-results.json).
  Raw reports remain in the ignored runtime workspace.
- The local model service ran at `127.0.0.1:11437` with cloud features
  disabled and was stopped after the second run.

Synthetic regression coverage now separates labeled rows when a heading shares
their paragraph and rejects day-length rows as evidence for an orbital-period
question. The full repository suite passes 526 tests; 53 optional web dependency
tests were skipped. Do not rerun v29 or tune against its exposed questions.

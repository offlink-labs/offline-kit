# M8 answer-quality v28 results

Status: two approved paired runs completed; the candidate failed and v28 is
retired from tuning. Production behavior and runtime settings did not change.

- The exact-hash-approved holdout SHA-256 is
  `8e3a5e6b5a8ab22e513e1b699d4b4871b98e34edf88cf48f47ec22ecb009926e`;
  candidate SHA-256 is
  `41dfc3345e09b43603d28d74555506d65d163bd57eaad488d51a8008c9c5a899`.
- Both runs declined all 4/4 unsupported numeric controls, but produced only
  2/8 and 1/8 correct answers among the supported questions. The 7 correct
  refusals/answers in control accounting do not offset supported false
  refusals or incorrect answers.
- Failures included false refusals on Venus and Mars year lengths and the
  definition/reasons questions, Earth’s 365-day value substituted for Saturn,
  Neptune’s row confused with Uranus, and an unstable shortest-planet answer.
- The private report hashes, run IDs, and aggregate counts are in the
  [machine-readable result](evidence/m8/answer-quality-v28-results.json).
  Raw reports stay in the ignored runtime workspace.
- The evaluation ran against a loopback-only local endpoint with cloud
  features disabled. No production catalog, configuration, or model settings
  changed.

The evaluator defects are now being addressed with synthetic-only cases:
subject words such as “year” should not automatically be treated as requested
units, and labeled numeric rows must remain separate and bind to the named
subject. The exposed v28 holdout is not eligible for another run or tuning.

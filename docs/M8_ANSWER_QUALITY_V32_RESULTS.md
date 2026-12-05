# M8 answer-quality v32 results

Status: both approved paired runs completed; v32 failed the answer-quality and
no-regression gates and is retired from tuning. Production behavior and runtime
settings did not change.

- Approved manifest SHA-256:
  `c87c0c75336e1868aa1bc2735796cacb1578759b2488862e7114f589c20a9893`.
- Frozen candidate SHA-256:
  `5bd010995dea5f7acfad1d0ddde9ba11273449077697e551419bc7d064893bc0`.
- The two runs scored 4/8 and 5/8 correct supported answers, below 7/8. Both
  refused all 4/4 unsupported numeric controls.
- Both runs refused the supported viewing-position and lunar-eclipse questions.
  The lunar-eclipse answer regressed against strict FTS, which gave a
  source-supported effect answer. One run also returned an irrelevant response
  to “What is an eclipse?”; the other answered correctly. Both runs gave an
  incomplete reason for why lunar eclipses do not happen every month.
- V32 therefore fails both the positive threshold and no-regression gate. The
  exposed set is retired; do not rerun it or tune against its questions.
- Attempt IDs, report hashes, case review and catalog provenance are in the
  [machine-readable results](evidence/m8/answer-quality-v32-results.json),
  [answer review](evidence/m8/answer-quality-v32-answer-review.json), and
  [catalog record](evidence/m8/answer-quality-v32-catalog.json). Raw reports
  remain under the ignored runtime workspace.
- The isolated catalog contained only the selected 1,278-byte NASA Space Place
  article text. Both runs used `gemma3:1b` on the development Apple M5 through
  the temporary cloud-disabled loopback service at `127.0.0.1:11435`; it was
  stopped after the second run. No production catalog or configuration changed.

M8 remains open. The general context changes passed synthetic and full-suite
checks, but they did not meet real-question answer quality. The seven-day
target-M1 trial remains pending.

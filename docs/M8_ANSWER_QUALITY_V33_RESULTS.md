# M8 answer-quality v33 results

Status: both approved paired runs completed. V33 failed the positive-answer
gate and is retired from tuning. Production behavior, catalog and runtime
settings did not change.

- Approved manifest SHA-256:
  `2f308220c715b10cde6a4d72ed23d164854dd037c9751e6bbb7ec1ee3c24e6cd`.
- Source SHA-256:
  `0fcf668f7c6fee6ccd96ceedc8402754dde4be344587c7452b83d42e128610da`.
- Frozen candidate SHA-256:
  `bd492caa7bec51f075e51c74436fa779539e91c56f824da50b4a399547c0dd30`.
- Each run scored 4/8 correct supported answers, below the 7/8 threshold.
  Both declined all 4/4 unsupported numeric controls.
- The no-regression check passed: the validated selection retained all
  source-supported answers strict FTS had answered correctly. It also exposed
  wrong/incomplete candidate answers where strict FTS had refused, which count
  as positive-answer failures.
- Both runs answered the DSN definition, NASA's outgoing instruction lists,
  the weak radio-signal method, and the largest antenna diameter correctly.
  Both gave the wrong relation direction for information received by the
  antennas, repeated the question instead of explaining the purpose of global
  site spacing, refused the supported three equipment limits, and gave an
  incomplete data-processing sequence.
- The failed set is retired; do not rerun or tune against v33. Run IDs, report
  hashes, per-case review and catalog provenance are in the [machine-readable
  results](evidence/m8/answer-quality-v33-results.json), [answer
  review](evidence/m8/answer-quality-v33-answer-review.json), and [catalog
  record](evidence/m8/answer-quality-v33-catalog.json). Raw reports remain
  private under the ignored runtime workspace.
- The isolated catalog contained only the selected 1,734-byte NASA Space Place
  text. Both runs used `gemma3:1b` (`97558784bdc9`) with Ollama 0.40.16 on the
  development Apple M5, through a temporary `127.0.0.1:11435` listener with
  cloud features disabled. The listener was stopped after the second run.
  There were nine model answers per run; other cases were refused before
  generation. No production catalog or configuration changed.

M8 remains open at 40% (2/5 gates). The next candidate must address wrong
relation direction, tautological causal answers, incomplete multi-step answers,
and false refusals using invented fixtures only. Do not use v33 questions,
answers, or source wording for tuning. The seven-day target-M1 trial also
remains pending.

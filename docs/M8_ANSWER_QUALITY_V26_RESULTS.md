# M8 answer-quality v26 results

Status: complete for one approved paired run; candidate failed and v26 is
retired from tuning. No production retrieval, answer, model, or runtime
settings changed.

- Accepted holdout SHA-256: `1131837fd24ad552a916a3cf95495992a4f97c5b36e10e2c0453f636066d3cbf`.
- Source: the 1,677-byte selected NASA Space Place article text; source SHA-256
  `d60501b8b064b1597f7e594fbe3e1fd78943b1abb4a1b2e1cc20cb2121f7e83c`.
- Frozen candidate script SHA-256:
  `9b7fba6f06cb6d34ee2a595eaafd1c29c38b6b0263c49a2da5c9a0daf64743ad`.
- Isolated catalog SHA-256:
  `ff8ba8ae2ff7fa4e06d0205a7f9ccf5829c10f279638fc827b4c9728d48a0c73`;
  it contained only the approved source. Production data was untouched.
- Exactly one paired local run was reserved and completed. The second optional
  run was not used because this candidate failed before producing answers.
- Strict FTS: 11 retrieval refusals and one generation error; zero answers.
  Weighted RRF: seven retrieval refusals and five generation errors; zero
  answers. It failed the positive gate (0/8 against a 7/8 threshold). The four
  unsupported numeric controls were refused.
- Private report and attempt ledger remain under the ignored `runtime/` tree
  and `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/` respectively.
- The temporary Ollama daemon attempted two cloud metadata refreshes; both
  timed out. No model/content download occurred, and the daemon was stopped.

The selected content/questions are exposed and retired. Do not tune against
v26 or spend the remaining attempt on a modified candidate. Any new evaluation
requires another reviewed source and holdout, a frozen candidate, and fresh
exact-hash authorization. See the [holdout](M8_ANSWER_QUALITY_V26_HOLDOUT.md),
[source provenance](evidence/m8/nasa-spaceplace-aurora-v26-provenance.json),
[catalog record](evidence/m8/answer-quality-v26-catalog.json), and
[acceptance record](evidence/m8/answer-quality-v26-user-acceptance.json).
The aggregate outcome is also available as [machine-readable results](evidence/m8/answer-quality-v26-results.json).

Final local repository checks after the evaluator/doc updates: `python3 -m
unittest discover -s tests -v` passed 517 tests, `bash -n bootstrap.sh`
passed, and both `make plan` and `make content-plan PROFILE=starter` completed
without downloads. The sandbox-only test attempt could not bind the OAuth
callback; the same suite passed when run with local loopback access.

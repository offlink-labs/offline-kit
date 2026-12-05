# M8 answer-quality v20 results

Status: complete under exact-hash acceptance and exactly two authorized local
repeats. The comma-scope candidate is rejected for integration: it failed the
positive-answer and per-case no-regression gates.

## Inputs and execution

- Accepted holdout SHA-256:
  `9eb30d2d832d7189fe0789a76e62305529a1cd1e85f43afc7dcbdb280f39a77b`.
- Selected NASA text SHA-256:
  `bbcca3858134ce171a38fece6834974ceebca98811d70663addc8c3820d6d481`.
- Isolated one-source catalog SHA-256:
  `e5e83b6c107a32590cd201b496869350614fd3e7cbf12e766a2382fb74c3e6ae`.
- The acceptance predates catalog creation; source identity and hash were
  verified. See the [catalog preflight](evidence/m8/answer-quality-v20-catalog.json).
- Exactly two shared attempt slots were reserved and completed. Both are
  consumed; the ledger is at
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/9eb30d2d832d7189fe0789a76e62305529a1cd1e85f43afc7dcbdb280f39a77b.json`.
- Ollama 0.40.16 ran `gemma3:1b` on `127.0.0.1:11436` with cloud disabled.
  Source text went only to this loopback endpoint. The temporary listener was
  stopped afterward; the existing application listener on port 11434 remained
  running and untouched.
- Raw reports remain in ignored private runtime storage. Their hashes and
  attempt IDs are in the [machine-readable results](evidence/m8/answer-quality-v20-results.json).

## Findings

After paired validation, weighted RRF returned correct, source-supported
answers for 4/8 positives in repeat 1 and 5/8 in repeat 2, below the required
7/8 per repeat. It clearly declined all four unsupported controls in both
repeats. One control's status is `answered`, but its text explicitly says the
source does not state the requested inclination; it is counted as a clear
decline. The paired validator rejected two generated answers in repeat 1 and
one in repeat 2; it prevented an irrelevant radius answer and a miles-only
answer to a kilometers question from being counted as correct.

Strict FTS scored 4/8 and 3/8 correct positives. Weighted RRF improved on some
strict-FTS refusals, but regressed on the supported spacecraft-count question
in both repeats and on the average-distance question in repeat 1. That fails
the per-case no-regression gate even though the aggregate is higher in repeat
2. The four comma-delimited scope targets retrieved the relevant facts; three
were answered correctly, while the kilometers question was answered in miles
only.

**Decision:** reject v20 for integration and retire its exposed holdout from
tuning. The evaluation-only comma-boundary change remains unpromoted. Production
retrieval, answer validation, prompts, model selection, and settings were not
changed. This selected-text fixture does not test original HTML ingestion or
current lunar ephemeris data. See the [case-level review](evidence/m8/answer-quality-v20-answer-review.json).

The separate seven-day target-M1 trial remains open; an M5 evaluation does not
satisfy it. The next answer-quality evaluation needs a fresh, unexposed source
and holdout, and should address unit matching and supported-answer refusals.

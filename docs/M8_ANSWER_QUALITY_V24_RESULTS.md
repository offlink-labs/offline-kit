# M8 answer-quality v24 results

Status: complete after exact-hash acceptance and exactly two authorized local
repeats. The evaluation candidate failed the positive-answer gate and is
rejected for integration; the exposed holdout is retired from tuning.

## Inputs and execution

- Accepted holdout SHA-256:
  `8563a64f3c3e0d523f41895cd594a999b5900c4028ff56d2140b59d9fc0cbb9f`.
- Selected NWS text SHA-256:
  `bcceaae0d0de3f8c924036dde525a8a891221ab67eb1020d2643dcb75f4654b6`.
- Isolated one-source catalog SHA-256:
  `c358e249f69979a975b050165e4f3b31caf4f3414cb2011f1e8e0219717fa39e`.
- Acceptance predates the final catalog image; source identity and checksum
  passed preflight. See the [catalog record](evidence/m8/answer-quality-v24-catalog.json).
- Exactly two shared attempt slots were reserved and completed. The ledger is
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/8563a64f3c3e0d523f41895cd594a999b5900c4028ff56d2140b59d9fc0cbb9f.json`.
- Ollama 0.40.16 used the existing `gemma3:1b` model on temporary cloud-disabled
  loopback port `127.0.0.1:11436`. All source text was sent only to localhost.
  The temporary service was stopped; the service on port 11434 remained
  untouched. This run was on an M5, not the target M1.
- The two private reports generated 18 model answers total. Their attempt IDs
  and hashes are in the [machine-readable results](evidence/m8/answer-quality-v24-results.json).

## Findings

Weighted RRF with paired validation answered **5/8 expected positive points in
each repeat**, below the required 7/8. If AQ24-07 is credited for giving a
source-supported scan cadence despite asking for the expected completion
condition, the score would be 6/8, still below the gate. All four unsupported
numeric controls were declined in both runs without model calls.

The main relation failures were material: radial velocity was incompletely
described in one run and nonresponsively in the other; both runs reversed the
negative-phase direction and said “toward” instead of “away.” On AQ24-07, the
weighted lane refused and its validated strict-FTS fallback supplied the
4–6-minute cadence rather than the expected “after all elevation slices”
condition. The wording also allows a temporal interpretation, so this case is
ambiguous and is marked incorrect under the frozen expected point. The paired
validator rejected no answers and did not catch these relation issues.

The action guard added for the v23 magma-outcome failure was not exercised by
this radar holdout; v24 does not establish that the guard fixes that earlier
case. The one-source evaluation also does not validate raw HTML ingestion. See
the [case-level review](evidence/m8/answer-quality-v24-answer-review.json).

**Decision:** reject this candidate for integration and retire v24 from tuning.
Production retrieval, prompts, validation, and settings remain unchanged.
Strict-FTS fallback ran once in each repeat; unit repair did not run. The
seven-day target-M1 trial remains open. The next evaluation-only candidate now
guards relation polarity and distinguishes scan completion from cadence, but
it has not been evaluated. Another run requires a new unexposed source; the
previous one-source acquisition approval has been used.

# M8 answer-quality v18 results

Status: completed under the exact-hash acceptance; candidate rejected because
repeat 2 failed the supported-positive answer gate.

## Inputs and execution

- Accepted holdout SHA-256:
  `11fdb4f1bd0d7eb325b01e72eeae7e2031fdc373c2860a5afcbd7e04bc3015b4`.
- Selected-text source SHA-256:
  `ca9e6de8cd3f5d430428fce71e2abfd0ee0a3d1cae5b579cfc5fa72fbe059ed8`.
- Isolated one-source catalog SHA-256:
  `f112998132cc42ddc7a812bb39004470ad50ecd67c3319cd6d63f93f63a92fb2`.
- Candidate logic at freeze SHA-256:
  `3ece9231865c939d11da1cce64df1396bf2ede3f7781cd21259160a98a9ffcdf`.
- Exactly two repeats were authorized and completed. Both shared ledger slots
  are consumed:
  `/Volumes/OFFLINE-KIT/.offline-kit-m8-evaluation-ledger/11fdb4f1bd0d7eb325b01e72eeae7e2031fdc373c2860a5afcbd7e04bc3015b4.json`.
- Ollama 0.40.16 used local `gemma3:1b` on `127.0.0.1:11436` with cloud
  disabled. The temporary listener was stopped; the regular service on port
  11434 was left untouched.
- Raw reports remain private in ignored runtime storage. Their hashes and
  sanitized per-case outcomes are in the
  [machine-readable results](evidence/m8/answer-quality-v18-results.json).

## Findings

Weighted RRF answered 7/8 supported questions in each repeat. Manual review
scored the answers 7/8 in repeat 1 and 6/8 in repeat 2. It clearly declined all
4/4 unsupported numeric controls in both repeats. Strict FTS answered 5/8
supported cases and declined all four controls.

The main remaining false refusal was AQ18-03. The source supports a qualitative
answer that water-filled spaces begin at “a certain depth below the land
surface,” but the selector classified “at what depth” as a numeric request and
refused in both repeats. AQ18-01 also varied between runs: repeat 1 included
gravity, pressure and direction; repeat 2 only said that water occupies spaces
between rocks. That second answer omitted the requested direction and driving
forces.

The new polarity checks preserved the source-backed negative relations in
AQ18-02 and AQ18-05. AQ18-02 received a terse “No” in both repeats, while AQ18-05
correctly stated that not all confined aquifers produce artesian water. The
candidate failed the positive gate because repeat 2 scored 6/8, below the
7/8 minimum. See the [manual answer review](evidence/m8/answer-quality-v18-answer-review.json).

**Decision:** reject v18 for integration and retire this exposed holdout from
tuning. Production retrieval, validation, prompts, model and configuration
remain unchanged. Do not rerun v18; both authorized attempts are consumed.

The source is a 2,599-byte selected-text capture of a USGS page. Its original
HTML was not downloaded or hashed, and non-text media were excluded. This does
not test HTML ingestion or current local groundwater conditions. Evaluation
ran on the M5; the separate seven-day target-M1 trial remains pending.

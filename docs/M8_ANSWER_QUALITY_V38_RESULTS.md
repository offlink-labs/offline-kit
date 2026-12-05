# M8 answer-quality v38 results

**Status: failed the positive-answer and citation-completeness gates; v38 is retired from tuning.** No production retrieval, catalog, or runtime settings changed.

- Approved manifest SHA-256: `d223970fc1b42506f2f7559e99e2f1c1021ffbaef39b41a31147d2ac9fb40e21`.
- Source SHA-256: `85b58db099378984062c7aa0380be0deb099c2e5bd456020e66557378ff4373b` (1,856 bytes).
- Frozen candidate SHA-256: `f4748fdfebbb8ffb1a41f6e012012df11c1ea404108baad09950869bb5fee66b`.
- Evaluator harness SHA-256 after approved holdout and catalog allowlist updates: `41deb3761a9dae63f36ad76e9fa0f4ebc95e45fb42cb584a5e0cf2957e1cf39a`.
- Both paired runs scored **2/8 correct supported answers** and clearly declined all **4/4 unsupported numeric controls**. The positive-answer gate (7/8) failed.
- Cases 02 and 05 were correct in both runs. Cases 01 and 06 were false refusals; 03 and 04 were incorrect; 07 and 08 were incomplete. The same defects repeated in both runs.
- Citation-completeness failed: the incorrect/incomplete positive answers either selected irrelevant passages or cited contexts that did not support the full requested answer. Citations for cases 02 and 05 directly supported the correct answer.
- Strict FTS refused all 12 cases in both runs, so no correct strict-FTS answer was regressed. This does not offset the weighted candidate's low positive score.
- Both runs generated eight answers. The isolated catalog held only the approved 1,856-byte Python 3.13.18 `tempfile` capture. Evaluations used local `gemma3:1b` (`97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c`) with Ollama 0.40.16 on the development Apple M5 through a temporary cloud-disabled listener bound to `127.0.0.1:11435`; the listener was stopped after the second run.
- Run IDs, report hashes, manual case review, and catalog provenance are in [machine results](evidence/m8/answer-quality-v38-results.json), [answer review](evidence/m8/answer-quality-v38-answer-review.json), [catalog record](evidence/m8/answer-quality-v38-catalog.json), and [acceptance](evidence/m8/answer-quality-v38-user-acceptance.json). Raw reports remain private in the ignored runtime workspace.

The broad-retrieval gate remains open. M8 remains **40% (2/5 gates)**; the seven-day target-M1 trial is also open. The exposed source and holdout are retired from tuning.

# M8 answer-quality v36 results

**Status: failed the positive-answer gate; v36 is retired from tuning.** No production retrieval, catalog, or runtime settings changed.

- Approved manifest SHA-256: `b18239c1e71a4dda74ca27844c9738c4e0ccaa59be19c16617f3007ca4e3587f`.
- Source SHA-256: `2ad64345b46edd51b9e04823b2046ae967b9f372bb00479c7196a18d070022ea`.
- Frozen candidate SHA-256: `d39379e2d5bac64950ed0dd8963d65220bcfeeb896740cab052667dc930e5d0f`.
- Evaluator harness SHA-256 after approved holdout and catalog allowlist entries: `aa78d54c11614a53f11960be11cc13d5d38709706bcbc5d984f76d571fded409`.
- Both runs scored 4/8 correct supported answers and declined all 4/4 unsupported numeric-limit controls. The positive-answer gate (7/8) failed.
- Cases 03, 06, 07, and 08 were correct in both runs with relevant source citations. Cases 01, 02, 04, and 05 were false refusals in both runs.
- Strict FTS refused all twelve cases in both runs, so no correct strict-FTS answer regressed. The citation-completeness gate passed on manual review of the claims actually made and their cited excerpts.
- Each run generated five model answers. Case 11's generated sentence explicitly said the source does not state a recursion-depth maximum; it was counted as a correct refusal even though the evaluator status was `answered`.
- The isolated catalog contained only the 1,367-byte approved Python 3.13.18 pathlib capture. Both runs used local `gemma3:1b` (`97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c`) with Ollama 0.40.16 on the development Apple M5 through a temporary cloud-disabled listener at `127.0.0.1:11435`. The listener was stopped after the second run.
- Run IDs, report hashes, answer review and catalog provenance are recorded in [machine results](evidence/m8/answer-quality-v36-results.json), [manual review](evidence/m8/answer-quality-v36-answer-review.json), [catalog record](evidence/m8/answer-quality-v36-catalog.json), and [approval](evidence/m8/answer-quality-v36-user-acceptance.json). Raw reports remain private in the ignored runtime workspace.

The result confirms the broad-retrieval gate remains open. M8 remains 40% (2/5 gates); the seven-day target-M1 trial is also still open.

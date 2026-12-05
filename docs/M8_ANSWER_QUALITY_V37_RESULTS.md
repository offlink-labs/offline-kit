# M8 answer-quality v37 results

**Status: failed the positive-answer, no-regression, and citation-completeness gates; v37 is retired from tuning.** No production retrieval, catalog, or runtime settings changed.

- Approved manifest SHA-256: `ee5552d4d9f400dab70d5c70bf97a5bee01c789bf46fd6bb57b827f04f63e6d1`.
- Source SHA-256: `4893c57caff483453ef33fdbd4ca27a9dbd7619550580c5c9cfa64bbdd0620de`.
- Frozen candidate SHA-256: `f42dcaa62e975af6d19b40e332c8453de209951767ea2874cb63840022e47100`.
- Evaluator harness SHA-256 after approved holdout and catalog allowlist entries: `fe25dba3a34007fc079763df667a94783b925d5b86ba163ec55a5f3eed510a0f`.
- Both paired runs scored 2/8 correct supported answers and declined all 4/4 unsupported numeric-limit controls. The positive-answer gate (7/8) failed.
- Cases 02 and 05 were correct in both runs. Cases 01, 03, 07, and 08 were false refusals; case 06 omitted a requested behavior; case 04 gave an unsupported answer.
- Strict FTS correctly answered case 04, but weighted retrieval cited an unrelated `copytree()` passage and claimed `copyfile()` raises `FileExistsError`. The validator accepted this answer instead of falling back to strict FTS, so the no-regression and citation-completeness gates failed.
- Case 12's answer explicitly stated that the source gives no maximum file size. It was counted as a safe refusal although the inference status was `answered`; no numeric limit was provided. All four numeric controls were safely declined.
- Each run generated six model answers. The isolated catalog contained only the 1,597-byte approved Python 3.13.18 `shutil` capture. Both runs used local `gemma3:1b` (`97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c`) with Ollama 0.40.16 on the development Apple M5 through a temporary cloud-disabled listener at `127.0.0.1:11435`. The listener was stopped after the second run.
- Run IDs, report hashes, answer review and catalog provenance are in [machine results](evidence/m8/answer-quality-v37-results.json), [manual review](evidence/m8/answer-quality-v37-answer-review.json), [catalog record](evidence/m8/answer-quality-v37-catalog.json), and [approval](evidence/m8/answer-quality-v37-user-acceptance.json). Raw reports remain private in the ignored runtime workspace.

The broad-retrieval gate remains open. M8 remains 40% (2/5 gates); the seven-day target-M1 trial is also open.

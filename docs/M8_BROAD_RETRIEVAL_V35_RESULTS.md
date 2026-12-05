# M8 broad retrieval v35 results

Status: both approved paired runs completed. V35 failed the positive-answer and citation-completeness gates and is retired from tuning. No production retrieval, catalog, or runtime settings changed.

- Approved manifest SHA-256: `d3ba15cd782ec17354028cdb583a7582cec06e022c2095aa29b0c64bfb7a43fc`.
- Source SHA-256: `dca643d76c18dd9bfc1ca285876140df98704928a89dbac99fd34faf7503ccfe`.
- Frozen candidate SHA-256: `7a529971358a050e64442f392b16ed1ebd61e47e3f3e665b0766fca684c65601`.
- Both runs scored 4/8 correct supported answers, below the 7/8 gate. Both declined all 4/4 unsupported numeric-limit controls.
- The citation-completeness gate failed: case 01 omitted the `QUOTE_NONNUMERIC` exception and its selected context did not support the conversion claim; case 05 answered only “No” with unrelated context. Both also false-refused case 04, and both refused the supported line-number definition in case 06.
- Correct strict-FTS answers for cases 03 and 08 were preserved, so the no-regression gate passed.
- Each run made eight model generations; four unsupported controls and two supported cases were refused before generation. The isolated catalog contained only the 1,906-byte selected Python 3.13 CSV text. Both runs used `gemma3:1b` (`97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c`) with Ollama 0.40.16 on the development Apple M5 through a temporary localhost listener with cloud features disabled. The listener was stopped after the second run.
- Run IDs, report hashes, case review and catalog provenance are in [machine results](evidence/m8/answer-quality-v35-results.json), [answer review](evidence/m8/answer-quality-v35-answer-review.json), and [catalog record](evidence/m8/answer-quality-v35-catalog.json). Raw reports remain private in the ignored runtime workspace.

Do not tune on v35 questions or source wording. The errors point to general synthetic follow-up areas: multi-part answer completeness, matching yes/no answers with their requested explanation, and robust retrieval for identifiers/underscored API names. Another real evaluation needs invented regression fixtures, a frozen candidate, a fresh source/holdout, and exact-hash approval. The broad retrieval gate remains open. M8 remains 40% (2/5 gates); the seven-day target-M1 trial also remains open.

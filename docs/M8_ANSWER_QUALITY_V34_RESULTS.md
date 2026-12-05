# M8 answer-quality v34 results

Status: both approved paired runs passed this bounded answer-quality evaluation. The exposed holdout is retired from tuning. The evaluation-only candidate has not been promoted to production, and M8 remains open.

- Approved manifest SHA-256: `01cfee2187c7038130611508f6c334282bea5ce23174496a1eb539b8ddc60f79`.
- Source SHA-256: `c16cf395a2e332a3f5259b3f83410cb5c74773e96a43097bea24a77c4a49f502`.
- Frozen candidate SHA-256: `71c5961733c964f6f75705ec27193ba78582606e2ca60428e2581d3afc5549ed`.
- Each run scored 7/8 correct supported answers, met the 7/8 threshold, and declined all 4/4 unsupported numeric controls. Citations supported the accepted answers.
- Case 04 failed in both runs: the first gave an unrelated optical-flaw answer; the second refused the supported light-gathering question. Strict FTS also refused this case. The candidate preserved all four correct strict-FTS answers, so the no-regression gate passed.
- Case 02's frozen expected-answer wording is imprecise (“lighter” and “perfectly smooth”). Both generated answers instead gave the article-supported reason that large near-perfect mirrors are easier to make than large near-perfect lenses; run 1 also gave the cleaning/polishing advantage. Both answers were scored against the selected source.
- The isolated catalog contained only the selected 1,984-byte NASA Space Place text. Both runs used `gemma3:1b` (`97558784bdc9`) with Ollama 0.40.16 on the development Apple M5 through a temporary `127.0.0.1:11435` listener with cloud features disabled. There were 12 generation requests per run. The listener was stopped after run 2; production catalog and runtime settings did not change.
- Run IDs, report hashes, detailed case review and catalog provenance are in [machine-readable results](evidence/m8/answer-quality-v34-results.json), [answer review](evidence/m8/answer-quality-v34-answer-review.json), and [catalog record](evidence/m8/answer-quality-v34-catalog.json). Raw answer reports remain private under the ignored runtime workspace.

This evaluation does not close the separate 24-case retrieval-coverage review, everyday-use observation, or seven-day target-M1 trial. M8 remains at 40% (2/5 gates). The exposed v34 questions and source are retired from tuning.

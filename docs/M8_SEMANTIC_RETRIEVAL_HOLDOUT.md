# M8 semantic retrieval holdout

Frozen on 2026-11-15 before any retrieval or model probes on these questions.
The cases are in [semantic-retrieval-holdout.json](evidence/m8/semantic-retrieval-holdout.json),
SHA-256 `6088dec48d169912c4fdb80331632f451599dff1813123d8a64bff040078b1a4`.

The set contains eight answerable paraphrases across Python function-call
semantics, an emergency-list radio item, and a *Pride and Prejudice* passage;
four controls ask for details the indexed sources do not provide. Source
hashes and expected passage anchors are recorded in the JSON. The FEMA item is
scored only as a description of the stored page, not as current preparedness
guidance.

The user accepted all 12 reference targets before retrieval scoring on
2026-11-15; see the [review record](evidence/m8/semantic-retrieval-holdout-review.json).
No vector search, FTS comparison, answer generation, or tuning had been run
against these questions before review. The model capability smoke test used
unrelated synthetic sentences only. Compare FTS and a disposable vector index
under the same chunk and context limits. This stage scores retrieved source
support and control handling only; it does not authorize changing Chat defaults
or the production refusal path.

After review, this set was also used for a question-only rewrite diagnostic;
see [diagnostic results](M8_RETRIEVAL_DIAGNOSTIC_RESULTS.md). It is now exposed
and must not be reused to select or tune another retrieval candidate. Freeze a
new, independently reviewed holdout before any further candidate comparison.

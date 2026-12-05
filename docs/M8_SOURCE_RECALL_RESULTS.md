# M8 independent source-recall retrieval experiment — 2026-11-15

## Outcome

Rejected. The user approved all 12 references before scoring. The candidate put
all **8/8** expected sources into its four-passage context, but exact reviewed
anchors appeared for only **6/8** answerable cases. This misses the required
8/8 anchor gate. All four unsupported controls also retrieved related source
material; refusal behavior was not evaluated. No answers were generated.

Do not tune against this exposed holdout. Broad retrieval remains unresolved;
M8 is not complete.

## Candidate and setup

The disposable prototype independently ranked source candidates using semantic
and IDF-weighted lexical signals, unioned those source lists, then fused lexical
and semantic passage rankings within the union. It contains no per-question
aliases or source-specific rules. RRF used `k=60`; the candidate selected up to
eight sources and 50 passage candidates, then returned at most four passages
within the existing 6,000-character bound.

The exact prototype and its synthetic test are preserved in
[the prototype directory](evidence/m8/prototypes/independent_source_recall.py).
Synthetic checks passed for lexical source recall despite a semantic decoy,
bounded fusion, normalization, vector dimension/count guards, and empty lexical
matches failing closed. No M8 holdout was used during those checks.

Scoring used the read-only catalog snapshot with SHA-256
`986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064` (2,150
passages) and staged `all-minilm:l6-v2` (manifest digest
`1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef`). The
cloud-disabled Ollama 0.40.15 listener was bound to `127.0.0.1:11435` and
stopped after the run. Embedding took 9.015 seconds on the development M5. No
downloads or external network requests occurred. This is not M1 evidence.

The [frozen holdout](evidence/m8/independent-source-recall-holdout.json),
[user review](evidence/m8/independent-source-recall-holdout-review.json), and
[aggregate results](evidence/m8/independent-source-recall-results.json) bind
the references, source/catalog hashes, candidate, configuration baseline, and
case-level outcomes. Production code, runtime settings, default model, and
refusal path remain unchanged. Because retrieval failed, no answer or refusal
evaluation followed.

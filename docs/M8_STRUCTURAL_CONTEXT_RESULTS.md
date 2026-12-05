# M8 structural context retrieval experiment — 2026-11-15

## Outcome

Rejected. The user accepted all 12 references before scoring. The candidate
retrieved all **8/8** expected sources but put exact reviewed anchors in only
**6/8** answerable contexts, below the 8/8 gate. All four unsupported controls
also returned related source material. No answers were generated and refusal
behavior was not evaluated.

The holdout is exposed and closed to tuning. Broad retrieval remains unresolved;
M8 is still open.

## Method and evidence

This disposable candidate attached verbatim API headings, numbered headings,
chapter headings, and PDF page markers to the following source paragraph for
lexical and semantic ranking. It independently unioned semantic and IDF-weighted
lexical source shortlists, then used passage-level RRF (`k=60`). It selected up
to eight sources, 50 passage candidates, and four context passages within the
existing 6,000-character limit. Context output included only labels and passage
text extracted from the indexed source; it did not synthesize evidence.

Synthetic checks passed for API/chapter/page heading attachment, verbatim
source preservation, heading-aware lexical ranking, and empty lexical matches
failing closed. The exact prototype and standalone check are preserved in
[evidence prototypes](evidence/m8/prototypes/structural_context_retrieval.py).

Scoring used the read-only catalog snapshot with SHA-256
`986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064` (1,720
structurally bounded passages) and staged `all-minilm:l6-v2` (manifest digest
`1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef`). A
cloud-disabled Ollama 0.40.15 listener was bound only to `127.0.0.1:11435` and
stopped after the run. Embedding took 8.700 seconds on the development M5. No
downloads or external network requests occurred. This is not M1 evidence.

The [frozen holdout](evidence/m8/structural-context-holdout.json),
[user review](evidence/m8/structural-context-holdout-review.json), and
[aggregate results](evidence/m8/structural-context-results.json) bind the
references, hashes, prototype and case-level outcomes. Production code, runtime
settings, default model and refusal path did not change. Retrieval failed, so no
answer or refusal evaluation followed.

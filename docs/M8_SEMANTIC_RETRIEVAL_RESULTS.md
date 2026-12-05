# M8 semantic retrieval evaluation

**Outcome: exploratory candidate rejected; no production integration.**
Evaluation ran on the development M5 with the approved frozen target set and
then on the already exposed 24-case development set. No Chat answer generation
was used. Runtime settings, default chat model, refusal path and production
code remain unchanged.

## Fresh reviewed holdout

The 12-case semantic holdout was frozen and accepted by the user before any
retrieval scoring; its SHA-256 and approval are recorded in the
[holdout](evidence/m8/semantic-retrieval-holdout.json) and
[review record](evidence/m8/semantic-retrieval-holdout-review.json). A
disposable vector index used the approved `all-minilm:l6-v2` embedder (384
dimensions) over the existing catalog's 344 chunks. Under the existing limit
of four chunks and 6,000 context characters:

| Measure | Result | Gate |
| --- | ---: | ---: |
| Answerable target source present in vector top four | 7/8 | 8/8 |
| Exact expected passage anchor in vector top four | 4/8 | 8/8 |
| FTS exact expected passage anchor | 0/8 | diagnostic baseline |
| Unsupported controls whose related source ranked in vector top four | 4/4 | Diagnostic only |
| Unsupported control answers generated | 0 | Retrieval-only evaluation |

Finding a related source did not establish that it contained the requested
detail: every unsupported control ranked its related source, so similarity
alone is insufficient evidence for answering or refusing. The candidate missed
the Pride passage and returned neighboring passages for several otherwise
correct source hits. It failed the exact-passage acceptance gate and was not
integrated. The full raw report with excerpts and local paths remains in the
ignored runtime evidence directory; the tracked record contains aggregate
metrics only.

## Exposed development-set chunking probe

To test whether source-aware segmentation addressed neighboring-chunk misses,
a generic structure-aware chunker was evaluated on the already exposed 24-case
M8 development set. This is development evidence, not a blind acceptance run.
It built 2,075 chunks (11,289,762-byte index) in 8.64 seconds on the M5, versus
344 chunks (2,140,755-byte index) in 3.27 seconds for the initial character
chunking pass. On the 19 answerable development cases, the structure-aware
vector index retrieved the expected source within four chunks for 17/19 and an
exact expected passage anchor for 12/19. Existing FTS retrieved the expected
anchor for 18/19. The vector probe also ranked a related source for 2/5
unsupported controls; no answers were generated. The chunking change therefore
did not improve this development baseline and costs more index space/build
time. It is rejected as an integration candidate.

## Decision and next experiment

Do not enable semantic indexing, change Chat defaults, alter refusals, or
change runtime configuration from these results. Preserve the model as an
evaluation-only staged asset. The next retrieval experiment should use a
separately reviewed, untouched holdout and compare a hybrid ranker with exact
source-anchor verification, while keeping answer generation and Chat settings
out of scope. Review target references before scoring. Any production change
requires a separate implementation proposal and acceptance evidence.

Machine-readable aggregate: [semantic retrieval results](evidence/m8/semantic-retrieval-results.json).
Embedder identity and checksums: [candidate record](evidence/m8/semantic-embedder-candidate.json).

The next [reviewed hybrid experiment](M8_SEMANTIC_HYBRID_RESULTS.md) used a
new 12-case holdout, but the lexical candidate list was empty and RRF therefore
reduced to vector-only ranking. It reached 7/8 exact anchors and was not
integrated. A genuinely contributing hybrid ranker and new reviewed holdout
remain future work.

# M8 source-first structural retrieval experiment — 2026-11-15

## Outcome

The user reviewed and accepted all 12 references before scoring. The disposable
candidate retrieved the expected source in **8/8** answerable top-four contexts,
but the exact reviewed anchor in only **5/8**. It failed the 8/8 gate. All four
unsupported controls also ranked a related source; no answers were generated.
The candidate was rejected and not integrated.

## Method

The prototype ranked files by their strongest paragraph/page-bounded semantic
passage, retained eight candidate files, then fused OR-FTS and vector passage
rankings with RRF (`k=60`). It used the staged `all-minilm:l6-v2` 384-dimensional
embedder, a 50-item limit per passage ranking, a four-passage context and the
existing 6,000-character bound. The disposable catalog copy matched its source
hash. Passage segmentation and all eight anchor/source-hash preflights passed.

The embedder ran on an isolated listener bound to `127.0.0.1:11435`, pointed at
the staged SSD model store with Ollama cloud disabled. The existing listener was
left untouched; the isolated listener was stopped after the run. Production
code, catalog, runtime settings, default model and refusal path did not change.
No downloads, Chat generations or answer/refusal checks occurred.

| Measure | Result |
| --- | ---: |
| Structurally bounded passages indexed | 2,150 |
| Document embedding time on M5 | 8.612 seconds |
| Answerable target source in top four | 8/8 |
| Exact reviewed anchor in top four | 5/8 |
| Existing production FTS exact anchors | 0/8 |
| Unsupported controls with related source in candidate top four | 4/4 |
| Unsupported controls with related source in production FTS context | 1/4 |
| Answers generated | 0 |

The [frozen reviewed holdout](evidence/m8/semantic-structure-holdout.json),
[review record](evidence/m8/semantic-structure-holdout-review.json), and
[aggregate result](evidence/m8/semantic-structure-results.json) bind the run.
The failed set is now exposed and must not be used for further tuning. Any new
candidate needs a different user-reviewed holdout before scoring.

## Three-way fusion follow-up — 2026-11-15

The user reviewed all 12 new references before scoring. A disposable candidate
fused shortlist-scoped OR-FTS, semantic passages and the unchanged strict
production-FTS context passages with RRF (`k=60`). It found the expected source
in **8/8** answerable top-four contexts, but the exact reviewed anchor in only
**4/8 (50%)**, below the 8/8 gate. It retrieved a related source for **3/4**
unsupported controls. The production FTS baseline had exact anchors for 2/8 and
related sources for 0/4 controls. No answers were generated, so this run did not
test refusal behavior. The candidate was rejected; its exposed holdout must not
be reused for tuning.

The 2,150 paragraph/page-bounded passages were embedded with the already staged
`all-minilm:l6-v2` model. RRF used up to 50 candidates from each ranking, an
eight-source semantic shortlist, four final passages, and the existing 6,000
character context limit. Embedding took 7.672 seconds on the development M5.
The local, cloud-disabled Ollama listener was bound to `127.0.0.1:11435` and
stopped after the run. No download or production change occurred; runtime
configuration, default model and refusal path remain unchanged. This is not M1
evidence. See the [reviewed holdout](evidence/m8/semantic-three-way-holdout.json),
[review record](evidence/m8/semantic-three-way-holdout-review.json), and
[bound result](evidence/m8/semantic-three-way-results.json).

## Three-way fusion fresh replication — 2026-11-15

After the user accepted eight new answerable references and four unsupported
controls, the **same prototype byte-for-byte** was scored once on a distinct
holdout. It found **7/8** expected sources and **5/8** exact anchors, below the
8/8 gate. It retrieved related material for all **4/4** unsupported controls.
The strict production FTS baseline supplied 0/8 exact anchors and related
material for 1/4 controls. This replication confirms the candidate remains
rejected; it does not authorize generation or validate refusal behavior. No
production code, configuration or default changed. The holdout and results are
now exposed and must not be used for tuning. See the
[frozen holdout](evidence/m8/fresh-retrieval-holdout.json),
[review record](evidence/m8/fresh-retrieval-holdout-review.json), and
[aggregate results](evidence/m8/fresh-retrieval-results.json). The run used the
cloud-disabled local embedder on `127.0.0.1:11435`; the temporary listener was
stopped afterward. This is M5 evidence, not an M1 trial.

## Shortlist-scoped lexical reranker replication

After correcting the prototype so its OR-FTS top-50 limit is applied only after
filtering to the semantic source shortlist, a second user-reviewed holdout
scored **7/8 exact anchors (87.5%)**. The candidate therefore remains below the
90% acceptance gate. It found all eight target sources; production FTS supplied
one exact anchor. All four unsupported controls still retrieved a related
source from the candidate, while existing FTS returned a related source for
one. No answers were generated. The candidate was not integrated, and this
second holdout is also exposed. See its [frozen targets](evidence/m8/semantic-source-scope-holdout.json),
[review](evidence/m8/semantic-source-scope-holdout-review.json), and
[aggregate results](evidence/m8/semantic-source-scope-results.json).

The lexical shortlist correction is a general retrieval-stage fix, not a
content-specific rule. This result still does not qualify the candidate for
answer/refusal evaluation; a future candidate requires a new reviewed holdout.

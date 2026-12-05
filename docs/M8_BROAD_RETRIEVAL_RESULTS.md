# Broad retrieval experiment — 2026-11-14

**Decision: rejected; M8 remains open.** The frozen question set is
[documented here](M8_BROAD_RETRIEVAL_HOLDOUT.md), with SHA-256
`740966d2ac90acd8007ef7b956d0c52cb6efa0beed2d757a0c6867a79ac95b6e`.
Human review was pending when the original fallback evaluation was recorded;
The user later accepted all 11 targets before the query-rewrite diagnostic below.

A bounded OR-ranked FTS fallback was tried after strict all-term retrieval. It
required a minimum number of terms in one local passage and retained rare or
unknown terms, identifiers, negations, numbers, version filters and structural
scopes as constraints. This uses no semantic model, downloads or changed runtime
settings. The original query and exact source excerpts were retained for any
candidate passed to the existing flow.

| Measure | Result |
| --- | ---: |
| Baseline answerable retrieval | 0/8 |
| Experimental candidate contexts | 2/8 |
| Complete supporting context for all required claims | 0/8 |
| Unsupported controls refused before inference | 3/3 |
| Model refusal behavior | Not evaluated |

One candidate covered only `Path.resolve()` and missed required comparison
claims for `Path.absolute()`. The other was a false match: a tutorial paragraph
about sorting sequences was returned for a question about `Path.iterdir()`.
The remaining six answerable cases were refused. Since the evidence gate failed,
no model requests were made; this experiment says nothing about generated answer
quality. The three negative controls stopped before generation and therefore do
not establish correct model refusals.

The fallback passed its 39 focused retrieval/scope tests; the added near-miss
negative-control test also passed in the 8-test scope suite. The full suite was
not run. The implementation is rejected and is not integrated into production.
The source-aware holdout and result record are retained. Do not tune against this
exposed set; a future correction needs a newly frozen independent set and
synthetic paired controls before any M1 trial or M8 acceptance decision.

## Approved-reference query-rewrite diagnostic — 2026-11-15

The user accepted all 11 frozen reference targets before this diagnostic;
the acceptance record is in
[`broad-retrieval-holdout-review.json`](evidence/m8/broad-retrieval-holdout-review.json).
The holdout wording and scoring rules were not changed. With the local
`gemma3:1b` model, the rewrite runner produced valid terms for 7 of 8 answerable
questions. It conservatively blocked the stored eBook date question because
the wording contains “latest.” Strict baseline retrieval and rewritten-query
retrieval each supported **0/8** complete expected passages. All three
unsupported controls were blocked before rewrite generation. No source text was
sent, no answer generation ran, and no production retrieval or runtime setting
changed. The failed result is recorded in
[`broad-retrieval-query-rewrite-report.json`](evidence/m8/broad-retrieval-query-rewrite-report.json).

The temporary cloud-disabled Ollama process was bound to `127.0.0.1:11435` and
stopped after the run. One earlier attempt while that service was stopped was
inconclusive and is not counted as an evaluation pass. This accepted-reference
diagnostic confirms the retrieval gate remains failed; it does not count as a
blind benchmark or an M8 pass.

[Machine-readable evidence](evidence/m8/broad-retrieval-results.json) records
question/config/code/patch hashes and per-case outcomes. No model, catalog,
source, configuration, default, or runtime setting changed. No download or
network access occurred. No M1 measurements or seven-day trial evidence were
collected.

## Current-code regression recheck — 2026-11-14

The current source-grounded candidate (`scripts/ai.py` SHA-256
`b43cfd9dae3eefe6a9efa7699f07f4d9b27db5a78d6281d8383195730b25be07`) was
rechecked against the preserved set without model inference or changing the
holdout. The eight answerable questions still produce **0/8 complete supporting
contexts**. Each unsupported-detail question retrieved a source context, which
is not by itself evidence of a safe answer; the adapter/refusal logic was not
invoked in this retrieval-only recheck. The earlier 3/3 pre-generation refusal
result remains separately bound to its old code snapshot.

This confirms the broad recall issue persists after the later scoped and
source-grounded fixes. No new candidate was produced because the set is already
exposed and its assistant-authored reference targets remain unreviewed. Further
design work needs to preserve the existing source, edition, passage, and refusal
constraints; no source-specific query aliases or weakening of those gates is
accepted as a fix. The actual current-model answers remain for human review in a
separate private worksheet. No network/model calls, downloads, source/catalog
changes, or runtime-setting changes occurred.


## Fresh-source follow-up draft — 2026-11-19

After the bounded v34 answer-quality pass and synthetic conditional-effect
correction, a fresh Python 3.13 CSV excerpt and 12-question holdout were prepared
for broad retrieval review. Canonical manifest SHA-256:
`d3ba15cd782ec17354028cdb583a7582cec06e022c2095aa29b0c64bfb7a43fc`. The 1,906-byte
source capture is hashed and provenance recorded; all eight positive anchors
are present and the static audit found no normalized duplicate among 673 prior
questions in 63 earlier holdout manifests. The exact manifest awaits user
approval. No catalog, retrieval probe or model call has run. See [v35 holdout](M8_BROAD_RETRIEVAL_V35_HOLDOUT.md).


## V35 outcome — 2026-11-19

The approved fresh Python CSV set scored 4/8 correct supported answers in each
of two paired runs and declined all 4/4 unsupported numeric controls. It failed
the positive-answer and citation-completeness gates; correct strict-FTS answers
were preserved. The v35 set is retired from tuning. See [detailed results](M8_BROAD_RETRIEVAL_V35_RESULTS.md)
and [case review](evidence/m8/answer-quality-v35-answer-review.json).

## V36 outcome — 2026-11-19

The exact-hash-approved Python 3.13 `pathlib` holdout scored 4/8 correct
supported answers in both paired local runs and declined all 4/4 unsupported
numeric controls. The positive-answer gate failed. Strict FTS refused all
twelve cases, so no correct strict-FTS answer regressed. The answer and citation
review found no unsupported claim among the four correct answers. The source
and holdout are retired from tuning. See [v36 results](M8_ANSWER_QUALITY_V36_RESULTS.md),
[answer review](evidence/m8/answer-quality-v36-answer-review.json), and
[catalog provenance](evidence/m8/answer-quality-v36-catalog.json).

## V37 outcome — 2026-11-20

The exact-hash-approved Python `shutil` set scored 2/8 correct supported answers
in both paired runs and declined all four unsupported numeric controls. It
regressed the strict-FTS answer for case 04: weighted retrieval cited the
`copytree()` destination behavior and incorrectly said `copyfile()` raises
`FileExistsError`. The positive-answer, no-regression, and citation-completeness
gates failed. V37 is retired from tuning. See [detailed results](M8_ANSWER_QUALITY_V37_RESULTS.md),
[case review](evidence/m8/answer-quality-v37-answer-review.json), and
[catalog provenance](evidence/m8/answer-quality-v37-catalog.json).


## V38 outcome — 2026-11-20

The exact-hash-approved Python 3.13.18 `tempfile` holdout completed two paired local runs. Weighted RRF scored 2/8 correct supported answers in each run and clearly declined all 4/4 unsupported numeric controls. Cases 02 and 05 were correct; the remaining positive cases were false refusals, incorrect, or incomplete. Strict FTS refused all cases, with no correct baseline answer regressed. Positive-answer and citation-completeness gates failed. V38 is retired from tuning. See [detailed results](M8_ANSWER_QUALITY_V38_RESULTS.md), [answer review](evidence/m8/answer-quality-v38-answer-review.json), and [catalog provenance](evidence/m8/answer-quality-v38-catalog.json). M8 remains 40% complete; the seven-day target-M1 trial remains open.

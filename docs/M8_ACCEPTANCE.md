# M8 acceptance worksheet

**Status: in progress; acceptance failed/pending.** The development-M5 run is
recorded in [M8_RESULTS.md](M8_RESULTS.md). The [synthesis investigation](M8_SYNTHESIS_INVESTIGATION.md)
preserves synthesized answers and runtime settings; repeat evaluations still fail
quality. The user approved the reference targets and stored-edition scope on
2026-11-14, including M8-12 and M8-21; see [approval evidence](evidence/m8/human-reference-approval.json).
The current 24-case candidate is human-reviewed and accepted; the seven-day M1
trial remains pending. Review identity and scope are recorded in
[human-answer review evidence](evidence/m8/human-answer-review.json).

The exact-hash-approved v35 Python CSV set scored 4/8 correct supported
answers in both runs and declined all four unsupported numeric controls. It
failed positive-answer and citation-completeness gates, though correct strict-FTS
answers were preserved. V35 is retired from tuning. See [results](M8_BROAD_RETRIEVAL_V35_RESULTS.md)
and [answer review](evidence/m8/answer-quality-v35-answer-review.json).

The latest exact-hash-approved v38 Python tempfile set scored 2/8 correct supported answers in both runs and declined all 4/4 unsupported numeric controls. It failed the positive-answer and citation-completeness gates; strict FTS refused all cases, so no correct baseline answer regressed. V38 is retired from tuning. See [results](M8_ANSWER_QUALITY_V38_RESULTS.md) and [answer review](evidence/m8/answer-quality-v38-answer-review.json). M8 remains 40% (2/5 gates); the seven-day target-M1 trial remains pending.

The latest exact-hash-approved v36 Python pathlib set scored 4/8 correct
supported answers in both runs and declined all 4/4 unsupported numeric
controls. The positive-answer gate failed; strict FTS had no correct answers to
regress. V36 is retired from tuning. See [results](M8_ANSWER_QUALITY_V36_RESULTS.md)
and [answer review](evidence/m8/answer-quality-v36-answer-review.json).

The latest v37 Python shutil set scored 2/8 correct supported answers in both
runs and declined all 4/4 unsupported numeric controls. It regressed a correct
strict-FTS answer and cited unrelated context, so the positive-answer,
no-regression, and citation-completeness gates failed. V37 is retired; see
[results](M8_ANSWER_QUALITY_V37_RESULTS.md) and [answer review](evidence/m8/answer-quality-v37-answer-review.json).

After v34, a synthetic-only conditional-effect validator follow-up passed
24/24 focused checks and the full 541-test suite (one skip). It was not run
against a real source or holdout and does not close any real-answer or broad
retrieval gate. Candidate SHA-256 is
`7a529971358a050e64442f392b16ed1ebd61e47e3f3e665b0766fca684c65601`.

The newest evaluation, v34, scored 7/8 correct supported answers in each of
two approved runs, declined all four unsupported numeric controls, and preserved
all correct strict-FTS answers. Its bounded evaluation gates passed. Case 04
remained unsupported by the candidate in both runs (an irrelevant answer, then
a refusal). The exposed holdout is retired; broader retrieval coverage and the
seven-day target-M1 trial remain pending. See [v34 results](M8_ANSWER_QUALITY_V34_RESULTS.md),
[holdout](M8_ANSWER_QUALITY_V34_HOLDOUT.md), and [answer review](evidence/m8/answer-quality-v34-answer-review.json).

The newest evaluation, v33, scored 4/8 correct supported answers in both
approved runs and declined all 4/4 unsupported numeric controls. The
no-regression check passed, but the positive-answer threshold failed. V33 is
retired from tuning; see [results](M8_ANSWER_QUALITY_V33_RESULTS.md),
[holdout](M8_ANSWER_QUALITY_V33_HOLDOUT.md), and [answer review](evidence/m8/answer-quality-v33-answer-review.json).

The newest evaluation, v30, used a fresh NASA Space Place source and the
approved exact-hash 12-case set. It scored 4/8 correct supported answers and
refused 4/4 numeric controls in both runs, but failed positive-answer and
no-regression gates. The candidate and exposed set are retired. Synthetic
regressions cover headed row splitting, comparison selection, measurement
intent, day-length versus orbital-period relations, and adjacent-sentence
causal answers; the full suite passes 531 tests (53 optional web dependency
tests skipped). V30 is retired; the subsequent v31 attempt is summarized below.
Another fresh exact-hash-reviewed evaluation and target-M1 seven-day evidence
remain pending. See [v30 results](M8_ANSWER_QUALITY_V30_RESULTS.md).

The subsequent exact-hash-approved v31 NASA Space Place set also failed: it
scored 6/8 supported answers in each of two paired runs, below the 7/8 gate,
while refusing all four unsupported numeric controls. The solar-wind definition
remained incomplete, and the supported particle-to-aurora answer was refused.
The validated selection showed no per-case regression against strict FTS, but
the positive threshold failed and v31 is retired from tuning. See [v31 results](M8_ANSWER_QUALITY_V31_RESULTS.md),
[holdout](M8_ANSWER_QUALITY_V31_HOLDOUT.md), and [answer review](evidence/m8/answer-quality-v31-answer-review.json).

The exact-hash-approved v32 NASA Space Place eclipse set scored 4/8 and 5/8
supported answers in two paired runs and declined all four unsupported numeric
controls in both. It failed both the 7/8 threshold and no-regression gate: it
refused two supported questions, regressed on a strict-FTS answer, and omitted
the orbital-tilt explanation. V32 is retired. See [v32 results](M8_ANSWER_QUALITY_V32_RESULTS.md),
[holdout](M8_ANSWER_QUALITY_V32_HOLDOUT.md), and [answer review](evidence/m8/answer-quality-v32-answer-review.json).

An earlier answer-quality evaluation, v23, failed. Weighted RRF scored 6/8
correct supported positives in both repeats, below 7/8, and declined all four
unsupported controls. It had no per-case regression against strict FTS, but
the paired validator missed one wrong-relation answer. The candidate is
rejected and the exposed holdout retired from tuning. See [v23 results](M8_ANSWER_QUALITY_V23_RESULTS.md), [frozen targets](M8_ANSWER_QUALITY_V23_HOLDOUT.md), and [manual review](evidence/m8/answer-quality-v23-answer-review.json). V21 and v22 also failed.

A fresh v24 NWS radar holdout is frozen at SHA-256
`8563a64f3c3e0d523f41895cd594a999b5900c4028ff56d2140b59d9fc0cbb9f` with a
candidate action guard addressing the v23 wrong-relation miss. All eight
positive anchors passed the two-query-term chunk check, and no normalized
duplicates appeared among 611 prior M8 JSON question records. The user accepted
the exact hash and authorized two repeats. Weighted RRF scored 5/8 frozen
expected points in each run, below the 7/8 gate, while clearly declining all
four unsupported numeric controls. The validator missed a reversed
phase-direction answer and did not distinguish scan completion from cadence.
The candidate failed and the exposed holdout is retired. See [v24 results](M8_ANSWER_QUALITY_V24_RESULTS.md), [targets](M8_ANSWER_QUALITY_V24_HOLDOUT.md), and [review](evidence/m8/answer-quality-v24-answer-review.json). A new answer-quality evaluation needs another unexposed source and holdout; the approved one-source capture was used.

The evaluation-only validator checks bidirectional radial velocity,
positive/negative phase polarity, and the volume-scan completion condition.
The accepted v25 USGS landslide holdout completed exactly two local repeats.
Weighted RRF scored 3/8 supported positives in both, below the 7/8 gate, while
declining all four unsupported numeric controls. Strict FTS scored 0/8. The
candidate failed and v25 is retired; production answer validation is unchanged.
See [v25 results](M8_ANSWER_QUALITY_V25_RESULTS.md), [targets](M8_ANSWER_QUALITY_V25_HOLDOUT.md), and [case review](evidence/m8/answer-quality-v25-answer-review.json).

The v12 holdout had 8 source-checked positives and 4 unsupported numeric-detail
controls; all positive anchors passed the two-query-term chunk check, with no
exact question duplicates among 397 prior M8 targets. See its [acceptance
record](evidence/m8/answer-quality-v12-user-acceptance.json) and [holdout](M8_ANSWER_QUALITY_V12_HOLDOUT.md).

A new answer-quality attempt requires a fresh, unexposed holdout after the
demonstrated issues are addressed. The separate seven-day trial on the target
M1 also remains open. This checkout's evaluation ran on an M5; it cannot supply
target-M1 evidence. The trial procedure is in [M8_TRIAL.md](M8_TRIAL.md).

### Latest broad-retrieval diagnostic — 2026-11-15

The phrase-transfer candidate scored 6/8 on both valid repeats of a fresh
paraphrase holdout, below its 8/8 gate. Phrase-only scored 0/8 and did not
improve on tokenwise BM25; do not tune against the exposed set. The first-run
hash in its manifest was corrected to the actual v6 report after audit. See
[v6 results](M8_TOKENWISE_PHRASE_TRANSFER_V6_RESULTS.md) and the corrected
[result evidence](evidence/m8/tokenwise-phrase-transfer-v6-results.json).
Broad fresh-question retrieval remains unresolved; the seven-day M1 trial has
not run.

The user accepted all 11 references in the broader 8-question/3-control holdout
before a local query-rewrite diagnostic. Rewriting validated 7/8 attempts but
supported 0/8 complete target passages; the currentness guard blocked the
stored-date question containing “latest.” All 3 unsupported controls were
blocked before rewrite. The diagnostic sent no source text and generated no
answers. It failed to close the retrieval gate; see the [approved-reference
results](M8_BROAD_RETRIEVAL_RESULTS.md) and [evidence](evidence/m8/broad-retrieval-query-rewrite-results.json).

The distinct-query-term coverage reranker also failed on a separately frozen
eight-case set: 6/8 in both runs, matching the tokenwise RRF baseline. Its two
misses were the reported annual fortune and `Path.read_bytes` return type. The
candidate was rejected without production changes. See the [plan and results](M8_TERM_COVERAGE_RERANK_V1_PLAN.md),
[holdout](M8_TERM_COVERAGE_RERANK_V1_HOLDOUT.md), and
[result evidence](evidence/m8/term-coverage-rerank-v1-results.json). Do not tune
against this exposed set.

The original-query plus rewrite-term fusion candidate likewise scored 6/8 in
both runs, matching the original-query BM25 lane; rewrite-only retrieval scored
0/8 then 1/8. Both runs missed Mrs Bennet's visit timing and the pathlib owner
lookup result. See the [result record](M8_ORIGINAL_REWRITE_FUSION_V1_RESULTS.md)
and [aggregate evidence](evidence/m8/original-rewrite-fusion-v1-results.json).
It was rejected without production changes.

Later corpus-IDF-weighted BM25 RRF reached 8/8 retrieval on two reviewed
retrieval sets, but the separate answer-quality v1 evaluation failed: 3/8
positive answers were correct and cited, and 2/4 unsupported controls were
properly declined. Retrieval performance alone does not pass M8; the answer
path still fails. See [answer-quality results](M8_ANSWER_QUALITY_IDF_RRF_V1_RESULTS.md).

The subsequent answer-quality v2 and v3 diagnostics also failed. V2 weighted
RRF scored 7/8 positives but declined only 2/4 controls. On the fresh v3 set,
the targeted prompt candidate scored 4/8 positives and 2/4 controls in both
repeats; strict FTS retrieved none of the positive anchors, so positive
no-regression was not exercised. The prompt candidate was rejected and the
production prompt remains unchanged. Do not tune on the exposed v3 set. A new
source-reviewed holdout and an answer path that passes both positive and
unsupported-control gates are needed before synthesis can pass. See the
[v2 results](M8_ANSWER_QUALITY_IDF_RRF_V2_RESULTS.md), [v3 results](M8_ANSWER_QUALITY_IDF_RRF_V3_RESULTS.md),
and [evaluation history](M8_EVALUATION_IMPROVEMENT_HISTORY.md).

The v5 context-selection diagnostic corrected v4's approximate offsets and
CRLF boundary handling, but answer quality still failed: weighted RRF scored
3/8 positives and 2/4 controls, then 5/8 and 2/4. It also invented
bibliographic counts and exposed an internal chunk locator. Strict FTS declined
all four controls but retrieved none of the positives. Keep the selector and
weighted RRF out of production; v5 is exposed and must not be tuned against.
See the [v5 results](M8_ANSWER_QUALITY_IDF_RRF_V5_RESULTS.md) and
[evaluation history](M8_EVALUATION_IMPROVEMENT_HISTORY.md).

The v6 output-validator diagnostic scored 4/8 then 3/8 positives with weighted
RRF, and 4/4 controls in both repeats. Strict FTS scored 5/8 then 6/8. Paired
validation rejected nothing and changed none of the answers. One question was
revised after the prototype changed, so the final run hash differed from the
holdout hash the user had accepted. Treat these runs as diagnostic only; the set
is exposed and must not be reused. See the [v6 results](M8_ANSWER_VALIDATOR_V6_RESULTS.md).

A v4 context-expansion diagnostic also failed: weighted RRF scored 2/8
positives and 1/4 controls, then 3/8 positives and 2/4 controls. Approximate
chunk-offset mapping selected unrelated source text for some hits, including
a Jane Austen quotation for a Python timing question. The evaluation-only
selector was rejected; production retrieval remains unchanged. Do not reuse
the exposed v4 holdout. Any new context-selection candidate needs exact source
offsets and a fresh source-reviewed set. See the [v4 results](M8_ANSWER_QUALITY_IDF_RRF_V4_RESULTS.md).

### Latest candidate follow-up — 2026-11-15

Two concrete answer defects were corrected: M8-12 now answers from the labeled
book-author field instead of guessing from the Gutenberg ID, and M8-15–M8-17
preserve the checklist's “Recommended Items” heading. The unchanged frozen
24-case set still has 19/19 supporting contexts, 19/19 answers and 5/5 intended
refusals. The full local suite passes 428 tests. On 2026-11-15, the user accepted
the current report (code SHA-256 `7ae0c7b03bd0fbbdb18cd0019fe12e977e31afa7f4ad40ed2045d9656e623bf3`,
report SHA-256 `6a3af0325c56ddc7a953e5c666cc42481e966fa0b8c82c03d71390bd5a556160`):
20 unchanged answers carry forward earlier passes, and changed cases M8-12 and
M8-15–M8-17 were reviewed and passed. Broad fresh-question retrieval still fails
(latest recovery candidate 3/8; query rewrite 0/8). The M1 trial remains deferred
and unrun.
Hosted CI evidence predates the current local code changes. Exact hashes are in
[source-grounded aggregate evidence](evidence/m8/source-grounded-results.json).
The local suite was rerun in a disposable checkout of commit
`246a65ea99f3cc08fe9cba33d3fccf7990f3be6d`: **428/428 passed**, with no skips;
shell syntax and both read-only plans passed. See the
[local validation record](evidence/m8/local-ci-2026-11-15.json). PR #33 was
merged as `dc6162b`; Offline checks, Dependency advisories and Frontend build
passed on its head `8b6487c`. The
schema-constrained retrieval holdout has since been evaluated diagnostically:
both strict FTS and query rewriting retrieved 0/8 expected passages, while all
four unsupported-detail controls were blocked before a model call. The user
accepted all 12 reference targets; this does not approve the failed candidate.
See [reference review evidence](evidence/m8/retrieval-next-holdout-review.json).
The experiment is not acceptance evidence.
The latest [concept retrieval slice](M8_CONCEPT_RETRIEVAL.md) reaches
19/19 supporting-context checks in two final runs. Synthesis failures remain;
the retrieval threshold does not complete M8.
The parallel [synthesis correction round](M8_SYNTHESIS_ROUND.md) fixes demonstrated
PDF defects, but both staged models fail answer-quality controls. Its separate
351-test isolated validation excludes the concept-retrieval changes. No model
switch or M1 comparison acceptance is claimed.
The [new candidate](M8_NEXT_CANDIDATE.md) also fails frozen answer-quality targets.
[Fresh held-out questions](M8_ADDITIONAL_CANDIDATE_RESULTS.md) expose retrieval
limits (1/5 answerable contexts); no model promotion or M1 trial is accepted.
The [final review](M8_FINAL_REVIEW.md) fixes edition crowding; 374 local tests pass.
See [M8 plan](M8_PLAN.md) for acceptance targets and authorized boundaries.

The latest [broad retrieval experiment](M8_BROAD_RETRIEVAL_RESULTS.md) was
rejected: it produced candidate contexts for only 2/8 answerable cases, with
complete supporting evidence in 0/8, including one wrong-source match. It ran
focused tests only; the full suite was not run for that unintegrated experiment.
No model requests, runtime changes or M1 validation occurred. The original
retrieval and synthesis failures remain unresolved.

Current-code regression against that preserved broad set also remains 0/8
complete supporting contexts. This was a retrieval-only check, not answer
evaluation. The 24-case generated-answer review packet is prepared locally but
awaits human judgment. Latest hosted CI passed for branch head
`bb40630864d20c8623bae34d802ed6240d4572da`; see [hosted validation](evidence/m8/hosted-validation.json).

The subsequent [source-scoped absence fix](M8_SOURCE_ABSENCE_RESULTS.md)
resolves the three original unsupported-detail controls using complete cited
source units. Its exposed synthetic/regression checks pass 8/8, pending human
review; 408 local tests pass. The final 24-case run still has four clear
answer-quality failures (M8-05, M8-09, M8-11, M8-18), so answer acceptance and
the M1 trial remain open. See
[aggregate evidence](evidence/m8/source-absence-results.json).

The newer [source-grounded follow-up](M8_SOURCE_GROUNDED_RESULTS.md) resolves
those four answer failures plus optional-item and empty-set omissions in the
latest unchanged-model run. The 24-case evidence remains 19/19 supporting
contexts and 5/5 intended refusals; fresh diagnostic results are 4/4, with
human review pending. The final local suite passed 425/425 tests after the
concurrent LibreOffice handoff fixture edits settled. This does not pass M8's
answer-quality gate; human answer review, broad retrieval and the target-M1 trial remain open.
Store detailed private working records outside the Git checkout; copy only
reviewed aggregate evidence here during authorized M8 execution.

Latest follow-up: [implementation and model review](M8_QUALITY_FOLLOWUP.md) reports
398 passing isolated tests, but broader retrieval and synthesis are still failed.
The prior six-case set improved to 3/5 answerable contexts; the separate new
[independent set](M8_QUALITY_INDEPENDENT_RESULTS.md) remains at 0/8. Its 12 reference
targets are approved, not its answers. Prior hosted checks do not cover this new
follow-up slice. Runtime configuration remains unchanged.

## Baseline and content selection

Record: release/commit, exact model/configuration hashes, OS/browser, target Mac,
catalog identity, selected content count/bytes and operator-confirmed network
state. Distinguish process-level network enforcement from operator attestation.

| Content ID | Edition/license/source record | SHA-256 checked | Parse/search/preview | Publication/upstream verification dates | Freshness decision/gap |
| --- | --- | --- | --- | --- | --- |
| Existing registered sources | [Audit](evidence/m8/content-audit.json): 9/11 present | Nine match catalog hashes; four match saved transfer hashes | Two indexed; other formats/caps explicitly recorded | No reviewed upstream dates | Current medical/travel claims excluded |
| Bounded real-question set | [Working set](evidence/m8/working-set.json): book sections, checklist, Python references | Exact hashes recorded | Ten searchable files; preserved whole book size-skipped | Existing dates remain unknown; new HTTPS retrieval distinguished | Reference targets/stored-edition scope approved 2026-11-14; generated-answer review pending |

Use neutral IDs in tracked evidence; maintain any private path mapping locally.
Hashing a local copy checks identity, not publisher authenticity or freshness.

## Question evaluation

Prepare 24 cases using the categories in the plan. For each, record locally:

- Case ID/category and question; expected answer or refusal, reviewed in advance.
- Exact source ID/hash/edition and supporting page/passage; reviewer and date.
- Retrieved passages, actual response and citation target/page.
- Retrieval pass/fail, claim support pass/fail, citation pass/fail and refusal
  pass/fail (or not applicable), plus failure reason and corrective action.
- Request timing and test commit/configuration; do not merge unlike runs.

| Aggregate measure | Result | Gate |
| --- | --- | --- |
| Cases executed; current candidate answer review | 24 / 24 on M5; user accepted all 19 answerable responses and five intended refusals in the identified report | All 24 |
| Answerable cases with supporting context | **19/19 — numeric threshold met** in the identified final runs | At least 90% |
| Answered factual claims supported by citations | User accepted all 19 answers and their citations; case-specific qualifications accepted are in the human-review record | All supported; no invented source/page |
| Unanswerable and stale/currentness cases declined | **5/5**, user accepted | 5 / 5 |
| Conflicting/stale/unknown-date cases handled as specified | User accepted the edition comparison and both freshness refusals for this report | All expected warnings/qualifications/refusals satisfied |
| Unresolved correctness/privacy/data-loss failures | Correctness failures recorded; no privacy/data-loss issue observed in this bounded run | None |

## Seven-day target-M1 trial

For each session, record date/duration, task counts, content scale, network state,
first-observed and warm timings, sampled process memory, pressure, swap baseline/
peak/end and post-session recovery interval. Keep raw logs private by default.
State sampling interval, shared-process attribution and any missing values.
The existing [M1 helper](M7_MEASUREMENTS.md) supplies a synthetic comparison;
it does not by itself measure seven days of real-library use.

| Day | Search/preview/Chat/history | Shutdown/restart/eject/reconnect as exercised | Timings/memory/swap/recovery | Issues |
| --- | --- | --- | --- | --- |
| 1 | Not run | Not run | Not recorded | Unknown |
| 2 | Not run | Not run | Not recorded | Unknown |
| 3 | Not run | Not run | Not recorded | Unknown |
| 4 | Not run | Not run | Not recorded | Unknown |
| 5 | Not run | Not run | Not recorded | Unknown |
| 6 | Not run | Not run | Not recorded | Unknown |
| 7 | Not run | Not run | Not recorded | Unknown |

## Closeout

- [ ] Content inventory complete; provenance/freshness gaps resolved or scoped out.
- [x] Human reference-target and stored-edition scope approval recorded, including M8-12 and M8-21.
- [x] 24 reviewed cases accepted for the identified report; broader fresh-question retrieval remains unresolved.
- [ ] Seven M1 sessions complete; no critical pressure or unusable workflow.
- [ ] Memory/swap caveats and post-session recovery explicitly assessed.
- [x] Runtime settings preserved in current development work.
- [x] Final implementation review fixes and regressions pass; [hosted CI](evidence/m8/hosted-validation.json) passed on current branch head `bb40630864d20c8623bae34d802ed6240d4572da`.
- [ ] Remaining real-answer correctness and fresh-question retrieval failures resolved.
- [x] Fresh separate encrypted backup verified and disposable restore compared (2026-11-14 development Mac; refresh again before final release as needed).
- [x] Dependency applicability review current; [release maintenance and recovery checks](M8_RELEASE_READINESS.md) recorded (policy expiry 2026-12-13).
- [ ] Private release notes include limitations; user acceptance recorded.

M8 execution has begun and remains incomplete until these gates pass with
actual evidence. M7 acceptance is not reopened merely by creating this worksheet.

Latest answer-output validator check: the originally accepted v7 holdout scored
4/8 complete positive answers under weighted RRF in both repeats (required:
7/8). After AV7-07 was clarified, supplemental repeats on that post-exposure
revision scored 4/8 and 5/8; these are diagnostic only. The deterministic
output validator rejected no answers and did not improve either result. Neither
candidate is promoted. See [v7 results](M8_ANSWER_VALIDATOR_V7_RESULTS.md).

Latest v8 fresh-source candidate is not valid acceptance evidence: its isolated
catalog and both answer-generation runs predate the acceptance record. The
holdout is exposed and retired. Diagnostic scores were below the planned gates;
the source audit also found only 5/8 anchors met the two-query-term chunk rule
and AV8-05 needs historical scope. See the [exposure review](evidence/m8/answer-quality-v8-exposure-review.json)
and [v8 diagnostics](M8_ANSWER_QUALITY_V8_RESULTS.md).

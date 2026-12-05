# M8 execution record — updated 2026-11-20

**Status: in progress, acceptance failed/pending.** The user authorized M8
execution and selected a balanced mix of the existing library. Work is on
`codex/m8-content-quality`, starting from private v1.3.0. This run is on the
development Apple M5, not the target M1. Runtime configuration is unchanged.

**Latest broad-retrieval evaluation — v38:** the approved Python tempfile holdout scored 2/8 correct supported answers in both paired runs and clearly declined all 4/4 unsupported numeric controls. It failed the positive-answer and citation-completeness gates; strict FTS refused all cases, so there was no correct baseline answer regression. V38 is retired from tuning. See [results](M8_ANSWER_QUALITY_V38_RESULTS.md), [review](evidence/m8/answer-quality-v38-answer-review.json), [catalog](evidence/m8/answer-quality-v38-catalog.json), and [approval](evidence/m8/answer-quality-v38-user-acceptance.json). M8 remains 40% (2/5 gates); the target-M1 trial remains open.

**V37 broad-retrieval evaluation:** the approved Python shutil holdout
scored 2/8 correct supported answers in both paired runs and declined all 4/4
unsupported numeric controls. It regressed a correct strict-FTS answer and gave
that answer an unrelated citation. The positive-answer, no-regression, and
citation-completeness gates failed; v37 is retired. See [results](M8_ANSWER_QUALITY_V37_RESULTS.md),
[review](evidence/m8/answer-quality-v37-answer-review.json), and
[approval](evidence/m8/answer-quality-v37-user-acceptance.json).

**Broad-retrieval evaluation — v35:** the user approved the exact Python CSV
holdout and two paired local runs. Both scored 4/8 supported answers, declined
4/4 unsupported numeric controls, and preserved correct strict-FTS answers.
The positive-answer and citation-completeness gates failed. The source and set
are retired from tuning. See [results](M8_BROAD_RETRIEVAL_V35_RESULTS.md).

**Latest synthetic-only follow-up after v37:** added a general API/exception
grounding check: if an answer names a code call and an exception, one selected
passage must connect that call with that exception. An invented fixture verifies
that an exception described for a different API cannot be transferred to the
asked API. Candidate SHA-256:
`f4748fdfebbb8ffb1a41f6e012012df11c1ea404108baad09950869bb5fee66b`.
Focused evaluator tests passed 30/30. In the temporary worktree, the full suite
ran 547 tests: 545 passed, one was skipped, and the same unrelated Google Drive
callback test errored because the sandbox could not bind its local listener.
`bash -n bootstrap.sh`, `make plan`, and `make content-plan PROFILE=starter`
passed. No real-source probe or model evaluation was run on this candidate. This
work does not close the broad-retrieval gate; a fresh source and holdout need
exact review before evaluation.

**V36 source and holdout:** after the synthetic candidate was frozen, the user
approved the exact 1,367-byte official Python `pathlib` capture and 12-case
holdout. All positive anchors were present; no normalized duplicate appeared
among 670 prior distinct questions from 64 holdout manifests. Two paired local
runs were completed after approval. See [holdout](M8_ANSWER_QUALITY_V36_HOLDOUT.md)
and [results](M8_ANSWER_QUALITY_V36_RESULTS.md).

**V37 source and holdout:** the exact-hash-approved 1,597-byte official Python
`shutil` capture and 12-case holdout completed two paired local runs. All eight
positive anchors were present, and no normalized duplicate appeared among 682
prior distinct questions from 65 holdout manifests. See [holdout](M8_ANSWER_QUALITY_V37_HOLDOUT.md)
and [results](M8_ANSWER_QUALITY_V37_RESULTS.md).

**V38 source and holdout:** the exact-hash-approved 1,856-byte official Python 3.13.18 `tempfile` capture completed two local paired runs. Both runs scored 2/8 correct supported answers and declined all four unsupported numeric controls. The positive and citation-completeness gates failed; strict FTS refused all cases. The source and holdout are retired. See [holdout](M8_ANSWER_QUALITY_V38_HOLDOUT.md) and [results](M8_ANSWER_QUALITY_V38_RESULTS.md).

**Latest addendum — v34:** the exact-hash-approved NASA Space Place telescope
set scored 7/8 correct supported answers in both paired local runs and declined
all 4/4 unsupported numeric controls. Correct strict-FTS answers were preserved;
the bounded positive, refusal, citation, and no-regression gates passed. Case 04
failed in both runs (one irrelevant answer, one refusal). The approved set and
source are retired from tuning. This evaluation does not close broader 24-case
retrieval coverage or the seven-day target-M1 trial. M8 remains 40% (2/5 gates).
See [v34 results](M8_ANSWER_QUALITY_V34_RESULTS.md), [review](evidence/m8/answer-quality-v34-answer-review.json),
and [approval](evidence/m8/answer-quality-v34-user-acceptance.json).

**Latest addendum — v33:** the exact-hash-approved NASA Space Place DSN
evaluation scored 4/8 correct supported answers in each of two runs; both
declined all four unsupported numeric controls. Correct strict-FTS answers were
preserved, but the positive threshold failed. Errors included a reversed
received/sent relation, a tautological causal answer, a false refusal, and an
incomplete process answer. V33 is retired from tuning. See [v33
results](M8_ANSWER_QUALITY_V33_RESULTS.md), [review](evidence/m8/answer-quality-v33-answer-review.json),
and [approval](evidence/m8/answer-quality-v33-user-acceptance.json).
M8 remains 40% complete; the seven-day target-M1 trial remains open.

**Latest addendum — v32:** the exact-hash-approved NASA Space Place eclipse
set completed two paired local runs and scored 4/8 and 5/8 supported answers,
with all 4/4 unsupported numeric controls refused in each. It failed the 7/8
positive and no-regression gates: two supported questions were refused, one
strict-FTS answer regressed, and the orbital-tilt reason was omitted. V32 is
retired. Synthetic context fixtures and the full 531-test suite passed, but
the candidate failed real-answer acceptance. See [v32 results](M8_ANSWER_QUALITY_V32_RESULTS.md),
[answer review](evidence/m8/answer-quality-v32-answer-review.json), and
[approval](evidence/m8/answer-quality-v32-user-acceptance.json).

**Earlier addendum — v31:** the exact-hash-approved NASA Space Place space-weather
set completed two paired local runs. Weighted RRF scored 6/8 supported answers
in each run and refused all 4/4 unsupported numeric controls. It failed the
7/8 positive gate on the incomplete solar-wind definition and refusal of the
supported particle-to-aurora explanation. The validated selection showed no
per-case regression against strict FTS, but v31 is retired from tuning. The
isolated run used the development M5, not target-M1 evidence. See [v31 results](M8_ANSWER_QUALITY_V31_RESULTS.md),
[answer review](evidence/m8/answer-quality-v31-answer-review.json), and
[approval](evidence/m8/answer-quality-v31-user-acceptance.json).

**Latest addendum — v30:** the approved NASA Space Place aurora set completed
two paired runs and scored 4/8 correct supported answers, with all 4/4
unsupported numeric controls refused in both. It failed the positive-answer
and no-regression gates, so the candidate and exposed set are retired.
Additional synthetic work is needed for multi-sentence causal answers and
distinct magnetic-field relations. M8 remains open for a new reviewed set and
seven distinct days on the target M1. See [v30
results](M8_ANSWER_QUALITY_V30_RESULTS.md).

**Earlier answer-quality follow-up — v23:** the accepted USGS volcano holdout
completed exactly two local repeats. Weighted RRF scored 6/8 supported
positives in each run and declined all four unsupported numeric controls.
Strict FTS scored 2/8 with no per-case regression, but weighted RRF gave one
wrong-relation answer that validation did not catch. The positive gate failed,
so the candidate is rejected and this exposed holdout is retired from tuning.
See [v23 results](M8_ANSWER_QUALITY_V23_RESULTS.md), [frozen targets](M8_ANSWER_QUALITY_V23_HOLDOUT.md), and [manual review](evidence/m8/answer-quality-v23-answer-review.json). V21 and v22 also failed; general retrieval and the seven-day target-M1 trial remain open.

The accepted [v24 NWS radar holdout](M8_ANSWER_QUALITY_V24_HOLDOUT.md),
SHA-256 `8563a64f3c3e0d523f41895cd594a999b5900c4028ff56d2140b59d9fc0cbb9f`,
completed two local comparisons. Weighted RRF scored 5/8 expected positive
points and declined 4/4 unsupported numeric controls in each repeat. The
candidate failed, and v24 is retired. See [detailed results](M8_ANSWER_QUALITY_V24_RESULTS.md) and [case review](evidence/m8/answer-quality-v24-answer-review.json). The fresh USGS v25 holdout was accepted and evaluated; see [v25 results](M8_ANSWER_QUALITY_V25_RESULTS.md).

The evaluation-only follow-up guards radial-velocity direction coverage,
phase-shift polarity, and scan-completion conditions. V25 did not test those
radar-specific profiles; its broader relation/action evaluation scored 3/8 and
failed. No production behavior changed. Another evaluation requires a newly
approved unexposed source and an accepted holdout hash.

**v25 answer-quality result:** after exact-hash acceptance, the isolated
one-source catalog and exactly two local repeats completed. Weighted RRF scored
3/8 expected positive points and declined 4/4 unsupported numeric controls in
each repeat; strict FTS scored 0/8. The candidate failed and the exposed holdout
is retired. See [v25 results](M8_ANSWER_QUALITY_V25_RESULTS.md), [holdout](M8_ANSWER_QUALITY_V25_HOLDOUT.md), [answer review](evidence/m8/answer-quality-v25-answer-review.json), and [catalog record](evidence/m8/answer-quality-v25-catalog.json).

**2026-11-18 content-source recheck:** the local WHO/ICRC PDF's page count,
creation/modification metadata and SHA-256 align with the publisher's 2018
240-page workbook record. WHO's current course page also lists 2025 slides and
a 2026 postpartum-haemorrhage update; keep the workbook labeled as dated
training material, with topic-specific clinical freshness warnings. Its
CC BY-NC-SA 3.0 IGO license is confirmed, subject to separate credits for
third-party material. The local Ready/FEMA PDF metadata identifies a 2021
two-page Ready Emergency Supply List, but its reuse terms remain unconfirmed;
the current Ready.gov kit page could not be fetched during this check. The
dated PDF remains a reference only and must not be redistributed until rights
are confirmed. See the [source recheck](evidence/m8/content-source-recheck-2026-11-18.json).

**V13 answer-quality diagnostic:** weighted RRF achieved **0/8 source-supported
positive answers in both reports**, compared with strict FTS at 2/8. Weighted
RRF declined all 4/4 unsupported numeric controls in both reports. The paired
validator rejected one incorrect numeric answer in the second report but did
not reject the historical name/year hallucinations or a wrong-scale answer.
The catalog and reports predated exact-hash acceptance, so they are
pre-acceptance diagnostics. They expose the holdout and cannot be rerun. The
candidate failed the quality and no-regression gates and remains out of
production. See the [results](M8_ANSWER_QUALITY_V13_RESULTS.md),
[holdout](M8_ANSWER_QUALITY_V13_HOLDOUT.md), and
[answer review](evidence/m8/answer-quality-v13-answer-review.json) preserve
details. The result uses browser-rendered extracted text, not the original
HTML, and does not validate HTML ingestion. The separate seven-day M1 trial
remains pending.

**Latest experiment:** a bounded OR-ranked FTS fallback was rejected. It found
candidate contexts for only 2/8 answerable questions, with complete evidence in
0/8, including one wrong-source match. Its three unsupported-detail controls
were refused before model calls. Focused tests passed; the full suite was not
run for this discarded implementation. See [broad retrieval results](M8_BROAD_RETRIEVAL_RESULTS.md).
No production code or runtime setting changed; general retrieval and synthesis
quality remain open.

**Source-absence follow-up:** the three original unsupported-detail controls
now retrieve complete cited source units, with scoped absence answers for the
Python size limit and Gutenberg metadata and the complete local-law caveat for
the eBook reuse notice. The six-case synthetic holdout and two-case metadata
regression passed 8/8 assistant-scored checks; human review is pending. The
focused suite passed 10 tests and the full local suite passed 408 tests. This
fix does not close M8: the final 24-case run still has answer-quality failures
in M8-05, M8-09, M8-11, and M8-18, and the M1 trial has not started. See
[source-absence results](M8_SOURCE_ABSENCE_RESULTS.md) and its
[machine-readable evidence](evidence/m8/source-absence-results.json).

**Source-grounded answer follow-up:** the targeted fixes now answer M8-05,
M8-09, M8-11 and M8-18 from cited source structure. The final frozen rerun
remains 19/19 on supporting context with all five intended refusals preserved;
it also retains optional framing for M8-07/M8-08 and the empty-set distinction
for M8-10. A separately frozen four-case diagnostic passes 4/4, with human
review pending. Fourteen new focused tests and 100 M8 tests pass. The final
full suite passed **425/425** after concurrent LibreOffice UI fixture edits
settled; see [source-grounded results](M8_SOURCE_GROUNDED_RESULTS.md) and its
[aggregate evidence](evidence/m8/source-grounded-results.json). M8 remains open:
human answer approval, broad retrieval, seven target-M1 trial days, and hosted
CI are outstanding.

**Integrated retrieval audit:** I reran the current `0dbf7c9` code against the
preserved M8 sets without model inference. Results were 19/19 on the original
24-case set, 6/6 on the earlier additional set, 3/5 on the six-case set, 0/8 on
the independent fresh-question set, and 0/8 on the broad-retrieval diagnostic.
The scoped absence fix does not resolve broad paraphrase retrieval. These
previously exposed sets are regression evidence, not fresh blind validation;
the retrieval-only run does not assess generated answers. Exact code, catalog,
configuration and fixture hashes are recorded in
[integrated retrieval evidence](evidence/m8/integrated-retrieval-check.json).

**Earlier retrieval baseline:** the [concept retrieval slice](M8_CONCEPT_RETRIEVAL.md) reaches
**19/19** supporting-context checks in two final runs, meeting the numeric
retrieval threshold. All five intended refusals remain intact. Synthesis quality
still fails; additional controls expose further limitations. Earlier results
below remain historical evidence.

The parallel [synthesis correction/model comparison](M8_SYNTHESIS_ROUND.md)
fixes demonstrated PDF continuation and qualification defects and preserves more
dialogue context. Neither experimental prompt nor the staged 3B model met answer
acceptance. That slice passed 351 tests in an isolated `b92941c` checkout; its
18/19 retrieval result excludes the separate concept-retrieval changes above.
Default/runtime settings remain unchanged and synthesis acceptance remains open.

On 2026-11-14 the user explicitly approved the stored-edition scope and all 24
reference targets, including M8-12's one-book meaning and acknowledgement of the
M8-21 source-metadata defect. [Approval evidence](evidence/m8/human-reference-approval.json)
preserves the exact question and answer. Frozen cases and sources were not changed.
On 2026-11-15 the user accepted every answer/refusal in the current 24-case
Gemma 3:1b report: 20 unchanged responses carried forward prior decisions, and
the four changed responses M8-12 and M8-15–M8-17 were re-reviewed and passed.
The report and code hashes plus accepted qualifications are in
[human-answer review evidence](evidence/m8/human-answer-review.json). This is
specific to that report; broader retrieval and M1 trial gates remain open.

## Current closeout outcome

The approved Qwen3 candidate improved several answers but failed the frozen
quality targets; see [candidate review](M8_NEXT_CANDIDATE.md). The separately
frozen [additional evaluation](M8_ADDITIONAL_CANDIDATE_RESULTS.md) found 7/8
supporting contexts on the earlier additional set and only 1/5 on fresh
answerable questions, in both repeats. These results prevent generalizing the
original 19/19 result to everyday question coverage. No default switch or M1
promotion was made. Human approval covers the original 24 reference targets,
not generated answers or the newly authored holdout targets.

The [final code review](M8_FINAL_REVIEW.md) fixed edition coverage when multiple
files crowd the source limit. After that fix, **374 local tests passed** and the
original retrieval-only set remained **19/19 with five intended refusals**.
All original passages are retained, with one pair reordered. Historical model
runs remain bound to their original snapshots. Final [validation evidence](evidence/m8/final-validation.json)
records the required checks and disposable rollback.

## Latest quality follow-up

The [retrieval and synthesis follow-up](M8_QUALITY_FOLLOWUP.md) preserves the
original 19/19 supporting contexts, improves the earlier additional set to 8/8,
and improves the prior six-case set to 3/5 answerable contexts. The new
[independent 12-case set](M8_QUALITY_INDEPENDENT_RESULTS.md) remains at 0/8 on both
baseline and fixed code: 32 false refusals and 16 intended refusals across four
runs, with no model generation on that set. Broader retrieval remains unresolved.

The evidence-first synthesis experiment was rejected because it fabricated
purported quotes and regressed refusals. The production prompt is unchanged.
Both the default model and evaluation-only Qwen3 retain source-aware answer
failures on the cases that reached generation; neither is accepted for M8.

The isolated full suite passed 398 tests with no errors, failures or skips under
OS network denial. All 13 [independent safety probes](evidence/m8/retrieval-safety-validation.json)
passed on the fixed snapshot. These are development checks, not new hosted CI or
M1 evidence. The user [approved the new reference targets](evidence/m8/quality-round-reference-approval.json);
actual answers, model promotion, M1 measurements and seven trial days remain open.
The next [broad-retrieval experiment](M8_BROAD_RETRIEVAL_RESULTS.md) was
rejected: a bounded OR-ranked fallback produced 0/8 complete answerable contexts
and one misleading candidate. No model calls were made. Its assistant-authored
holdout is retained with human reference review pending; do not tune against it.
The current-code regression recheck remains 0/8 complete supporting contexts.
This slice saves fixes and failures; it does not claim general retrieval
resolution or M8 completion.
[Shared-checkout verification](evidence/m8/quality-integration-validation.json)
confirmed identical copied files, unchanged inputs/prompt, and passing offline
plans, shell syntax and release checks. Current hosted checks pass for branch head
`bb40630864d20c8623bae34d802ed6240d4572da`; see
[hosted validation](evidence/m8/hosted-validation.json).

## Content audit and working set

The read-only audit covered all 11 registered sources. Nine are present,
totaling 961,551,169 bytes. All nine match their recorded catalog file hashes.
Four also have matching download-state hashes; the five raw-map records lack
a download-state hash despite their legacy VERIFIED label. No publisher digest
or upstream freshness check is inferred from a local hash. The Python archive
and broad Portugal extract are absent. Detailed public-source metadata and
aggregate catalog counts are in [content-audit.json](evidence/m8/content-audit.json).

The catalog has searchable book/checklist text, but the WHO PDF exceeds the
current extraction cap and the raw maps/ZIM are metadata-only in SQLite.
Native map/Kiwix workflows are separate; this evaluation does not claim their
binary content can answer Chat questions. Existing sources lack reviewed
upstream-verification dates. Medical/current travel guidance is excluded from
answer acceptance; checklist questions concern what the stored edition says.

The existing whole-book catalog row is searchable, but a fresh index with the
current 512,000-byte text cap skips the 772,386-byte book. To preserve originals
and existing resource bounds, the isolated working set uses exact contiguous
front matter and chapters I–III instead. Their original line ranges, parent
digest and derived file hashes are recorded in
[book-derivation.json](evidence/m8/book-derivation.json). The full original is
retained. This is a bounded selection, not a claim of whole-book coverage.

Five supplementary official Python HTML pages were fetched using the existing
bounded downloader: 771,420 bytes under a 5 MB aggregate cap. The selected
Python 3.12/3.13 pages and license notice support programming and explicit
edition comparisons. No code from a downloaded document was executed. Original
library files, production catalog and registered production source dates were
not changed. Exact hashes, declared editions, licenses and URLs are in
[working-set.json](evidence/m8/working-set.json).

The private isolated workspace is:
`runtime/m8-evaluation-ncfs4ist`. Its ten searchable files comprise five Python
pages, the existing checklist and four book sections; the preserved whole book
is explicitly size-skipped. No private projects or conversation history were
copied. Source and license text remain local, outside Git.

## Retrieval and actual model evaluation

The [24 balanced cases](M8_QUESTION_REVIEW.md) were prepared before model
execution. Nineteen expect supporting answers; five expect refusals (three
unanswerable and two stale/unknown-currentness cases). The user has approved the
reference targets and stored-edition scope; generated-answer review remains
pending. Automated anchor checks assess retrieval only, not entailment.

| Gate | Observed result |
| --- | --- |
| Same frozen cases on v1.3.0 | 4/19 supporting-passage checks |
| With retrieval fixes | 15/19 (78.95%); **fails** the minimum 18/19 target |
| Remaining retrieval misses | M8-04, M8-12, M8-13, M8-14: natural-language paraphrases |
| Actual local model requests/cases | All 24 executed; 15 answered, 9 retrieval refusals, no service errors in the final run |
| Intended refusals | All five refused, including all three unanswerable cases |
| Answer correctness | **Failed.** Assistant review found incorrect/incomplete answers despite correct retrieved text; human review remains pending |
| Target-M1 trial | 0/7 days; not run on this development Mac |

Corrections implemented and regression-tested:

- Remove conversational question scaffolding while retaining domain terms and
  negations. Empty/oversized queries fail closed instead of dropping constraints.
- Select a short span containing the query terms on one page, rather than text
  around the first distant occurrence. Distant or cross-page word matches do
  not become supporting passages.
- Reserve citation-heading space before selecting text, so context truncation
  cannot remove terms that justified a match.
- For explicit API/version comparisons, retrieve the API in both requested
  editions, including an edition that lacks the parameter under comparison.
  Filter exact version families and exclude prefix collisions such as 3.123.

These fixes do not establish factual accuracy of generated answers. Actual
failures include mislabeling a Python slicing example as a constructor,
attributing one novel character's statement to another, and incorrectly
describing a Python 3.13 behavior. Another answer adds irrelevant items; an
edition-comparison answer is incomplete. See the per-case findings in
[evaluation-summary.json](evidence/m8/evaluation-summary.json). Full excerpts
and raw answers remain in the ignored workspace, with their report digest
recorded in the aggregate evidence.

The user chose to retain synthesized answers and continue investigating grounding
failures. The [follow-up investigation](M8_SYNTHESIS_INVESTIGATION.md) fixes
source structure and context budgeting and rejects incomplete model output.
Two repeat runs still fail quality: each has 14 completed responses, one rejected
incomplete generation and nine retrieval refusals; supporting retrieval remains
15/19. The earlier table and report above remain historical evidence.
The [passage relevance follow-up](M8_RELEVANCE_FOLLOWUP.md) subsequently removes
unrelated HTML paragraphs: M8-10 now answers correctly in both repeats, with
15 completed responses and nine retrieval refusals per run. Retrieval remains
15/19; the additional diagnostic questions expose an empty-dictionary/empty-set
confusion. Synthesis acceptance still fails.
Neither a larger model nor runtime tuning is authorized. Do not mark the
answer-quality gate passed merely because HTTP requests succeed or citations
are present. The seven-day acceptance trial should follow resolution of these
quality failures, rather than certify them as acceptable normal behavior.

## Validation, backup and next gates

- Latest full OS-network-denied regression suite: **364 tests passed**, no skips,
  failures or errors, 37.135 seconds. Tests cover retrieval, HTML extraction/cache
  migration, context budgeting, incomplete answers, evaluator honesty and sampling.
- Shell syntax, both required read-only plans and release/license checks passed.
  The guard reports 231 dependency/data records, three font notices and no issues.
  [Local validation](evidence/m8/local-validation.json) binds results to code hashes.
- A [development-only sampler smoke](evidence/m8/sampler-smoke.json) completed
  with four samples and zero errors in normal local mode. The initial OS-network-
  denied attempt blocked `/bin/ps`; error handling now retains system counters
  and explicitly marks missing process samples. This is not an M1 day or a
  performance result. [Trial instructions](M8_TRIAL.md) explain scope and gaps.
- Fresh backup: `~/OfflineKitBackups/offline-kit-m8-progress-2026-11-14-153300`.
  Sixteen files / 142,254 bytes verified and restored into a new disposable SSD
  directory. All source/snapshot/restored hashes and restored permissions match;
  production source/catalog unchanged. FileVault and separate filesystems were
  rechecked. [Aggregate evidence](evidence/m8/backup.json) excludes private entries.

Remaining gates: resolve answer-quality failures; obtain human review of the
selected candidate's generated answers; run target-M1 candidate measurements and
seven actual daily-use sessions; obtain final acceptance. The demonstrated PDF
continuation defects were fixed in the synthesis round. Private PR #29 contains
the implementation; v1.3.0 remains the accepted release. Repository privacy, model/context/output limits, idle behavior and
retention settings remain unchanged.

## Release checks and refreshed recovery evidence

The [release-readiness record](M8_RELEASE_READINESS.md) includes a fresh OSV
lookup (217 registry packages, zero blocking advisories, two explicitly reviewed
tool matches), the release/license guard, and a disposable rollback to v1.3.0.
The full local suite passed 367 tests in 41.212 seconds with OS network denial
and zero skips. A WordNet dependency-audit parsing defect was fixed in `5ba91fc`.
All hosted jobs on that commit passed in
private PR #29;
later changes require their own final checks.

The [refreshed backup evidence](evidence/m8/closeout-backup.json) records 16 files /
142,665 bytes verified across source, encrypted internal backup and disposable
restore. Source/catalog and runtime settings remained unchanged. This backup
covers projects/configuration, not downloaded models or library assets.

The approved [candidate acquisition](M8_MODEL_CANDIDATE_PLAN.md) is independently
hash-verified. Candidate results and any remaining failures are tracked in
[M8_NEXT_CANDIDATE.md](M8_NEXT_CANDIDATE.md). Acquisition, CI, and reference-target
approval do not imply generated-answer or target-M1 acceptance.

## Retrieval recovery check

A newly frozen 12-case source set scored 3/8 under a bounded multi-term
WordNet expansion experiment; the exposed broad-retrieval holdout remained
0/8. The original 24-case retrieval set remained 19/19 in two repeats. The
candidate was rejected and its code reverted. See the [recovery results](M8_RETRIEVAL_RECOVERY_RESULTS.md) and [aggregate evidence](evidence/m8/retrieval-recovery-results.json). Broad everyday retrieval remains an open M8 gate.

**Chat query-rewrite experiment:** the existing local model scored 0/8
supporting passages on a separately frozen paraphrase set; strict retrieval
also scored 0/8. All four unsupported numeric/detail controls were blocked
before a model call. The candidate was reverted without changing production
retrieval or runtime settings. See the [holdout](M8_QUERY_REWRITE_HOLDOUT.md),
[results](M8_QUERY_REWRITE_RESULTS.md), and
[aggregate evidence](evidence/m8/query-rewrite-results.json). Human review,
broad retrieval quality, and the M1 trial remain open.

**Source-grounding answer correction:** review of the private answer packet found
an incorrect checklist modality in M8-15–M8-17 and a catalog-ID/page confusion
in M8-12. Both paths now use source structure directly. The frozen 24-case rerun
still retrieves 19/19 answerable contexts and declines 5/5 intended refusals;
full local tests pass 428/428. Fourteen current answers remain pending human
review, broad retrieval remains failed, and the M1 trial is deferred. See
[follow-up evidence](M8_SOURCE_GROUNDED_RESULTS.md) and the updated
[aggregate](evidence/m8/source-grounded-results.json).

**Schema-constrained retrieval experiment:** on a separately frozen 12-case
holdout, strict FTS and the local-model query rewrite each retrieved 0/8
supporting passages. All four unsupported-detail controls were blocked before
rewrite. The candidate was rejected without production changes. The user
accepted all 12 reference targets without approving the candidate; see the
[review evidence](evidence/m8/retrieval-next-holdout-review.json). See the [holdout](M8_RETRIEVAL_NEXT_HOLDOUT.md),
[results](M8_RETRIEVAL_NEXT_RESULTS.md), and
[aggregate](evidence/m8/retrieval-next-results.json). Broad retrieval remains
below the M8 gate.

**Query-rewrite diagnostic follow-up:** the private runner now distinguishes
request, parse, and term-validation failures without recording raw invalid
responses. On a fresh reviewed holdout, strict FTS remained 0/8; repeat rewrite
runs accepted only 1/8 and 2/8 term lists, both with 0/8 supporting passages.
Multiword terms caused the sanitized `term_contains_whitespace` validation
failure. All four unsupported controls were blocked before model calls. The
holdout is now exposed and cannot be reused for tuning. See the [diagnostic
results](M8_QUERY_REWRITE_DIAGNOSTIC_RESULTS.md) and
[aggregate evidence](evidence/m8/query-rewrite-diagnostic-results.json).

**Answer-output validator v7:** on the accepted fresh mobile-validation
holdout, weighted RRF retrieved supporting passages for 8/8 positives but
generated only 4/8 correct-and-complete answers in each repeat. Strict FTS
scored 1/8 then 0/8; all lanes declined 4/4 unsupported-quantity controls.
The output validator made no change because the recorded answers contained no
unsupported numbers or source-wrapper leakage. The candidate failed its 7/8
positive threshold and remains evaluation-only. See
[v7 results](M8_ANSWER_VALIDATOR_V7_RESULTS.md).

**V8 holdout status:** the NARA source anchors are exact, but only 5/8 meet the
two-query-term chunk check, and AV8-05 needs an explicit original-text scope.
The isolated catalog and two model runs were recorded before the acceptance
artifact. Those runs are pre-acceptance diagnostics; the holdout is exposed and
retired. See the [exposure review](evidence/m8/answer-quality-v8-exposure-review.json)
and [diagnostic results](M8_ANSWER_QUALITY_V8_RESULTS.md).

**V9 answer-quality evaluation:** the accepted fresh NARA holdout passed the
anchor and novelty checks. Two authorized local repeats scored 5/8 correct and
cited positives and 3/4 clear control declines in weighted RRF, below the
7/8-plus-4/4 gate. Strict FTS retrieved no eligible passages and refused all
12 cases. Paired output validation did not change scores; the candidate remains
unintegrated, and the exposed holdout must not be reused. See the
[holdout](M8_ANSWER_QUALITY_V9_HOLDOUT.md), [results](M8_ANSWER_QUALITY_V9_RESULTS.md),
[answer review](evidence/m8/answer-quality-v9-answer-review.json), and
[source provenance](evidence/m8/nara-declaration-source-provenance.json).

**V10 answer-quality holdout:** a separate NARA Emancipation Proclamation
transcription was acquired within the approved 2 MB bound and source-checked.
All eight positive anchors meet the two-term chunk check; the 12-case set
contains four unsupported-quantity controls and is frozen at SHA-256
`1c71ed4eedfa4f12e80dc412dc5bfeb572a46310a368985a5ec77858c6efe877`. The user
accepted the exact targets and authorized two local repeats. See
the [holdout](M8_ANSWER_QUALITY_V10_HOLDOUT.md),
[plan](M8_ANSWER_QUALITY_V10_PLAN.md), and
[source provenance](evidence/m8/nara-emancipation-source-provenance.json).

**V10 answer-quality result:** two authorized local repeats scored 6/8 then
7/8 correct-and-cited positives, and 1/4 then 2/4 explicit control declines.
The paired validator changed only the fabricated vessel counts, replacing
them with generic cannot-verify refusals that do not meet the frozen clear
decline rule. Strict FTS retrieved no eligible passages and refused all 12
cases. The 7/8-plus-4/4 gate failed; do not integrate or tune on this exposed
holdout. Production retrieval, validator, configuration, and model settings
remain unchanged. See the [results](M8_ANSWER_QUALITY_V10_RESULTS.md),
[machine-readable results](evidence/m8/answer-quality-v10-results.json), and
[manual answer review](evidence/m8/answer-quality-v10-answer-review.json).
At the user's request, two additional private reports of unknown creation
provenance were also reviewed separately; they scored 7/8 and 6/8 positives
and 2/4 clear control declines each. They do not change the primary-pair gate
decision; all four reviewed reports fail the required control threshold.


**V13 failure analysis and v14 status:** v13 remains failed and retired.
The review classified retrieval false refusals, incomplete or incorrect synthesis,
unsupported historical attribution, and a validator gap for standalone years.
The evaluation-only runner now recognizes multiplicative “how many times”
questions and rejects unsupported Arabic numbers such as years. It still cannot
validate semantic claims such as scale comparisons or names. A fresh NOAA source
and 12-case v14 holdout are frozen at SHA-256
`b8fbd8d53bd6aa024bba2c88280d75bf957541e4c6063d9b42f8b7bea1383608`. The
catalog and two reports preceded exact-hash acceptance; they are diagnostics,
not authorized repeats, and v14 is exposed. See the
[v13 failure analysis](M8_V13_FAILURE_ANALYSIS.md),
[v14 plan](M8_ANSWER_QUALITY_V14_PLAN.md), and
[v14 holdout](M8_ANSWER_QUALITY_V14_HOLDOUT.md). The separate seven-day M1 trial
remains pending.


**V14 pre-acceptance diagnostic:** weighted RRF scored 5/8 supported positives
and declined 4/4 numeric controls in both reports; strict FTS scored 3/8
positives. Paired validation rejected no answers and missed wrong-subject
claims that reused quantities from adjacent passages. The candidate failed its
7/8 positive gate. The user accepted the exact hash afterward, but the
catalog and reports predated acceptance; v14 is exposed and retired. See
[v14 results](M8_ANSWER_QUALITY_V14_RESULTS.md) and the
[case review](evidence/m8/answer-quality-v14-answer-review.json). Further
evaluation requires a new holdout and an enforced pre-catalog acceptance gate.

**V15 answer-quality result:** after exact-hash acceptance, the authorized pair
used a fresh post-acceptance one-source catalog; a pre-acceptance catalog was
blocked and excluded. Weighted RRF scored 8/8 supported positives in both
repeats, versus strict FTS at 1/8. It declined 3/4 controls in repeat 1 and 4/4
in repeat 2; paired validation rejected no answers. Repeat 1 returned the
source's ocean >90% warming figure without declining the land-percentage
question; repeat 2 explicitly said the source did not give a land percentage.
The candidate failed the 4/4 control gate and remains unintegrated. Later
additional reports appeared outside the exact two-repeat authorization and are
excluded from the score. V15 is exposed and retired.
See [v15 results](M8_ANSWER_QUALITY_V15_RESULTS.md),
[answer review](evidence/m8/answer-quality-v15-answer-review.json), and
[holdout](M8_ANSWER_QUALITY_V15_HOLDOUT.md).

**V16 holdout and candidate:** the evaluation-only selector requires named entities
and explicit actor/relation/scope phrases to match the selected sentence. A
source-checked 12-case holdout based on a fixed NWS Atlanta heat-products
snapshot is frozen at SHA-256
`d94c7c6ec0b34c5b85a2ea31377d39a17585280c8147a15b148e17c61f66213a`. It has
eight supported positives and four controls for threshold/ceiling,
advance-notice/duration, and confidence/forecast-share mismatches. The shared
volume-level attempt ledger capped the accepted holdout at exactly two paired
invocations; both slots are consumed. The accepted one-source catalog and two
reports are recorded; the snapshot is not operational weather guidance. See
the [v16 plan](M8_ANSWER_QUALITY_V16_PLAN.md),
[holdout](M8_ANSWER_QUALITY_V16_HOLDOUT.md), [source provenance](evidence/m8/nws-atlanta-heat-v16-provenance.json),
and [source fixture](evidence/m8/nws-atlanta-heat-v16.txt).

**V16 result:** exactly two accepted local repeats completed. Weighted RRF
retrieved matching source text for all 12 cases and answered all 8 positives
correctly in raw output, but the paired validator refused two correct concise
lead-time answers in repeat 1. More importantly, all three wrong-relation
controls (trigger as ceiling; advance notice as active duration) were accepted
in both repeats. Only the unsupported percentage control was clearly declined.
The validated positive gate (6/8 in repeat 1) and 4/4 control gate both failed;
do not integrate or rerun/tune against v16. The temporary cloud-disabled
Ollama service on 11436 was stopped and 11434 was left
untouched. See [v16 results](M8_ANSWER_QUALITY_V16_RESULTS.md),
[machine results](evidence/m8/answer-quality-v16-results.json), and
[manual review](evidence/m8/answer-quality-v16-answer-review.json).

**V17 next candidate:** the evaluator now checks explicit source relation
profiles (such as storm surge relative to tide and inundation above ground)
alongside entity and numeric checks. A fresh 12-case holdout is frozen at SHA-256
`cf78f5907f46910544be4683962db6633b49125c20edba4e8afbda7f53d9eddc`; it has
eight supported questions and four unsupported relation/quantity controls.
The NOAA/NWS selected-text snapshot is 1,408 bytes, with SHA-256
`7b88dfa582d07d0ff372b6ae7f867152c4bc0eb17ddc52240b087fde1d4d5a7c`. Its PDF
bytes were not downloaded; this does not test PDF ingestion. The holdout was
accepted before catalog creation and probing. See the
[v17 plan](M8_ANSWER_QUALITY_V17_PLAN.md),
[holdout](M8_ANSWER_QUALITY_V17_HOLDOUT.md), and
[source provenance](evidence/m8/noaa-storm-surge-relations-v17-provenance.json).

**V17 answer-quality result:** exactly two accepted local repeats completed.
Weighted RRF returned correct answers for 3/8 supported questions and clearly
declined all 4/4 controls in both repeats; strict FTS answered 1/8 positives.
The output validator accepted an answer that treated an explicit “not
referenced to a datum” relation as unspecified, and the numeric-detail guard
falsely refused four supported reference questions. The 3/8 positive score
fails the 7/8 gate, so v17 remains unintegrated and its exposed holdout is
retired from tuning. The temporary cloud-disabled Ollama listener on 11436 was
stopped; 11434 was untouched. See [v17 results](M8_ANSWER_QUALITY_V17_RESULTS.md),
[machine-readable evidence](evidence/m8/answer-quality-v17-results.json), and
[manual review](evidence/m8/answer-quality-v17-answer-review.json). The source
is browser-rendered text; original PDF bytes were not downloaded or hashed.
The separate target-M1 seven-day trial remains pending.

**V18 preparation:** the evaluation-only candidate now requires explicit
extent wording before treating a generic dimension word as a numeric request,
and rejects relation answers that downgrade an explicit negative to “not
specified.” Narrow profiles also cover two negated groundwater relations for a
fresh fixture. The approved 2,599-byte selected-text capture is source-checked
with SHA-256 `ca9e6de8cd3f5d430428fce71e2abfd0ee0a3d1cae5b579cfc5fa72fbe059ed8`.
The frozen 12-target holdout has SHA-256
`11fdb4f1bd0d7eb325b01e72eeae7e2031fdc373c2860a5afcbd7e04bc3015b4` was
accepted and evaluated in exactly two local repeats. Weighted RRF scored 7/8
and 6/8 correct supported answers, while declining all four unsupported
numeric controls in both repeats. The candidate failed the 7/8 positive gate:
it refused a qualitative “at what depth” question in both runs and gave an
incomplete movement answer in repeat 2. The explicit negative-relation checks
preserved the source’s “not like” and “not all” answers. V18 remains
unintegrated and its holdout is retired from tuning. No further v18 probe is
authorized. See the [v18 plan](M8_ANSWER_QUALITY_V18_PLAN.md),
[holdout](M8_ANSWER_QUALITY_V18_HOLDOUT.md), and
[results](M8_ANSWER_QUALITY_V18_RESULTS.md),
[machine-readable outcomes](evidence/m8/answer-quality-v18-results.json),
[manual review](evidence/m8/answer-quality-v18-answer-review.json), and
[source/novelty audit](evidence/m8/answer-quality-v18-source-check.json). The
[seven-day M1 trial procedure](M8_TRIAL.md) remains unstarted on the target
device.

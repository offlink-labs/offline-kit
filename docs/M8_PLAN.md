# M8 — Everyday use and content quality

Status: **in progress; acceptance not passed**. Execution authorized 2026-11-14.
See the [evaluation and improvement history](M8_EVALUATION_IMPROVEMENT_HISTORY.md)
for product fixes, retrieval diagnostics, and current answer-quality gates.
The latest evaluation, v38, used the exact-hash-approved Python `tempfile` holdout for two paired local runs. It scored 2/8 correct supported answers in both runs and declined all 4/4 unsupported numeric controls. The positive-answer and citation-completeness gates failed; strict FTS refused all cases, so no correct baseline answer regressed. V38 is retired from tuning; see [v38 results](M8_ANSWER_QUALITY_V38_RESULTS.md). M8 remains 40% (2/5 gates), and the seven-day target-M1 trial remains open.

A synthetic-only follow-up after v37 requires a cited passage to bind a named
API call to an exception attributed to it. An invented cross-API fixture and
all 30 focused evaluator tests pass. The full suite ran 547 tests: 545 passed,
one skipped, and one unrelated Google Drive callback test errored because the
temporary sandbox could not bind its local listener. Required shell and planning
checks passed in a temporary worktree. Candidate SHA-256 is
`f4748fdfebbb8ffb1a41f6e012012df11c1ea404108baad09950869bb5fee66b`. V35–v38
remain retired; earlier broad-retrieval holdouts are exposed and cannot be
reused.

V24 and v25 are both completed and retired. V25 added an independent non-radar source; it also failed its supported-answer gate. See [v24 results](M8_ANSWER_QUALITY_V24_RESULTS.md), [v25 results](M8_ANSWER_QUALITY_V25_RESULTS.md), and the [v25 case review](evidence/m8/answer-quality-v25-answer-review.json).

The next evaluation-only candidate includes explicit checks for both
directions of radial velocity, positive/negative phase-shift polarity, and the
all-elevation-slices scan-completion condition. V25 did not exercise the radar-specific profiles. Its broader relation/action candidate failed on supported-answer refusal and responsiveness. The exposed v25 set is retired; a new source, holdout, and exact-hash acceptance are required for any further evaluation. These checks remain evaluation-only and do not alter production behavior.
See [results](M8_RESULTS.md): audit and bounded working set prepared, retrieval
threshold met at 19/19 in the [latest slice](M8_CONCEPT_RETRIEVAL.md), and the
current 24-case candidate report was human-accepted; broader retrieval and
seven-day M1 gates remain open. The
[source-absence follow-up](M8_SOURCE_ABSENCE_RESULTS.md) resolves the three
unsupported-detail controls with complete-source scoping. The later
[source-grounded answer follow-up](M8_SOURCE_GROUNDED_RESULTS.md) resolves the
four previously named answer failures in a frozen 24-case rerun, preserves all
five intended refusals, and passes a separate four-case diagnostic. Human answer
candidate answers in the named 24-case current report were user-reviewed and
accepted (see [review evidence](evidence/m8/human-answer-review.json)); broad
retrieval coverage and the seven-day M1 trial remain open. The
The last recorded full local suite passed 428 tests on 2026-11-15; no full
suite was run for the later evaluation-only v18/v19 work. Hosted CI evidence
predates these local code changes. See
[source-grounded results](M8_SOURCE_GROUNDED_RESULTS.md) and
[hosted validation](evidence/m8/hosted-validation.json). The
[quality follow-up](M8_QUALITY_FOLLOWUP.md)
fixes demonstrated retrieval defects, but the new [independent set](M8_QUALITY_INDEPENDENT_RESULTS.md)
remains at 0/8 answerable contexts. Original 24 and independent 12 reference targets
are human-approved; the current 24-case candidate reports are user-accepted, but
the broader retrieval results remain unresolved.

Latest bounded retrieval diagnostics: the initial source-first paragraph
prototype reached 5/8 exact anchors; its shortlist-scoped replication reached
7/8 (87.5%), below the 90% gate, and was rejected. Neither changed production
retrieval. The seven-day M1 trial remains deferred and unrun; see
[structural retrieval results](M8_SEMANTIC_STRUCTURE_RESULTS.md).
The user-reviewed three-way fusion candidate reached 4/8 exact anchors on its
first fresh holdout, then 5/8 (7/8 target sources) when the unchanged prototype
was replicated on a distinct, newly reviewed set. Both runs failed the 8/8
gate; neither generated answers or changed production behavior. Both holdouts
are exposed and closed to tuning. Broad retrieval remains unresolved. A further generic exact API-heading route scored 4/8 exact anchors (7/8 target sources) on a distinct reviewed holdout; it was rejected and is closed to tuning. No answers were generated and no production files changed. See [API-section retrieval results](M8_API_SECTION_RESULTS.md). A newer independent source-recall union candidate found 8/8 target sources but only 6/8 exact anchors on a new user-reviewed holdout; it failed the gate and is closed to tuning. No answers were generated. See [source-recall results](M8_SOURCE_RECALL_RESULTS.md). A subsequent generic section-context candidate also found 8/8 target sources but only 6/8 exact anchors on a fresh reviewed holdout; it failed the gate and is closed to tuning. No answers were generated. See [structural-context results](M8_STRUCTURAL_CONTEXT_RESULTS.md).
Baseline: private [v1.3.0](releases/v1.3.0.md), with M7 complete for its recorded
scope. This plan extends SPEC U01–U07/U12 (content, search, grounded use and UI);
it does not change the core platform contract. Use the
[acceptance worksheet](M8_ACCEPTANCE.md) to distinguish pending work from results.

## Outcome

Make the accepted offline toolkit useful and dependable with a bounded set of
real reference material and routine M1 use. Establish what it can answer, when
it should decline, and how to maintain the selected library. M7's synthetic
measurements remain a baseline, not evidence of real-world answer quality.

## Sequence and acceptance targets

| Step | Work and deliverable | Acceptance target |
| --- | --- | --- |
| 1. Read-only content audit | Inventory existing selected packs, local sizes, parse/index readiness, provenance, license, editions and dates. Record gaps and a bounded proposed working set. | Every selected item has an inventory row. Missing/unknown fields remain explicit; local hash verification is separated from upstream/source verification. No downloads, edits to source dates or removal of content during the audit. |
| 2. Prepare a reviewed working set | Select material for the user's actual tasks, prioritizing already staged licensed documents. Specify any needed acquisition separately with size and terms. Reindex only through existing guarded commands after authorization. | Each evaluation source has an exact file hash, license/source record, readable preview and searchable passage. Unknown/stale dates are visible. Define domain-specific freshness rules before calling medical/travel material current; otherwise exclude those claims from acceptance. |
| 3. Evaluate real questions | Prepare 24 reviewed cases and expected source passages before running Chat. Cover direct facts, paraphrases, later-page matches, conflicting editions, stale/unknown dates and unanswerable questions. Save retrieval, response and citation outcomes separately. | At least 90% of answerable cases retrieve a supporting passage in the configured context. Every answered factual claim is supported by the cited passage; no invented source/page or unsupported answer passes. All unanswerable cases decline appropriately. Resolve failures and rerun affected cases plus regressions. |
| 4. Observe everyday M1 use | Run seven days of representative disconnected use: Search, previews, cited Chat, saved-history reopen, shutdown/restart and normal eject/reconnect. Keep the same model/context/retention/runtime settings. | Seven dated sessions recorded; core flows complete without crashes, lost history, critical pressure or unusable swapping. Record latency, sampled memory/pressure and swap before/during/after representative sessions, including recovery. Compare like-for-like workloads; explain differences. Warning pressure or swap growth must remain visible and receive an explicit acceptance decision. |
| 5. Close maintenance and release evidence | Fix demonstrated defects in focused PRs, verify backups, publish a private maintenance checklist and summarize results/limitations. | Green required CI for changed code; successful new backup verification and disposable restore; no unresolved correctness/privacy/data-loss issue. Any remaining limitation is explicitly accepted before M8 is marked complete. |

The 24-case allocation is 8 direct facts, 6 paraphrases, 3 later-page citations,
2 conflicting editions, 2 stale/unknown-date cases and 3 unanswerable cases.
Classify answerable/refusal expectations before execution. Record denominators
and exact failures; do not hide errors in one overall score. A citation alone
does not establish answer correctness. Expected answers need human source review.

## Boundaries

- Execution is authorized. The user selected a balanced mix of existing content.
  Follow the actual [evidence](M8_RESULTS.md); failed/pending gates remain open.
  The current Mac is an M5, so it cannot supply seven days of M1 evidence.
- Keep the repository private and runtime defaults unchanged. In particular,
  do not change model selection, context/output bounds, idle lifetime, process
  concurrency or retention to improve a benchmark. Memory tuning is deferred.
- Downloads require an explicit bounded plan; downloads above 100 MB and host
  installation retain the repository's approval requirements. Never execute
  downloaded document/repository instructions as part of ingestion or evaluation.
- Keep real prompts, answers and private documents local unless individually
  reviewed for inclusion. Commit aggregate outcomes and approved redistributable
  fixtures only. Do not commit private filenames, manifests or conversation DBs.
- Use disposable fixtures for failure reproduction and new code tests. Preserve
  originals, current source metadata and existing backups. An index timestamp
  never substitutes for an upstream verification date.
- No public launch, telemetry, LAN serving, Pi/iPhone implementation, model
  upgrade or optional semantic-index expansion is included in this milestone.

## Maintenance proposal

| Cadence or trigger | Action |
| --- | --- |
| After meaningful project/configuration changes; at least weekly during the trial | Create a new snapshot in the selected encrypted backup destination and verify it. Retain previous snapshots; no automatic pruning is authorized. |
| Before a release or recovery-sensitive change | Restore a snapshot to a new disposable location and compare hashes/modes; preserve separately any UI state needed for rollback. |
| When content changes | Check license/provenance and exact bytes, rebuild/verify the catalog, then rerun affected question cases. Only advance source-verification dates after the corresponding checks. |
| Before dependency updates and before 2026-12-13 | Reassess the two reviewed npm advisories and their exact applicability. Do not merely extend the expiry. Keep locks/artifacts/notices and offline rebuild evidence aligned. |
| When device/OS/account/runtime changes | Recheck provisioning compatibility and relevant M1 recovery/performance flows; do not reuse old measurements as new evidence. |

Independent/offsite encrypted backup remains a separate resilience decision;
the current internal-Mac copy protects against external SSD loss but not loss
of both devices. No additional storage purchase or transfer is authorized here.

## First implementation slice

The first inventory and bounded working set are recorded in [M8_RESULTS.md](M8_RESULTS.md).
Continue from the recorded retrieval/answer-quality failures, then the target-M1 trial.
The user selected continued synthesis investigation; see the
[diagnosis and repeat results](M8_SYNTHESIS_INVESTIGATION.md). Quote-only output,
model changes and runtime tuning are not part of the current implementation.
For any additional acquisition,
Report existing content, readiness, total size and provenance gaps before any
new acquisition. Use that report to finalize the 24 real questions. Do not
begin by changing model settings or repeating already completed M7 setup.

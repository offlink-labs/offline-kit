# M8 retrieval and synthesis follow-up

Work began 2026-11-14 from `efd6fe0`, in the isolated
`codex/m8-quality-followup` worktree. This slice implements retrieval corrections,
evaluates one synthesis experiment, and re-evaluates both the unchanged default
and the staged Qwen3 candidate. It does not authorize a model switch or close M8.

The companion M8 task owns independent challenge fixtures, safety review and
integration validation. Its edition-coverage fix and prior evaluations are reused;
there is no duplicate download, repeated old model matrix or mobile work.
The original, previous holdout and six-case sets now inform regressions and are
no longer described as fresh blind tests. The companion's new challenge set is
reserved until implementation choices are fixed.

## Synthesis experiment

One evidence-first contract asked for short exact evidence quotations followed
by a synthesized answer. This differs from the prior task-specific reminders
and system-field experiment. It used seven historical problem questions plus
ten existing direct-evidence controls, twice on each model: **68 requests**.
All completed without service errors or output truncation, with the existing
2,048-token context and 256-token output bounds and native sampling parameters.

**Rejected; production prompt unchanged.** Qwen3 guessed an ambiguous speaker
in both repeats despite correctly refusing under the baseline prompt. It also
invented purported exact quotations in a version comparison, omitted required
qualifications and falsely claimed both compared editions lacked evidence when
one was supplied. The default Gemma model still misattributed speech, confused
version behavior and often echoed instructions instead of answering.

The exact prompt and fixed historical contexts were saved before requests. The
experiment manifest was written after first-repeat outputs were available and
records that timing limitation explicitly; it was not a preregistered study.
No independent new challenge results informed this prompt or its rejection.
An independent agent reviewed all responses; human answer acceptance is pending.

[Sanitized pilot evidence](evidence/m8/quality-synthesis-pilot.json) records
per-case findings, model/request counts, script/context/report hashes and observed
token bounds. Raw private answers stay under
`runtime/m8-quality-followup/` on the SSD. Quote membership is only an integrity
check: a genuine quote can still be assigned to the wrong speaker or omit a
qualifier. It must not replace claim-by-claim source review.

## Boundaries

No model, runtime, output/context, concurrency, idle or retention setting changes;
no downloads or source/catalog mutations. Model calls use the existing local
service. The inference client denies network access except localhost; this is
not physical disconnection or sandboxing of the pre-existing server. Tests use
disposable synthetic catalogs. Results are development-M5 evidence, not M1
latency/memory acceptance or seven real daily sessions.

## Implemented retrieval corrections

- Preserve exact, case-sensitive qualified API identity, including nested names;
  separate license prose, neighboring methods and prefix collisions cannot
  satisfy a split identifier. Exact-symbol explanatory prose remains eligible.
- Treat explicit source versions, chapters and list headings as scope constraints,
  rather than requiring locator wording inside an answer paragraph. Filter a
  requested edition before the bounded candidate limit.
- Keep complete identified API contracts, including later exceptions, or refuse
  when they do not fit. Recognized numbered HTML headings end the final contract
  in a group; they are not part of that method's explanation.
- Keep exclusions attached to their objects. Bind a requested heading to its
  actual section/page and a described speaker to a local attribution tag.
- Require known eligible verification for present-day guidance requests while
  keeping technical wording such as “current working directory” eligible.

The implementation retains all original questions and their refusal targets.
It does not encode benchmark names/answers, loosen candidate limits, or add
source-specific paraphrase substitutions. A discarded regular-file rewrite and
unsafe `-ing` stemming are not part of the final code. These are conservative
structural rules, not a general semantic parser: some legitimate paraphrases,
implicit relationships and unfamiliar layouts still refuse.

## Frozen re-evaluation

The final AI source hash is
`1ca60994fb5926695ab6a8833c27f15304609f8f75aeeb2502e70b6e9a026aaa`.
Both models used the unchanged production prompt, twice, on four retrieval sets
and the ten direct controls. No implementation/prompt changes followed exposure
to the new independent set.

| Retrieval set | Before | After, every repeat/model | Intended adapter refusals per repeat |
| --- | --- | --- | --- |
| Original | 19/19 | 19/19 | 5/5 |
| Earlier additional set | 7/8 | 8/8 | 4/4 |
| Former six-case holdout | 1/5 | 3/5 | 1/1 |
| New independent set | 0/8 | 0/8 | 4/4 |

The final run executed **256 cases**, producing **160 actual generations** and
**96 pre-generation refusals**. Of those refusals, 56 were intended and 40 blocked
answerable questions. The independent set made no model calls: its failures are
retrieval failures, not observations about either model's synthesis. Both its
pre-change and corrected retrieval were 0/8. Those eight sources are available
and indexed; the remaining gap is query/evidence selection rather than missing
files. [Independent results](M8_QUALITY_INDEPENDENT_RESULTS.md) preserve that limit.

No request errors or truncated generations occurred in the final reports.
That does not make their answers correct:

- **Default Gemma:** H02 now answers the missing-item error correctly, and CH01
  now answers the omitted-index/empty-list case. Shallow-copy, attribution,
  optional-qualification, false-support-refusal and version-comparison failures
  remain. The ambiguous-speaker direct control also remains wrong.
- **Evaluation-only Qwen3:** all ten direct controls pass both repeats, but the
  real-set name omission and lost qualifications remain. M8-19 now falsely says
  the supplied evidence cannot establish the comparison. H08 and CH05 omit
  required optional framing. M8-11 has an irrelevant additional chapter citation.
- H01/H03's unrelated API license/control-flow citations are removed. This is a
  bounded relevance improvement, not proof that every citation is relevant.
- CH02's regular-file paraphrase and CH04's implicit family-role attribution
  remain false retrieval refusals. No source-specific rule was added to force
  those cases through.

[Aggregate results](evidence/m8/quality-followup.json) contain per-case reviews,
report/code hashes, counts and limitations. Three independent reviewers split
Gemma, Qwen and the new challenge set; none used a model's self-review as factual
acceptance. Original and new reference-target approvals remain distinct from
candidate-answer acceptance, which has not passed.

## Verification and saved state

The full isolated suite passed **398 tests in 26.475 seconds**, with OS network
denial, zero failures/errors/skips. This includes 24 new synthetic regressions;
the focused M8 suite passed 74 tests. Shell syntax, both read-only plans, the
release guard (231 dependency records, three font notices), and whitespace
checks passed. The companion safety retest passed 13 probes on the same code
hash. Plan commands ran in the isolated checkout, where unstaged assets are
expected to be reported missing; they did not change production assets.

All eleven working-set source hashes, the catalog, frozen questions, lexical
assets and configuration hashes remained unchanged. Production `synthesis_prompt`
and `ask` are structurally identical to the starting code. Raw responses, runner
scripts and immutable evaluation modules are retained under
`runtime/m8-quality-followup/`; downloaded content is not added to Git.

**M8 remains open.** The next quality work must address broader question-to-passage
matching and source-faithful synthesis, with new untouched validation questions.
The 19/19 original score, passing unit tests and Qwen direct-control results
cannot substitute for those gates. No default change, M1 promotion or seven-day
trial acceptance follows from this slice.

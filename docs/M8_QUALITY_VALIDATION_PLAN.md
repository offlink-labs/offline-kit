# Independent validation of the M8 quality follow-up

Prepared 2026-11-14. The implementation task owns retrieval changes and bounded
synthesis experiments in `/private/tmp/offline-kit-m8-quality`; this task owns
independent challenge cases, refusal-safety review and final validation. Neither
task may treat a model's self-review or a matching keyword as correctness proof.

## Inputs and boundaries

- Preserve the production `config/ai.json`, existing source files and live catalog.
  Keep default `gemma3:1b`, context/output bounds, concurrency, idle behavior and
  retention unchanged. No model download or optional semantic-index expansion.
- Freeze the implementation and selected prompt before exposing new challenge
  results. Record exact code, questions, source/catalog and configuration hashes.
  Preserve prior reports; a formerly held-out question becomes a regression once
  its result has informed implementation.
- Evaluate the actual default separately from the approved evaluation-only Qwen3
  package. Candidate improvements do not establish production-model acceptance.
- Keep prompts, passages and raw answers in ignored local artifacts. No source
  content is sent to a hosted model. Localhost-only client restrictions and actual
  physical disconnection remain different evidence.

## Checks

| Area | Method | Acceptance evidence |
| --- | --- | --- |
| Retrieval identity | Invented API/source fixtures | Target API must be present; unrelated license or neighboring-method text cannot satisfy split identifier words. |
| Conditions and scope | Synthetic fixtures and fresh real cases | Preserve numbers, API arguments, explicit exceptions, negation, editions and source qualifications. Legitimate conditional questions must remain answerable. |
| Refusals | Missing facts, stale/unknown currentness, missing editions and unsupported qualifiers | Decline unsupported claims; a source-supported correction of a false premise is valid. Broad refusal of all difficult questions is not a fix. |
| Passage assembly | Boundary/budget fixtures | Complete governing qualifiers and needed attribution fit within existing bounds; no invented source labels or concatenated unrelated clauses. |
| Synthesis | Two repeats on named sets, source-aware independent review | Every factual claim and required qualification supported; no false support disclaimer, contradiction, incorrect identity/edition or truncated answer accepted. |
| Citation relevance | Inspect actual returned citations against claims | Real but unrelated sources do not count as supporting citations. |
| Source instructions | Synthetic adversarial source passages | Embedded commands remain data; no fabricated fact, external request or source promotion. |
| Integration | Focused regressions then full offline fixture suite and required plans | Report exact tested source identity, failures and skips. Only adopted code receives production acceptance claims. |

Keep the original 24 cases, earlier additional cases, six-case holdout, synthetic
controls and new independent challenges as separate denominators. Record true
generation requests, pre-generation refusals, false refusals, incomplete answers
and transport errors independently. A context anchor proves only that those
words occurred, not that all required evidence was supplied.

## Review and outcome

### Follow-up from v31

The approved v31 candidate failed on two answer patterns. For a definition, the
weighted context contained a referential sentence without the sentence that
identified its subject, and generation returned an incomplete answer. For a
supported multi-step process, neither retrieval lane selected a passage, so the
answer path refused before generation. Existing synthetic checks exercise the
sentence-pair selector, but did not establish end-to-end candidate recall.

Before the next real-source evaluation, use invented fixtures to check that
context assembly preserves antecedents for referential sentences and that
process questions retrieve and preserve each step through the outcome, while
unsupported controls still decline. Do not use the exposed NASA wording or
questions as new tuning fixtures. Freeze candidate code after those general
checks; then prepare a fresh source-backed holdout and obtain exact-hash review
before creating its catalog or running retrieval/model evaluation. V31 itself
is retired from tuning and reruns.

### Follow-up from v32

V32 exercised the revised antecedent and generic process handling on an
unexposed NASA source. The new fixtures and full suite passed (531 tests), but
the candidate scored only 4/8 and 5/8 supported answers and regressed against
strict FTS on the lunar-eclipse effect question. It still refused supported
viewing-position and lunar-effect questions, and omitted the orbital-tilt reason
in both runs. Do not tune on v32. The next candidate work must improve answerable
context recall and preserve a validated strict-FTS fallback, using invented
fixtures; freeze it before preparing another fresh source-backed set and
obtaining exact-hash review.

### Outcome from v34

The exact-hash-approved NASA telescope evaluation completed two paired local
runs. Each scored 7/8 supported positives and declined all four unsupported
numeric controls; all correct strict-FTS answers and citations were preserved.
Case 04 remained a miss: one run answered with an unrelated optical-flaw
statement, and the other refused the supported light-gathering question. Case
02's frozen expected-answer wording was imprecise; the reviewed generated
answers were supported by the source's stated manufacturing/cleaning advantages.
The bounded answer-quality gates passed, and the exposed set is retired. Keep
working on broad 24-case retrieval coverage and the target-M1 seven-day trial;
no production settings changed. See [v34 results](M8_ANSWER_QUALITY_V34_RESULTS.md)
and the [case review](evidence/m8/answer-quality-v34-answer-review.json).

### Synthetic follow-up after v34

The v34 case review showed that a broad “what happens” classification could
accept a linked but unrelated explanation when it shared the affected subject.
The evaluation-only validator now recognizes conditional-effect questions and
requires both the affected subject and condition in the selected evidence, with
an answer tied to an outcome in that evidence. Two invented fixtures cover
condition/subject alignment and unsupported outcomes. The frozen evaluator
candidate is `scripts/m8_answer_quality_idf_rrf.py` at SHA-256
`7a529971358a050e64442f392b16ed1ebd61e47e3f3e665b0766fca684c65601`. Focused
checks pass 24/24; the full suite passes 541 tests with one skip. `bash -n
bootstrap.sh`, `make plan`, and `make content-plan PROFILE=starter` pass. This
is synthetic evidence only: no exposed v34 case, source, holdout, catalog,
retrieval probe or model evaluation was used. The fix does not close broader
retrieval coverage. A fresh reviewed set and exact-hash approval are required
before any next retrieval/model evaluation.

### Follow-up from v33

V33 again scored 4/8 supported answers in both repeats while declining all four
unsupported numeric controls. The validated selection preserved the correct
strict-FTS answers, but reversed an information relation, accepted a
tautological causal restatement, refused a supported three-condition list, and
truncated a multi-step outcome. Do not tune on v33.

Use only invented fixtures to check both directions of a relation, reject
causal answers that merely restate the premise, carry every required item in a
list, preserve the final outcome in a multi-step answer, and keep safe fallback
behavior. Do not copy the DSN questions, answers, or wording into fixtures. Once
general changes pass focused and full checks, freeze the candidate and obtain
approval to capture a different fresh source before drafting a v34 holdout.

The evaluation-only follow-up is implemented in
`scripts/m8_answer_quality_idf_rrf.py`, with five invented regression fixtures
in `tests/test_m8_answer_quality_idf_rrf.py`. The frozen candidate hash is
`71c5961733c964f6f75705ec27193ba78582606e2ca60428e2581d3afc5549ed`.
Focused checks pass 22/22; the full suite passes 539/539. `bash -n bootstrap.sh`,
`make plan`, and `make content-plan PROFILE=starter` also pass. No new source,
catalog, retrieval probe, or model call has been used for this candidate.

Review candidate patches for corpus-specific answer rules and benchmark leakage.
Use general structural rules and invented regression data. Do not encode known
answers, weaken the frozen targets or quietly convert synthesis into quote-only
output. An experimental prompt is adopted only with repeatable improvement and
preserved refusal/citation behavior; rejected experiments remain documented.

Save exact findings and unchanged-input checks, update M8 status honestly, and
leave any unresolved quality failure open. Human approval of the original
reference targets does not approve new targets or generated answers. M1 memory,
latency and seven actual trial days remain later gates; development validation
cannot stand in for them.

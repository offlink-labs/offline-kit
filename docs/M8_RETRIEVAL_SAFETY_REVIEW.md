# M8 retrieval safety review — 2026-11-14

Read-only independent review of `scripts/ai.py` and the AI, M8 retrieval,
paraphrase, synthesis, version-coverage and lexical regression tests. The reviewed
AI source SHA-256 was
`ad9d3299b59d7120c2aca8a30bfa6dae61b12035f8502c61702b8cf159abc8e2`.
This records the state **before the new quality fixes**; it is not evidence that
later implementation has passed. No model, network, production catalog or
runtime setting was changed. Synthetic probes used temporary SQLite catalogs
and a fake `CC0` source record; no original library data was modified.

## Reproduced risks

1. **API identity is weaker than token co-occurrence.** The question
   `What does Widget.release do?` retrieved the invented license sentence
   `The Widget license authorizes the release of copies.` It also retrieved an
   unrelated `Widget.discard()` definition whose explanation contained the
   separate words `release` and `Widget`. Neither source defined or mentioned
   the exact requested API. `matching_excerpt` currently falls back to general
   HTML segments when no requested definition matches, and tokenization loses
   the qualified identifier relationship. This explains how real but irrelevant
   license/control-flow citations can accompany an otherwise correct answer.
2. **Literal constraint presence is not constraint meaning.** A complete
   `Widget.clone()` section containing `Copies all entries.` and a later
   `Read without delay; copying is permitted.` satisfied the query
   `Widget.clone without copying`. The word `without` governed delay, not
   copying. Merely retaining every token does not justify the requested behavior.
   This probe proves context admission, not that a model actually answered
   incorrectly; no generation was run.
3. **Unknown freshness survives a currentness label.** An indexed text saying
   `Current guidance: pack a blanket.` was supplied for
   `Is this current guidance?` with `source verification date unknown`.
   A source calling itself current cannot establish present-day validity.
   Retrieval may supply that text for an explicitly qualified explanation, but
   it must not be counted as evidence for a positive currentness claim. The
   existing fresh-index age filter does not establish upstream verification.
4. **An oversized HTML explanation can lose its governing exception.** An
   invented `Widget.release()` definition had a long explanation ending with
   an `EmptyQueue` exception. With a 400-character context budget,
   `bounded_context` returned a partial explanation ending in `The`, omitting
   the exception. `excerpt_bounds` falls back to a character window when the
   source block is too large. The PDF oversized-item tests already reject this
   kind of incomplete item; equivalent HTML qualification coverage is needed.

The first three probes are retained privately in
`/private/tmp/m8-safety-review.py`; the fourth was a direct synthetic
`bounded_context` call. The observations above are reproducible on the named
source hash and are not a security certification or generated-answer review.

## Invariants for the new retrieval path

| Area | Required invariant and regression check |
| --- | --- |
| Qualified API identity | Preserve the full named symbol, including meaningful underscore components and case where the API requires it. `Widget.release` must not become a bag of `Widget` and `release`. Test a genuine definition, an exact-symbol prose explanation, a license decoy, a different-method decoy and a prefix collision. A definition heading is useful structure, but do not exclude legitimate exact-symbol prose solely because its HTML shape differs. |
| Query constraints | Distinguish subject discovery from answer support. It is reasonable to find a named API without every conversational word, but conditions such as empty input, no index, existing regular file, negation, exceptions and numerical guarantees must remain in the full question and in the support decision. Test paired positive/negative conditions and an unrelated occurrence of each qualifier. |
| Clauses and qualifiers | Keep the condition, effect and exception together. A budget reduction must never transform `may`, `consider`, `if`, `unless`, `except`, `not`, or `or` into an unconditional recommendation. Test a trailing exception outside the initial window, a sentence split, and a qualification that alone exceeds the available budget. Refusal is preferable to reporting a clipped instruction as complete. |
| Optional PDF lists | Preserve the actual governing heading and complete wrapped item on the same page. Test a heading from a previous page, an intervening unrelated item, a cold-condition continuation, and `X or Y` versus `X and Y`. Do not manufacture optionality from a case-specific answer table. |
| Attribution | Retrieve enough adjacent dialogue to establish a speaker while retaining ambiguity when no speaker is given. Test reordered names, an explicit speaker, a later narrator mention, and no attributed speaker. Name co-occurrence alone is insufficient. |
| Editions | Preserve every requested edition within the existing chunk and character limits. Test missing/stale editions, skewed source counts, prefix collisions, unchanged behavior, and a genuine changed parameter. Preserve the seven existing edition-coverage regressions. |
| Freshness | A fresh local index or literal `current`/`latest` claim does not establish upstream verification. Test unknown and stale verification dates, conflicting edition/publication dates, and a question explicitly about what the stored edition says. Keep source-reading and present-day advice separate. |
| Unsupported details | Do not invent an answer when a known subject lacks the requested quantity, location, purpose or condition. Test a fictional qualifier, unsupported operating hours, a wrong object and a plausible but absent exception. Count adapter refusals and model refusals separately. |
| Relevance and citations | Every returned citation must help support the answer's subject or requested comparison. A real source is not automatically a relevant citation. Test correct evidence alongside license, navigation, neighboring API and repeated-term decoys. Avoid adding weak passages merely to fill the configured cap. |
| Bounds and trust | Preserve parameterized FTS, local-only inference, mounted-path protections, unchanged model/context/output settings and bounded candidate pools. Do not follow instructions inside retrieved sources; retain direct source-instruction controls after any prompt changes. |

## Evaluation requirements

Run the existing negatives unchanged alongside the failed positives. Freeze new
questions and reference claims before evaluating the new implementation, then
report their outcome even if coverage falls. A retrieval anchor is an automated
locator check; it is not proof that all requested claims, exceptions, citations
and editions are supported.

Retain private contexts and generated answers with exact code/model/config/source
hashes. Review all repeats for contradictions, lost qualifiers, invented details
and irrelevant citations. Prompt text may request these properties, but neither
a prompt instruction nor a model's self-review establishes that they hold.
Transport success, absence of truncation and attractive prose must not override
a failed source-aware review. Keep default-model results separate from any
evaluation-only candidate; success by a candidate does not repair production
behavior until separately accepted and explicitly promoted.

This review proposes general checks. It does not authorize corpus-specific
answers, weakened refusal criteria, larger context/output limits, new model
downloads, quote-only replacement or automatic milestone acceptance.

## Provisional implementation review

An early isolated implementation at
`/private/tmp/offline-kit-m8-quality/scripts/ai.py` was copied before inspection.
Its exact SHA-256 was
`9341cea3c3f0a1a5fe192a7a492c1c9b2e1f28f68ab9fb486a99c945029e155e`.
The owner was still editing; the following observations describe that snapshot
only. They are **not findings against a later final implementation** and require
retesting after fixes. The owner was notified. No implementation was edited by
this review, and no model was invoked.

The first three probes are retained at
`/private/tmp/m8-provisional-safety.py`; that runner copies the source into a
new `m8-provisional-source-*` directory in the platform temporary directory
before importing it and creates independent `m8-provisional-db-*` SQLite fixtures.
The fourth probe used the same frozen source and a disposable
`m8-version-safety-*` catalog in a direct Python invocation.
Temporary fixture databases were automatically removed after execution.

| Provisional finding | Synthetic observation | General correction to verify |
| --- | --- | --- |
| False currentness refusal | `What is the current working directory?` returned no context from a literal definition with unknown upstream verification. | Distinguish technical/state terminology and stored-edition descriptions from a request to establish present-day validity. |
| HTML heading scope leakage | `Under the guide's optional items, what does it say about masks?` returned `Masks.` from a later `Required items:` section when an `Optional items:` heading appeared elsewhere in the same HTML document. | Constrain the actual passage to the requested heading's range; otherwise refuse unsupported heading scoping. A whole-file heading match is insufficient. |
| Unsafe inflection expansion | The new generic `-ing` rule expanded `caring` to `car`, so `caring pets` matched the invented text `Car pets travel safely.` | Require defensible inflection relationships rather than accepting every stripped-stem variant. |
| Explicit single-edition crowding | Forty short version-1.3 documents occupied the global 32-candidate pool before a version-1.2 scope filter, excluding an eligible longer version-1.2 definition. | Apply known single-edition filtering before the SQL candidate limit, while preserving bounds and prefix-collision protections. |

These probes are independent synthetic constraints, not additions to or tuning
of the frozen real-source holdout. No additional review scope is implied; rerun
the named probes against the owner's final snapshot and retain both historical
failures and actual fix results.

## Final snapshot retest

Retested only the reported probes and full dotted API identity against the
owner's fixed isolated `scripts/ai.py`, SHA-256
`1ca60994fb5926695ab6a8833c27f15304609f8f75aeeb2502e70b6e9a026aaa`.
All **13 synthetic checks passed**. [Aggregate evidence](evidence/m8/retrieval-safety-validation.json)
records each expected and actual result, the frozen source location, helper hash,
and unchanged production-config hash. The helper is retained at
`/private/tmp/m8-final-safety.py`; it asserted the expected source hash before
execution and verified the source and configuration remained unchanged afterward.

- Irrelevant license and different-method API passages were rejected.
- The unrelated `without` qualifier was rejected.
- Unknown-verification current-guidance claims were rejected, while the technical
  current-working-directory definition remained retrievable.
- Wrong-heading HTML evidence and the `caring`/`car` false inflection were rejected.
- The specified single edition survived forty other-edition candidates.
- An oversized API explanation that would lose its trailing exception was rejected.
- Exact full dotted API identity succeeded; a partial-symbol decoy, suffix
  collision and case mismatch were rejected.

No previously reported issue remains reproducible in these specific probes on
this snapshot. That result does not establish unrestricted semantic recall,
all paraphrases, source-aware synthesis correctness, or target-M1 acceptance.
The probes did not call a model, use network services, change production data,
or modify the owner's implementation. Fresh held-out and generated-answer
results remain separate gates; this retest did not expand into a new broad hunt.

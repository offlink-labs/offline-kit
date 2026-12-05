# M5 Spanish ambiguity context review

**Date:** 2026-11-17  
**Status:** Contrastive outputs generated locally; both glossary-assisted repairs reviewed by the user.

## Purpose and method

This is a small diagnostic contrast set, not a representative quality benchmark. It checks whether explicit, phrase-scoped glossary entries help the intended reading without changing related counterexamples. The fixture is [m5-translation-ambiguity-contexts.json](../../../tests/fixtures/m5-translation-ambiguity-contexts.json). Bergamot ran through the local Node 22.23.5 sidecar and staged `es-en` model. No-glossary cases had no glossary entries; scoped cases used only their fixture entries.

## Findings

| Fixture case | Intended meaning | No-glossary output | Glossary-assisted output | Result |
|---|---|---|---|---|
| `bank-financial` | Financial institution opposite the park | Not run as a separate no-glossary contrast in this pass; the earlier reviewed output was “Please leave the package next to the bench in front of the park.” | “Please leave the package next to the bank across from the park.” | Earlier user review scored glossary output 10/10. |
| `bank-bench` | Wooden park bench | “Leave the package next to the wooden bench in front of the park.” | Same; no entry applied. | Correct sampled sense. |
| `para-stop-verb` | Whether the bus stops nearby | Earlier reviewed output: “Could you tell me if this bus to near the central library?” | “Could you tell me if this bus stops near the central library.” | Earlier user review scored glossary output 10/10. |
| `para-preposition` | Gift is for Marta | “This gift is for Marta.” | Same; bus phrase did not match. | Correct; confirms scoped non-interference. |
| `como-eat-verb` | I eat bread with my sister on Sundays | “Like bread with my sister on Sundays.” | “I eat bread with my sister on Sundays.” | User score: 10/10; no issues. |
| `como-how-adverb` | How to get to the central library | “How do I get to the central library?” | Same; no entry applied. | Correct sampled sense. |
| `bajo-under-preposition` | Package is under the table | “The package is under the table.” | Same; no entry applied. | Correct sampled sense. |
| `bajo-lower-verb` | I walk downstairs and leave the box downstairs | “Under the stairs and leave the box down.” | “I walk down the stairs and leave the box downstairs.” | User score: 9.5/10; minor added specificity (“walk”). Suggested alternative: “I go down the stairs and leave the box downstairs.” |
| `vino-wine-noun` | Wine is served at the table | “Wine is served at the table.” | Same; no entry applied. | Correct sampled sense. |
| `vino-come-verb` | Daniel came to the office Tuesday | “Daniel came to the office on Tuesday.” | Same; no entry applied. | Correct sampled sense. |

The contrast suggests that narrow glossary phrases can resolve sampled ambiguities without a global word substitution: `banco` remains “bench” in the wooden-bench sentence, and the bus-specific `para` entry does not affect `para Marta`. It also shows two more unassisted failure patterns (`como` as “eat”; `bajo` as “I go down”). These are individual examples only; do not infer general accuracy for these words or constructions.

## Suggested review

The user reviewed both glossary-assisted results for meaning, grammar, fluency, and terminology:

1. Spanish: *Como pan con mi hermana los domingos.*  
   Glossary-assisted English: “I eat bread with my sister on Sundays.” **Overall: 10/10.** Accurately preserves the activity, companion, and habitual timing; correctly reads *como* as the first-person form of *comer*. No issues.
2. Spanish: *Bajo las escaleras y dejo la caja abajo.*  
   Glossary-assisted English: “I walk down the stairs and leave the box downstairs.” **Overall: 9.5/10.** Accurate and fluent; “walk” adds a likely but unstated manner of movement. The reviewer suggested “I go down the stairs and leave the box downstairs.”

Both outputs correctly resolve their lexical ambiguity and preserve the intended meaning. There are now four user-scored glossary-assisted cases in this evaluation set: the earlier reviewed terms scored 10/10 each; these two scored 10/10 and 9.5/10.

## Engineering checks

- 19 focused Python unit tests passed.
- `node --check scripts/bergamot-sidecar.mjs`, Python byte-compilation, and `git diff --check` passed.
- Disposable fake-SSD CLI run passed for translation status, glossary translation, unsupported-pair error, and missing-glossary error. Temporary copied models/runtime were removed automatically.
- OS-level network denial could not be established: the host rejected `sandbox-exec` before execution in the prior attempt. The sidecar's explicit network fetch guard and local asset backing were exercised; this is not equivalent to OS network isolation.
- The available development host is Apple M5/24 GB, not the target 8 GB M1. Target cold/warm latency, RSS, memory pressure, and footprint acceptance remain open.

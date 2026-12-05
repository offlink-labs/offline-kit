# Bergamot quality mitigation spike

**Date:** 2026-11-17  
**Scope:** Investigate mitigations for the two material Spanish→English review failures.  
**Result:** Source clarification fixes both sampled cases. The exploratory variants here did not automatically rewrite input; a follow-up implements explicit, user-authored glossary entries. The quality finding remains, and the default must not switch until product acceptance.

## Local experiments

Ran seven source variants through the staged `es-en` model using the Node 22.23.5 sidecar and local-only backing. These are exploratory examples from the fixed review set, not a statistically meaningful quality comparison.

| Case | Spanish input variant | Bergamot output | Observation |
|---|---|---|---|
| Bus, original | `¿Podría decirme si este autobús para cerca de la biblioteca central?` | “Could you tell me if this bus to near the central library?” | Reproduces the reviewed grammar/meaning failure. |
| Bus, explicit reflexive verb | `¿Podría decirme si este autobús se detiene cerca de la biblioteca central?` | “Could you tell me if this bus stops near the central library?” | Correctly expresses the intended stop. |
| Bus, explicit stop phrase | `¿Podría decirme si este autobús hace parada cerca de la biblioteca central?` | “Could you tell me if this bus stops near the central library?” | Also correct in this example. |
| Bus, clarification | `¿Podría decirme si este autobús para (se detiene) cerca de la biblioteca central?` | “Could you tell me if this bus stops near the central library?” | The clarifying paraphrase resolves the ambiguity in this example. |
| Bank, original | `Por favor, deja el paquete junto al banco que está frente al parque.` | “Please leave the package next to the bench in front of the park.” | Reproduces the reviewed wrong destination for the reviewer-stated intent. |
| Bank, financial-branch wording | `Por favor, deja el paquete junto a la sucursal bancaria frente al parque.` | “Please leave the package next to the bank branch in front of the park.” | Resolves the financial sense, with a small wording change (“branch”). |
| Bank, explicit sense | `Por favor, deja el paquete junto al banco (institución financiera) que está frente al parque.` | “Please leave the package next to the bank (financial institution) in front of the park.” | Resolves the sense, but carries the parenthetical into the English output. |

## Mitigation assessment

1. **Expose ambiguity and allow source clarification.** For *banco*, the source sentence alone does not determine whether it means a financial bank or a bench. The safe general behavior is to let the user add context or choose a sense; a global `banco → bank` substitution would break valid bench references. For requests where the destination matters, the product can flag the unresolved word or ask which meaning is intended.
2. **Use narrowly scoped source normalization for known constructions.** For the reviewed transit construction, rewriting `el autobús para cerca de` as `el autobús se detiene cerca de` fixed the output. A rule must be restricted to a known transit sense and tested against counterexamples; broad replacement of `para` would corrupt valid uses as a preposition or other verb forms.
3. **Avoid unverified output repair.** A postprocessor could catch the exact malformed phrase “bus to near,” but that would only patch this wording. It would not detect other omissions or prove a safe correction. Until there is a reliable local validator, flag malformed critical translations for review rather than silently rewriting them.
4. **Do not assume the API supports prompts or glossaries.** The documented Bergamot WASM request accepts source/target/text plus HTML and optional quality-score settings; it does not document a prompt or terminology-control argument. A future glossary would need to be implemented in OFFLINE-KIT as explicit, reversible source-term protection or pre-editing, then evaluated for collisions and placeholder corruption. See the [Bergamot WASM API](https://github.com/browsermt/bergamot-translator/blob/main/wasm/module/README.md).
5. **Treat a larger model as a separate candidate.** Mozilla's model documentation describes `base` as higher quality and larger/slower than `base-memory`, and `tiny` as smaller with lower quality. The reviewed asset is `base-memory`. A larger model could be evaluated only if an appropriate supported `es-en` release is available, with its own hashes, license review, fixture evaluation, and M1 memory measurement. This is not a demonstrated fix for either error. See the [Mozilla model-family notes](https://github.com/mozilla/firefox-translations-models#model-types); that repository is archived and points evaluation work to `mozilla/translations`.

## Recommendation

Keep Bergamot opt-in and Argos as the configured default. For this sample, prefer explicit user context for ambiguous terms and narrow, opt-in source normalization for established domain patterns. Do not claim that these two corrections resolve the broader Spanish→English failures. Before reconsidering acceptance, add counterexamples for ambiguous *banco* and *para/como/bajo/vino*, review the resulting translations, and require a human check for high-consequence destination or travel instructions when ambiguity remains.

The offline local experiments changed no runtime configuration or staged model assets.

Follow-up: the opt-in glossary control now supports phrase-scoped explicit source-to-target choices in the Bergamot adapter. It does not silently reinterpret ambiguous words. See [local translation instructions](../../CONTENT.md) for usage.

The implemented glossary was exercised through the Python adapter and real Node 22 sidecar on the staged model with the complete eight-item fixture. It corrected the three targeted cases: “Please leave the package next to the bank across from the park,” “Could you tell me if this bus stops near the central library,” and “Marta booked 2 rooms for 3 nights at Hotel Alameda.” The other five outputs were unchanged, and the sidecar reported the three exact matched entries. The tracked [M5 glossary fixture](../../../tests/fixtures/m5-translation-glossary.json) makes this run reproducible. The CLI reports matched source/target terms to stderr. If a marker is altered, dropped, or duplicated, the sidecar withholds the translation. Focused checks passed: `python3 -W error::ResourceWarning -m unittest tests.test_ai tests.test_bergamot -v` (18 tests), `node --check scripts/bergamot-sidecar.mjs`, `python3 -m py_compile scripts/ai.py scripts/bergamot.py`, and a `make -n translate` command expansion. Existing SQLite cleanup warnings are emitted by unrelated test cases after the test run.

# M5 Spanish→English translation review

**Status:** Scored by reviewer on 2026-11-17; product acceptance remains open
**Engine:** Bergamot WASM, `@browsermt/bergamot-translator` 0.4.9  
**Runtime:** Node.js 22.23.5 arm64  
**Review set:** The same fixed eight-item fixture used for the English→Spanish evaluation.

These are the raw outputs from the opt-in Python-managed sidecar and staged local Mozilla models. Score each English translation from 1 to 10 for meaning preservation, omissions/additions, names/numbers, and readability. Record any material error. The bus-stop item appears grammatically malformed and deserves particular scrutiny. This is a single-engine quality review, not a blind comparison against Argos; the reverse Argos model was not staged because its package exceeded the per-file transfer cap.

## Item instruction-negation

**Spanish source:** No desconectes el router hasta que termine la copia de seguridad.

**English output:** Don't disconnect the router until the backup is finished.

**Score:** 10 / 10
**Notes:** Excellent translation; no meaning, grammar, fluency, tone, or terminology issues.

## Item date-and-time

**Spanish source:** El museo abre a las 9:30 el martes, pero la cafetería abre a las 10.

**English output:** The museum opens at 9:30 on Tuesday, but the cafeteria opens at 10.

**Score:** 9.5 / 10
**Notes:** Accurate and fluent. “Café” would sound more natural than “cafeteria” for a museum coffee shop.

## Item named-entity-and-number

**Spanish source:** Marta reservó 2 habitaciones por 3 noches en el Hotel Alameda.

**English output:** Marta booked 2 rooms for 3 nights at the Alameda Hotel.

**Score:** 9.5 / 10
**Notes:** Accurate and fluent; the word order changes “Hotel Alameda” to “the Alameda Hotel.” Preserve the hotel name exactly unless a recognized English name exists.

## Item conditional-safety

**Spanish source:** Si la carretera está inundada, toma el tren en lugar de conducir.

**English output:** If the road is flooded, take the train instead of driving.

**Score:** 10 / 10
**Notes:** Fully accurate and natural; preserves the flooded-road condition and train recommendation.

## Item ambiguous-word

**Spanish source:** Por favor, deja el paquete junto al banco que está frente al parque.

**English output:** Please leave the package next to the bench in front of the park.

**Score:** 6 / 10
**Notes:** Given the intended destination is a financial bank opposite the park, translating “banco” as “bench” changes the destination and is a major semantic error. The Spanish source is ambiguous without context. “Across from the park” would express the intended location more precisely.

**Suggested translation for the stated intent:** “Please leave the package next to the bank across from the park.”

## Item polite-request

**Spanish source:** ¿Podría decirme si este autobús para cerca de la biblioteca central?

**English output:** Could you tell me if this bus to near the central library?

**Score:** 5 / 10
**Notes:** Major grammatical error and semantic omission: “para” (stops) is missing, leaving the subordinate clause without a verb. The polite opening and other entities remain, but a traveler cannot tell whether the bus stops near the library.

**Suggested translation:** “Could you tell me if this bus stops near the central library?”

## Item quantity-and-exception

**Spanish source:** Todos los huéspedes recibieron una llave excepto Daniel, cuya llave está en recepción.

**English output:** All guests received a key except Daniel, whose key is in reception.

**Score:** 9.5 / 10
**Notes:** Meaning and exception are preserved. “In reception” is understandable, though “at reception” or (US) “at the front desk” is more idiomatic.

## Item measurement-and-negation

**Spanish source:** La botella contiene 750 mililitros; no es una botella de 1 litro.

**English output:** The bottle contains 750 milliliters; it is not a 1 liter bottle.

**Score:** 9.5 / 10
**Notes:** Measurements and negation are preserved. Add a hyphen in the compound adjective: “a 1-liter bottle.”

## Summary

- Scores: item 1 10/10; item 2 9.5/10; item 3 9.5/10; item 4 10/10; item 5 6/10; item 6 5/10; item 7 9.5/10; item 8 9.5/10.
- Mean: 8.63 / 10.
- Would you accept this direction for local use? ___
- Required changes or exclusions:

The reviewer identified two material item-level problems: item 5 selects “bench” where the stated intended destination is a financial bank (the Spanish source is ambiguous without that context), and item 6 omits “stops,” producing an ungrammatical and less usable question. Other deductions were minor naturalness, proper-name, or style issues. The mean alone should not obscure these failures.

## Follow-up benchmark suggestion

Add examples testing ambiguous Spanish verb forms such as *para*, *como*, *bajo*, and *vino*, with context that disambiguates their grammatical role.

## Glossary-assisted candidates for reviewer re-score

These outputs use the explicit phrase mappings in [`m5-translation-glossary.json`](../../../tests/fixtures/m5-translation-glossary.json). They are scored separately from the original, no-glossary outputs above; the original baseline remains 8.63/10.

### Item 3 — Proper name

**Spanish:** Marta reservó 2 habitaciones por 3 noches en el Hotel Alameda.

**Glossary-assisted English:** Marta booked 2 rooms for 3 nights at Hotel Alameda.

**Score:** 10 / 10
**Notes:** Accurate and fluent; all quantities, tense, and proper names are preserved. No revisions needed.

### Item 5 — Intended financial-bank meaning

**Spanish:** Por favor, deja el paquete junto al banco que está frente al parque.

**Glossary-assisted English:** Please leave the package next to the bank across from the park.

**Score:** 10 / 10
**Notes:** The glossary correctly selects the financial-bank sense; the location and delivery instruction are preserved naturally.

### Item 6 — Bus stop

**Spanish:** ¿Podría decirme si este autobús para cerca de la biblioteca central?

**Glossary-assisted English:** Could you tell me if this bus stops near the central library?

**Score:** 10 / 10
**Notes:** Correctly interprets `para` as “stops,” preserving the polite question and distinction between stopping near the library and merely traveling nearby.

### Glossary-assisted summary

- Scores: items 3, 5, and 6 each 10/10.
- Mean for the three rescored items: 10/10.
- Mean for the full eight-item fixture using these glossary corrections and the unchanged prior scores for the other five items: 9.81/10.
- These results validate only the explicit terms in this glossary. New ambiguous terms still require reviewed glossary entries or clarification.

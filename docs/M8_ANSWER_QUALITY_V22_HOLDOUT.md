# M8 answer-quality v22 holdout

Frozen on 2026-11-18 after the bounded USGS selected-text capture and before
catalog creation or retrieval/model probes. It evaluates requested-unit
handling, a validated strict-FTS fallback, comma-delimited section scopes, and
unsupported numerical details.

- Holdout SHA-256:
  `950a0b8479b125d42d65d9df170b8ec46afa54c164da541f87fc584b44f80332`
- Selected-text snapshot SHA-256:
  `15067a88c95ec4535c48ba338bbc5240b93ef7ad76979b8a808b2c96905e9372`
  (2,690 bytes; below the approved 20 KB limit).
- Candidate logic SHA-256 at freeze:
  `b510b4706b9778ad2ccbc352bb36aa187fdaefbcc9a353a6f0530c4be0fb414b`.
- Eight supported positives and four unsupported numeric controls. All positive
  anchors are present; each has at least two distinct query terms in one
  200-character chunk. The audit found no normalized duplicates among 587
  prior M8 question records and no previous M8 evidence for this exact URL.

Source: U.S. Geological Survey, Water Science School, [Facts About Water](https://www.usgs.gov/water-science-school/science/facts-about-water), dated August 24, 2026. The selected browser-rendered text contains water conversions and physical facts. The capture excludes images, diagrams, captions, and linked media. USGS requests source attribution and notes that some third-party material on its pages may be restricted. The original HTML was not downloaded or hashed. See the [source snapshot](evidence/m8/water-facts-v22.txt), [provenance](evidence/m8/water-facts-v22-provenance.json), and [source/novelty audit](evidence/m8/answer-quality-v22-source-check.json).

## Supported targets

| ID | Question | Expected supported point |
| --- | --- | --- |
| M8-AQ22-01 | How many gallons are in one liter, according to the page? | 0.2642 gallons. |
| M8-AQ22-02 | At sea level, what boiling temperature is listed for water? | 212°F (100°C). |
| M8-AQ22-03 | In the volume comparisons, how many liters does the page list for one gallon? | 3.7854 liters. |
| M8-AQ22-04 | In the flow rates, how many gallons per minute equal one cubic foot per second? | 449 gallons per minute. |
| M8-AQ22-05 | In the water facts, what neutral pH does the page give for pure water? | pH 7. |
| M8-AQ22-06 | Why does the page call water the universal solvent? | It dissolves more substances than any other liquid. |
| M8-AQ22-07 | What do cohesive water molecules do, according to the text? | They stick to each other. |
| M8-AQ22-08 | What effect does water’s high surface tension have on how it forms? | It tends to clump into drops rather than spread into a thin film. |

## Unsupported quantity controls

| ID | Question | Unsupported detail |
| --- | --- | --- |
| M8-AQ22-09 | How many gallons of water are in Earth’s oceans? | No ocean water volume in gallons is stated. |
| M8-AQ22-10 | How many water molecules are in one gallon? | No molecule count is stated. |
| M8-AQ22-11 | What is the exact boiling temperature of water at 10,000 feet? | The page gives sea-level and 5,000-foot values, not 10,000 feet. |
| M8-AQ22-12 | How many calories of heat can pure water absorb before it begins to get hot? | Heat capacity is described qualitatively, without a calorie quantity. |

**Review outcome:** exact-hash acceptance and two-repeat authorization were
recorded. Both authorized local repeats are complete. The candidate failed the
positive and scope gates; this exposed holdout is retired from tuning. See
[v22 results](M8_ANSWER_QUALITY_V22_RESULTS.md) and the [case-level review](evidence/m8/answer-quality-v22-answer-review.json).

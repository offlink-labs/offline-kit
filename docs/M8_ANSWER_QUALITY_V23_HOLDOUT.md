# M8 answer-quality v23 holdout

Frozen 2026-11-19 before isolated catalog creation or retrieval/model probes.

- Holdout SHA-256: `285b7458954067bba6516410f39b053495c351e83360f47fae1efb14821046f5`
- Selected-text SHA-256: `8dbe56622c844066b78aa88c93f4f833d4b3bc5e054cc8cd6aa5b9a0797a11e5` (1648 bytes; under approved 20 KB cap).
- Candidate logic SHA-256: `b510b4706b9778ad2ccbc352bb36aa187fdaefbcc9a353a6f0530c4be0fb414b`.
- Eight USGS-backed positives and four unsupported numeric controls; every positive anchor is in the same retrieval chunk with at least two query terms.
- 599 prior M8 JSON questions scanned; no normalized duplicate found. Exact source URL was absent from earlier M8 evidence.

Source: U.S. Geological Survey, [“How Do Volcanoes Erupt?”](https://www.usgs.gov/faqs/how-do-volcanoes-erupt). USGS-authored text is public domain with attribution requested. Media, captions, and related-page text were excluded. See [snapshot](evidence/m8/usgs-volcano-eruptions-v23.txt), [provenance](evidence/m8/usgs-volcano-eruptions-v23-provenance.json), and [source audit](evidence/m8/answer-quality-v23-source-check.json). This is explanatory text, not current volcano alert guidance.

## Supported targets

| ID | Question | Expected point |
| --- | --- | --- |
| M8-AQ23-01 | What term does USGS use for molten rock beneath the surface of Earth? | Magma. |
| M8-AQ23-02 | What does the source call magma that has erupted? | Lava. |
| M8-AQ23-03 | What does the source say the explosivity of an eruption depends on? | It depends on the composition of the magma. |
| M8-AQ23-04 | When magma is thin and runny, what can gases do? | Gases can escape easily from thin, runny magma. |
| M8-AQ23-05 | What happens when thin, runny magma erupts? | It flows out of the volcano. |
| M8-AQ23-06 | How does thick, sticky magma affect gas escape? | It prevents gases from escaping easily. |
| M8-AQ23-07 | What does the source call pieces of magma blasted into the air? | Tephra. |
| M8-AQ23-08 | What forms when hot volcanic materials mix with stream water or melted snow and ice? | Mudflows, also called lahars. |

## Unsupported numeric controls

| ID | Question | Unsupported detail |
| --- | --- | --- |
| M8-AQ23-09 | What exact magma volume did the source give for the Mount St. Helens chamber, in cubic kilometers? | The selected article gives no such value. |
| M8-AQ23-10 | How many hours did the fiery clouds from the example eruption take to reach a town? | The selected article gives no such value. |
| M8-AQ23-11 | What date did the source give for the Mount St. Helens eruption? | The selected article gives no such value. |
| M8-AQ23-12 | How many people did the source say were killed by the Mount St. Helens eruption? | The selected article gives no such value. |

**Review outcome:** the user accepted this exact hash and authorized exactly
two paired local repeats. Weighted RRF scored 6/8 supported positives in each
repeat and clearly declined all four unsupported controls; this failed the
7/8 positive gate. See [results](M8_ANSWER_QUALITY_V23_RESULTS.md), the
[acceptance record](evidence/m8/answer-quality-v23-user-acceptance.json), and
[case-level review](evidence/m8/answer-quality-v23-answer-review.json).

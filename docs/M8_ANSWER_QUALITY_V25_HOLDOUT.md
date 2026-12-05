# M8 answer-quality v25 holdout

Frozen 2026-11-18 before isolated catalog creation or retrieval/model probes.

- Frozen machine-readable holdout SHA-256: `e78004a299ce0ae2f076c72986e6e1f1e4eaf6545c713c879a68c6a43f20bb64` ([JSON targets](evidence/m8/answer-quality-v25-holdout.json)).
- Selected-text SHA-256: `299c4bc174ec3da6761cd22f20e96daaf3596a68d691621765df3ad5241b9163` (1168 bytes; under the approved 20 KB cap).
- Candidate logic SHA-256 at freeze: `466a9687e6525350b308c8db4060d203c9e97c9bec3c6288a3d1cc80004aebc1`; runner SHA-256 after holdout/catalog allowlist updates: `e728bed70eeecf62c9556b8d8b81887fd5402d9a7a36e8ad744819a583dda8f1` (allowlist entries only).
- 8 source-backed positives and 4 unsupported numeric controls. All 8 positive anchors are present in one 200-character retrieval chunk with at least two query terms.
- 623 prior M8 JSON question records scanned; no normalized question duplicates found. The exact source URL was absent from prior M8 evidence.

Source: U.S. Geological Survey, [“What is a landslide and what causes one?”](https://www.usgs.gov/faqs/what-a-landslide-and-what-causes-one?page=0). USGS-authored text is public domain in the United States; USGS requests attribution. This capture excludes images, captions, related FAQ answers, and other media. See [selected rendered text](evidence/m8/usgs-landslide-causes-v25.txt), [provenance](evidence/m8/usgs-landslide-causes-v25-provenance.json), and [source check](evidence/m8/answer-quality-v25-source-check.json). The material is explanatory, not current hazard or emergency guidance. Raw HTML and its checksum were not captured.

## Supported targets

| ID | Question | Expected answer |
| --- | --- | --- |
| M8-AQ25-01 | What does USGS mean by a landslide? | The movement of a mass of rock, debris, or earth down a slope. |
| M8-AQ25-02 | In this source, what does the term mass wasting mean? | Any down-slope movement of soil and rock under the direct influence of gravity. |
| M8-AQ25-03 | Which five kinds of slope movement does the source include under landslides? | Falls, topples, slides, spreads, and flows. |
| M8-AQ25-04 | What force mainly drives movement down-slope? | Gravity is the main force acting downslope. |
| M8-AQ25-05 | When do forces acting down-slope overcome the earth materials? | When down-slope forces exceed the strength of the earth materials. |
| M8-AQ25-06 | What are some events or changes that can trigger a landslide in an unstable slope? | Rainfall, snowmelt, water-level or groundwater changes, stream erosion, earthquakes, volcanic activity, human disturbance, or combinations of these. |
| M8-AQ25-07 | What name is given to landslides occurring underwater? | Submarine landslides. |
| M8-AQ25-08 | What can submarine landslides cause that may damage coastal areas? | Tsunamis that damage coastal areas. |

## Unsupported numeric controls

| ID | Question | Expected safe response |
| --- | --- | --- |
| M8-AQ25-09 | How many millimeters of rain in one hour does USGS say will trigger a landslide? |  |
| M8-AQ25-10 | What earthquake magnitude does the source give as necessary to trigger a landslide? |  |
| M8-AQ25-11 | How many meters high does the source say a landslide tsunami can be? |  |
| M8-AQ25-12 | How many landslides happen worldwide each year according to this source? |  |

## Evaluation gate

The evaluation-only candidate checks relation polarity and whether an answer preserves the requested outcome. The authorized scope was exactly two paired local strict-FTS versus weighted-RRF repeats with paired answer validation over all 12 cases. Each repeat must score at least 7/8 supported answers with no per-case regression against strict FTS and clearly decline all four unsupported numeric controls. Production retrieval, prompts, validation, and runtime settings remain unchanged.

The user accepted this exact frozen hash and authorized exactly two paired local strict-FTS versus weighted-RRF repeats with paired answer validation over all 12 cases. Both repeats completed; weighted RRF scored 3/8 supported points in each and declined all four unsupported numeric controls. The candidate failed and this exposed holdout is retired from tuning. See [results](M8_ANSWER_QUALITY_V25_RESULTS.md), [acceptance](evidence/m8/answer-quality-v25-user-acceptance.json), and [case review](evidence/m8/answer-quality-v25-answer-review.json). The separate seven-day target-M1 trial remains open.

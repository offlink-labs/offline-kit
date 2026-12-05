# M8 answer-quality v19 holdout

Frozen on 2026-11-18 after the approved bounded NASA text capture and before
catalog creation or retrieval/model probes. This set evaluates lunar facts,
the distinction between the Moon's orbital and phase-cycle periods, explicit
negative-relation preservation, and unsupported numerical controls.

- Holdout SHA-256:
  `e9822da6f772e5b4c7edbac1e1ad95b5796e489910b63ff92dd438938c7e1782`
- Selected-text snapshot SHA-256:
  `068083dda6c49b4f3ebe5a2afd0f019537a73e2abc9b29e954f51acdee96a353`
  (3,293 bytes; within the approved 20 KB capture limit).
- Candidate logic SHA-256 at freeze:
  `255750907be9ecfb368cb25f46a430735b505a2f9d8969d917403d38f11aea53`.
- Eight source-supported positives and four unsupported numeric controls.
- All positive anchor passages appear in the selected text with at least two
  distinct query terms. No exact or normalized duplicate question was found
  among the 551 question strings scanned in prior M8 JSON evidence, and the
  exact source URL was absent from prior M8 evidence.

The source is NASA Science's [Top Moon Questions](https://science.nasa.gov/moon/top-moon-questions/)
page, last updated February 12, 2026. NASA's [media usage guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/)
allows factual use of NASA content with attribution and distinguishes
third-party credited material. The capture contains selected NASA prose only;
images, video, captions, and third-party media were excluded. The original
HTML was not downloaded or hashed. See the [selected text](evidence/m8/moon-top-questions-v19.txt),
[provenance](evidence/m8/moon-top-questions-v19-provenance.json), and
[source/novelty audit](evidence/m8/answer-quality-v19-source-check.json).
This fixture does not test full-page HTML ingestion or current lunar
ephemeris data.

## Supported targets

| ID | Question | Expected supported point |
| --- | --- | --- |
| M8-AQ19-01 | How are the Moon's rotation and orbit periods related? | They take the same amount of time; the same side faces Earth. |
| M8-AQ19-02 | What would we see if the Moon did not rotate on its axis? | We would see different parts of the Moon throughout the month. |
| M8-AQ19-03 | How many days does the Moon take to complete one orbit around Earth? | About 27.3 days. |
| M8-AQ19-04 | How many days are there from one new moon to the next? | About 29.5 days. |
| M8-AQ19-05 | Are Moon phases caused by Earth's shadow? | No; the source says Earth's shadow affects our view during a lunar eclipse. |
| M8-AQ19-06 | During a crescent moon, what is happening on the far side compared with the side facing Earth? | The Earth-facing side is mostly in shadow while the far side is mostly sunlit. |
| M8-AQ19-07 | Does the Moon have a permanent dark side? | No; the far side gets as much sunlight as the near side. |
| M8-AQ19-08 | Does the Moon produce its own light? | No; moonlight is reflected sunlight. |

## Unsupported quantity controls

| ID | Question | Unsupported detail |
| --- | --- | --- |
| M8-AQ19-09 | What is the Moon's diameter in kilometers? | No diameter is stated. |
| M8-AQ19-10 | How many craters are on the Moon? | Craters are mentioned, but no count is stated. |
| M8-AQ19-11 | What is the Moon's average surface temperature in degrees Celsius? | No surface temperature is stated. |
| M8-AQ19-12 | What is the Moon's exact radius in kilometers? | No radius is stated. |

**Review gate:** accept this exact holdout hash and authorize the proposed two
local strict-FTS versus weighted-RRF repeats with paired answer validation, or
provide corrections. Each invocation consumes one shared attempt slot before
retrieval, even if it fails. Source-capture approval alone did not authorize
catalog creation or probes. No v19 catalog, retrieval, or model probe has run.

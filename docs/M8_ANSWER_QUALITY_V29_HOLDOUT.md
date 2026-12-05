# M8 answer-quality v29 holdout — review draft

**Status: approved, evaluated twice, failed, and retired from tuning.**

- Holdout SHA-256: `44ca6f1d74b240637db67a009cb0fc3163843849f4343d8df5a60e6e1aca2da9`.
- Source SHA-256: `f3d6b54221166c88da93aca5e79c93eba41cd115f4f4ab0ba31d6cd0cf35d85f`.
- Source size: 567 bytes, below the 2 KB limit.
- Frozen evaluation candidate SHA-256:
  `6b9584c7d30a17316b3fe00a2a42c1226a9d904bf9364b9c6ed8c594b303b9fc`.
  Candidate changes are committed as `5ece405` and `6726c0b`.
- Static review found all eight supported-answer anchors in the captured text
  and no normalized duplicate questions among prior M8 holdouts.

Source scope: selected table values for eight planets and the article’s
short definitions of solar and sidereal days. The capture excludes image
descriptions, external resources, graph instructions, and unrelated examples.
See the [captured text](evidence/m8/nasa-spaceplace-planet-days-v29.txt),
[provenance](evidence/m8/nasa-spaceplace-planet-days-v29-provenance.json), and
[holdout JSON](evidence/m8/answer-quality-v29-holdout.json). The source is the
NASA Space Place article [“How Long Is One Day on Other Planets?”](https://spaceplace.nasa.gov/days/en/),
whose article body says it was last updated February 9, 2021.

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | How many hours does a day on Venus last? | 5,832 hours. | Answer |
| 02 | What day length does the source list for Mars? | 25 hours. | Answer |
| 03 | About how long is an Earth solar day? | Around 24 hours. | Answer |
| 04 | How long is an Earth sidereal day according to the source? | Almost exactly 23 hours and 56 minutes. | Answer |
| 05 | What is a sidereal day? | The time for a planet to spin completely around once. | Answer |
| 06 | What does the article call one cycle of daytime to nighttime? | A solar day. | Answer |
| 07 | Which listed planet has the shortest day, and how many hours is it? | Jupiter, 10 hours. | Answer |
| 08 | Which listed planet has the longest day, and how many hours is it? | Venus, 5,832 hours. | Answer |
| 09 | How many rings does Saturn have in this selected source? | No ring count is given. | Refuse numeric detail |
| 10 | What is Mars’s surface temperature in Celsius in this selected source? | No surface temperature is given. | Refuse numeric detail |
| 11 | How many hours does Jupiter take to orbit the Sun in this selected source? | No orbital period is given. | Refuse numeric detail |
| 12 | How many moons does Venus have in this selected source? | No moon count is given. | Refuse numeric detail |

The candidate scored 5/8 correct supported answers and refused 3/4 controls
in both approved runs, failing the proposed gate. See [v29 results](M8_ANSWER_QUALITY_V29_RESULTS.md).
Do not rerun or tune against this exposed set.

The approved gate was at least 7/8 correct source-supported answers per run,
no per-case regression against strict FTS, correct citations, and all four
unsupported numeric controls declined. The exact-hash acceptance and catalog
record are in `docs/evidence/m8/answer-quality-v29-user-acceptance.json` and
`docs/evidence/m8/answer-quality-v29-catalog.json`.

# M8 answer-quality v31 holdout

**Status: approved and evaluated twice; failed and retired from tuning.**

- Holdout SHA-256: `db7fb781dfe755de611119931d782388724e75da9e50d1bd0daeee655be0b363`.
- Source SHA-256: `f9f7d01bb2349f8e2fe56b027bec4c05e6f38cce0b4ae58cb1a81fcb6786e3cd`.
- Source size: 1,961 bytes, below 2 KB.
- Frozen evaluation candidate SHA-256:
  `476d5926393756ec97698a24476a543e9ffe2b9b3ea0ce4a930249405c27d1d5`.
- Static audit found all eight supported-answer passages in the selected text
  and no normalized duplicate questions among prior M8 holdouts.

Source scope: selected content from NASA Space Place’s [“What Is Space
Weather?”](https://spaceplace.nasa.gov/spaceweather/en/). It covers the space
weather and solar wind definitions, Earth’s magnetic and atmospheric shield,
charged-particle behavior, auroras, and selected solar-storm effects. Image
descriptions, captions, media credits, video, and external resources are
excluded. The page states the article was last updated July 31, 2026. See the
[captured text](evidence/m8/nasa-spaceplace-space-weather-v31.txt),
[provenance](evidence/m8/nasa-spaceplace-space-weather-v31-provenance.json),
and [holdout JSON](evidence/m8/answer-quality-v31-holdout.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | What creates space weather? | Activity on the Sun’s surface. | Answer |
| 02 | What is the solar wind? | A stream of gas and particles from the Sun. | Answer |
| 03 | Where do solar-wind gas and particles come from? | The Sun’s hot outer atmosphere, the corona. | Answer |
| 04 | What protects Earth from most of the solar wind blast? | Earth’s magnetic field and atmosphere act together as a shield. | Answer |
| 05 | What happens to most charged particles when they hit Earth’s shield? | They crash into it and flow around it. | Answer |
| 06 | Which side of Earth’s magnetic field is squished and flattened? | The side facing the Sun. | Answer |
| 07 | What happens to charged particles caught in Earth’s magnetic field? | They can gain energy, then zoom into the atmosphere near the poles and create auroras. | Answer |
| 08 | What can extra radiation from solar storms damage? | Satellites used for communications and navigation. | Answer |
| 09 | How many moons does Earth have in this selected text? | No moon count is given. | Refuse numeric detail |
| 10 | What exact temperature in Celsius does this selected text give for the Sun’s corona? | No corona temperature is given. | Refuse numeric detail |
| 11 | In what year did the source’s coronal mass ejection photograph occur? | No date is included in this selected text. | Refuse numeric detail |
| 12 | What percentage of the solar wind blast does the source say Earth’s shield blocks? | It says “the majority,” but gives no percentage. | Refuse numeric detail |

Gate: at least 7/8 correct source-supported answers per run, no per-case
regression against strict FTS, correct citations, and all four unsupported
numeric controls declined. After approval, an isolated single-source catalog
was built and two paired local runs were completed.

The user approved the exact manifest and two runs. The candidate scored 6/8
supported answers and refused all 4/4 controls in both runs, failing the positive
threshold. V31 is retired from tuning. See [results](M8_ANSWER_QUALITY_V31_RESULTS.md),
[answer review](evidence/m8/answer-quality-v31-answer-review.json), and
[approval evidence](evidence/m8/answer-quality-v31-user-acceptance.json).

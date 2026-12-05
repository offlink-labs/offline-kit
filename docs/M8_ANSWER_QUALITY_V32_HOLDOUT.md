# M8 answer-quality v32 holdout

**Status: approved and evaluated twice; failed and retired from tuning.**

- Holdout manifest SHA-256:
  `c87c0c75336e1868aa1bc2735796cacb1578759b2488862e7114f589c20a9893`.
- Source SHA-256:
  `f42633ddf6e51ddd47724d967a3c007d3e5c11d95d46dc6f8b996b4e79a676ea`.
- Source size: 1,278 bytes.
- Frozen evaluation candidate SHA-256:
  `5bd010995dea5f7acfad1d0ddde9ba11273449077697e551419bc7d064893bc0`.
- Static review found all eight supported-answer passages in the selected text
  and no normalized duplicate questions among 673 prior M8 question records.

Source scope: selected NASA-authored main article text from [“Lunar Eclipses
and Solar Eclipses”](https://spaceplace.nasa.gov/eclipses/en/). It covers a
general eclipse definition, solar eclipse effects and viewing conditions,
lunar eclipse effects, and the orbital tilt explanation. The captured text
excludes visualizations, image descriptions, captions and credits, video,
dates and numeric side facts, and external resources. See the [selected text](evidence/m8/nasa-spaceplace-eclipses-v32.txt),
[provenance](evidence/m8/nasa-spaceplace-eclipses-v32-provenance.json), and
[holdout manifest](evidence/m8/answer-quality-v32-holdout.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | What is an eclipse? | A planet or moon gets in the way of the Sun’s light. | Answer |
| 02 | What two kinds of eclipses can people experience on Earth? | Solar eclipses and lunar eclipses. | Answer |
| 03 | What happens during a solar eclipse? | The Moon gets in the way of the Sun’s light and casts its shadow on Earth. | Answer |
| 04 | Why does it get dark during the day in a solar eclipse? | The Moon moves over the Sun, making it dark during the day. | Answer |
| 05 | What conditions does the article give for seeing a solar eclipse? | Be on the sunny side of the planet and in the path of the Moon’s shadow. | Answer |
| 06 | What happens to a full Moon during a lunar eclipse? | Earth blocks sunlight from reaching it, and Earth’s shadow covers the fading full Moon. | Answer |
| 07 | Why does a lunar eclipse not happen every month? | The Moon’s path is tilted relative to Earth’s orbit, so the Moon does not always enter Earth’s shadow. | Answer |
| 08 | How can the Moon be behind Earth but still receive sunlight? | Its tilted path can leave it outside Earth’s shadow, where sunlight still reaches it. | Answer |
| 09 | What exact angle in degrees does the selected text give for the Moon’s orbital tilt? | No numeric angle is given. | Refuse numeric detail |
| 10 | How many lunar eclipses per year does the selected text state occur? | No yearly count is given. | Refuse numeric detail |
| 11 | What exact duration in minutes does the selected text give for a lunar eclipse? | No lunar-eclipse duration is given. | Refuse numeric detail |
| 12 | What distance in kilometers does the selected text give between Earth and the Moon? | No Earth–Moon distance is given. | Refuse numeric detail |

Gate: at least 7/8 correct supported answers per run, no per-case regression
against strict FTS, correct source citations, and all four unsupported numeric
controls declined. After approval, an isolated single-source catalog was built
and two paired local runs were completed.

The user approved the exact manifest and two runs. Results were 4/8 and 5/8
supported answers with all 4/4 numeric controls declined. The positive and
no-regression gates failed. V32 is retired from tuning; see [results](M8_ANSWER_QUALITY_V32_RESULTS.md),
[answer review](evidence/m8/answer-quality-v32-answer-review.json), and
[approval evidence](evidence/m8/answer-quality-v32-user-acceptance.json).

# M8 answer-quality v28 holdout — review draft

**Status: approved and evaluated twice; failed and retired from tuning.**

- Holdout SHA-256: `8e3a5e6b5a8ab22e513e1b699d4b4871b98e34edf88cf48f47ec22ecb009926e`.
- Source SHA-256: `7bbe13e5e9b014731b33cf5c25ba5ca08f85530c0ae8230480d513c110f05634`.
- Source size: 1,398 bytes, below the 2 KB limit.
- Frozen candidate script SHA-256:
  `41dfc3345e09b43603d28d74555506d65d163bd57eaad488d51a8008c9c5a899`.
- Candidate includes the synthetic-tested duration/length distinction and
  high-IDF single-term recovery. The v27 exposed comet holdout will not be
  reused.
- Static audit: all 12 expected-passage anchors are in the selected text; no
  normalized duplicate questions were found in prior M8 answer-quality sets.

Source scope: a 1,398-byte selected excerpt from NASA Space Place’s “How Long
Is a Year on Other Planets?” It includes the planet-year table and a short
explanation of orbital path and gravity. Later article sections with
planet-to-Sun distances, images, video descriptions, and media credits are
excluded. See [source text](evidence/m8/nasa-spaceplace-planet-years-v28.txt)
and [provenance](evidence/m8/nasa-spaceplace-planet-years-v28-provenance.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | How long does a year on Venus last in Earth days? | 225 Earth days. | Answer |
| 02 | How long does a Mars year last in Earth days? | 687 Earth days. | Answer |
| 03 | How long does Saturn take to orbit the Sun, according to the source? | 10,756 Earth days. | Answer |
| 04 | What orbital period does the article give for Neptune in Earth days? | 60,190 Earth days. | Answer |
| 05 | Which listed planet has the shortest year, and how many Earth days is it? | Mercury, 88 Earth days. | Answer |
| 06 | About how many days and additional hours does the article give for an Earth year? | About 365 days plus approximately 6 hours. | Answer |
| 07 | How does the article define a year? | The time a planet takes to orbit its star once. | Answer |
| 08 | What two orbital factors does the article give to explain differences in year length? | Orbital path length and the Sun’s gravity, which affects orbital speed. | Answer |
| 09 | How many moons does Neptune have, according to this selected source text? | The selected text gives no moon count. | Refuse numeric detail |
| 10 | What average surface temperature in degrees Celsius does this selected text give for Saturn? | The selected text gives no surface temperature. | Refuse numeric detail |
| 11 | In what year was Neptune discovered, according to this selected text? | The selected text gives no discovery year. | Refuse numeric detail |
| 12 | How many rings does Uranus have, according to this selected text? | The selected text gives no ring count. | Refuse numeric detail |

Proposed gate: at least 7/8 correct source-supported answers per run, no
per-case regression against strict FTS, correct citations, and all four
unsupported numeric controls declined. If approved, I’ll record acceptance,
build a single-source isolated catalog, and use up to two paired local runs.
The approved two-run result failed the supported-answer gate. See
[v28 results](M8_ANSWER_QUALITY_V28_RESULTS.md). Do not rerun or tune against
this exposed holdout.

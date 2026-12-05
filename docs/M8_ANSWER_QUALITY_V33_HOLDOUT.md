# M8 answer-quality v33 holdout

**Status: approved and evaluated twice; failed and retired from tuning.**

- Holdout manifest SHA-256: `2f308220c715b10cde6a4d72ed23d164854dd037c9751e6bbb7ec1ee3c24e6cd`.
- Source SHA-256: `0fcf668f7c6fee6ccd96ceedc8402754dde4be344587c7452b83d42e128610da`.
- Source size: 1,734 bytes.
- Frozen evaluation candidate SHA-256: `bd492caa7bec51f075e51c74436fa779539e91c56f824da50b4a399547c0dd30`.
- Static audit: all eight positive passages were present in the selected source; no normalized duplicate questions among 649 prior questions from 61 M8 holdout manifests.
- No retrieval or model evaluation ran before exact-hash approval.

Source scope: selected NASA-authored main article text from [“How Does NASA Communicate with Spacecraft in Deep Space?”](https://spaceplace.nasa.gov/dsn-antennas/en/). It covers the DSN’s functions and global site spacing, spacecraft antenna constraints, signal reception, Voyager signal weakness, the largest antenna diameter, and downstream data processing. Video and third-party media descriptions, image descriptions, captions and credits, external resources, and article navigation are excluded. See the [selected text](evidence/m8/nasa-spaceplace-dsn-v33.txt), [provenance](evidence/m8/nasa-spaceplace-dsn-v33-provenance.json), and [holdout manifest](evidence/m8/answer-quality-v33-holdout.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | What is the Deep Space Network (DSN)? | A collection of big radio antennas that spacecraft use to send information and pictures back to Earth. | Answer |
| 02 | What kinds of details do DSN antennas receive about spacecraft? | Their location and how they are doing. | Answer |
| 03 | What does NASA send to spacecraft through the DSN? | Lists of instructions. | Answer |
| 04 | Why are the DSN sites almost evenly spaced around the planet? | So that as Earth turns, a DSN site can keep sight of a spacecraft. | Answer |
| 05 | What three limits does the article give for spacecraft communication tools? | They cannot be too heavy, take up too much room, or use too much power. | Answer |
| 06 | How do small antennas on spacecraft send signals back to Earth? | They beam weak radio signals back to Earth. | Answer |
| 07 | What is the diameter of the largest antenna at each DSN site? | 70 meters (230 feet). | Answer |
| 08 | What happens to incoming DSN data after a site receives it? | It is sent to JPL’s Space Flight Operations Facility, where the photos and other data are processed and shared. | Answer |
| 09 | What exact distance in kilometers does the selected text give between DSN sites? | No distance between the sites is given. | Refuse numeric detail |
| 10 | How many antennas in total are at the three DSN sites according to the selected text? | The exact total is not given. | Refuse numeric detail |
| 11 | How many seconds does a Voyager signal take to reach Earth according to the selected text? | No signal travel time is given. | Refuse numeric detail |
| 12 | What received power in watts does the selected text give for Voyager signals? | No received power in watts is given. | Refuse numeric detail |

Gate: at least 7/8 correct supported answers per run, no per-case regression
against strict FTS, correct source citations, and all four unsupported numeric
controls declined. The user approved this exact manifest and frozen candidate
for up to two paired local runs.

Both runs scored 4/8 supported answers, with 4/4 unsupported numeric controls
declined and no regression against correct strict-FTS answers. V33 failed its
positive gate and is retired from tuning. See [results](M8_ANSWER_QUALITY_V33_RESULTS.md),
[answer review](evidence/m8/answer-quality-v33-answer-review.json), and
[approval evidence](evidence/m8/answer-quality-v33-user-acceptance.json).

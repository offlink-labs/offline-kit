# M8 answer-quality v30 holdout — review draft

**Status: approved and evaluated twice; failed and retired from tuning.**

- Holdout SHA-256: `874c59db1baec4cadc9cc7656b6e9f3a2ac35b0f4d4f9f85c90293c5c817e47a`.
- Source SHA-256: `0b545a601ce64eec04ca5cb6170bce9d76a48ecf31146785581fdc412298038c`.
- Source size: 1,579 bytes, below the 2 KB limit.
- Frozen evaluation candidate SHA-256:
  `6138bb69c6e1850544f3e972152809746e4c794517a148d8412caa41cb1de409`.
- Static audit found all eight supported-answer passages in the source and no
  normalized duplicate questions among prior M8 holdouts.

Source scope: selected main article text from NASA Space Place’s
[“What Is an Aurora?”](https://spaceplace.nasa.gov/aurora/en/). It covers aurora
names, causes, magnetic-field shielding, solar storms, particle movement,
light colors, and other planets. Image descriptions, photo captions and
credits, video, and external resources are excluded. The article page states
it was last updated July 31, 2026. See the [captured text](evidence/m8/nasa-spaceplace-aurora-v30.txt),
[provenance](evidence/m8/nasa-spaceplace-aurora-v30-provenance.json), and
[holdout JSON](evidence/m8/answer-quality-v30-holdout.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | What are the lights in the sky called? | Auroras. | Answer |
| 02 | What is an aurora near the North Pole called? | Aurora borealis, or the northern lights. | Answer |
| 03 | What is an aurora near the South Pole called? | Aurora australis, or the southern lights. | Answer |
| 04 | What does the article say causes auroras? | Activity from the Sun and Earth’s magnetic field. | Answer |
| 05 | What does Earth’s protective magnetic field do? | It shields Earth from most incoming energy and particles. | Answer |
| 06 | What does the Sun release during a coronal mass ejection? | A huge bubble of electrified gas that can travel through space at high speeds. | Answer |
| 07 | What happens to some particles when a solar storm comes toward Earth? | Some are trapped by Earth’s magnetic field, gain energy, and travel down field lines near the poles into the atmosphere. | Answer |
| 08 | What colors do oxygen and nitrogen produce in auroras? | Oxygen produces green and red; nitrogen produces blue and purple. | Answer |
| 09 | How many hours does a coronal mass ejection take to reach Earth in this selected text? | No travel duration is given. | Refuse numeric detail |
| 10 | What exact speed in kilometers per second does the source give for the solar wind? | No solar-wind speed is given. | Refuse numeric detail |
| 11 | How high above Earth’s surface do particles enter the atmosphere, according to this selected text? | No altitude is given. | Refuse numeric detail |
| 12 | What percentage of the Sun’s energy does Earth’s magnetic field block? | No percentage is given. | Refuse numeric detail |

The approved candidate scored 4/8 correct supported answers and refused 4/4
unsupported numeric controls in both runs. It failed the positive-answer and
no-regression gates. See [v30 results](M8_ANSWER_QUALITY_V30_RESULTS.md).
The set is exposed and must not be rerun or used for tuning. Acceptance and
catalog provenance are in the corresponding `answer-quality-v30-*` evidence
files.

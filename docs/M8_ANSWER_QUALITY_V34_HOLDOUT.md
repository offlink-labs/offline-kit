# M8 answer-quality v34 holdout

**Status: evaluated; both approved runs passed the bounded 7/8 positive-answer and 4/4 refusal gates. Retired from tuning.**

- Holdout manifest SHA-256: `01cfee2187c7038130611508f6c334282bea5ce23174496a1eb539b8ddc60f79`.
- Source SHA-256: `c16cf395a2e332a3f5259b3f83410cb5c74773e96a43097bea24a77c4a49f502`.
- Source size: 1,984 bytes.
- Frozen evaluation candidate SHA-256: `71c5961733c964f6f75705ec27193ba78582606e2ca60428e2581d3afc5549ed`.
- Static audit: all eight positive passages are present; no normalized duplicate questions among 661 prior questions from 62 M8 holdout manifests.
- The approved paired runs are recorded in [v34 results](M8_ANSWER_QUALITY_V34_RESULTS.md), with per-case review in [evidence](evidence/m8/answer-quality-v34-answer-review.json).

Source scope: selected NASA-authored main article text from [“How Do Telescopes Work?”](https://spaceplace.nasa.gov/telescopes/en/). The excerpt covers optics terminology and size, mirror advantages, light gathering and concentration, optical flaws, refracting telescopes and lens behavior, lens limitations, and curved-mirror image inversion. Images, descriptions, captions and credits, video, external resources, and article navigation are excluded. See the [selected text](evidence/m8/nasa-spaceplace-telescopes-v34.txt), [provenance](evidence/m8/nasa-spaceplace-telescopes-v34-provenance.json), and [holdout manifest](evidence/m8/answer-quality-v34-holdout.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | What are the mirrors and lenses in a telescope called? | They are called the optics. | Answer |
| 02 | Why does the article say mirrors are used today instead of lenses? | Mirrors are lighter and easier to make perfectly smooth than lenses. | Answer |
| 03 | What does the article say really powerful telescopes can see? | Very dim objects and objects that are very far away. | Answer |
| 04 | What happens to light when a telescope has bigger mirrors or lenses? | Bigger optics gather more light, which their shape then concentrates. | Answer |
| 05 | What three types of flaws must telescope optics avoid? | Spots, scratches, or other flaws. | Answer |
| 06 | What is a telescope made with lenses called? | A refracting telescope. | Answer |
| 07 | How does a lens bend light? | It bends light passing through it. | Answer |
| 08 | What does a curved mirror in a telescope do to the image? | It flips the image upside down. | Answer |
| 09 | What exact diameter in centimeters does the selected text give for a large telescope mirror? | No mirror diameter in centimeters is stated. | Refuse numeric detail |
| 10 | What focal length in millimeters does the selected text give for a refracting telescope? | No focal length is stated. | Refuse numeric detail |
| 11 | How many additional mirrors does the selected text specify for flipping the image back? | No exact number of mirrors is stated. | Refuse numeric detail |
| 12 | By what exact percentage does a larger mirror increase light gathering compared with a lens? | No percentage is stated. | Refuse numeric detail |

Gate: at least 7/8 correct supported answers per run, no per-case regression
against strict FTS, correct source citations, and all four unsupported numeric
controls declined. Up to two paired local runs are proposed, only after the
user approves this exact manifest and frozen candidate. No retrieval or model
evaluation is authorized by this draft.

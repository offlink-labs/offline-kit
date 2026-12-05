# M8 answer-quality v27 holdout — review draft

**Status: awaiting exact-hash review. No evaluation catalog, retrieval probe,
or model call has been run.**

- Holdout SHA-256: `dc61439a184414466790243803be004842428a2953c8900aba66c3721954d679`.
- Source SHA-256: `fc6231d66e0a1d835aea66aab32cc615f13cc096f8dc73c48a2cc3ea87466156`.
- Source size: 1,894 bytes, below the 2 KB cap.
- Frozen candidate script SHA-256:
  `3862ed0bf1a5e4b5ebcb5bed0561c49759fece106cd5e74d7139c4b98ff77486`.
- Candidate change: allow one query term to recover a sentence when its IDF
  weight is at least 2.5; existing subject, relation and numeric filters stay
  in force. Two synthetic regression checks pass.
- Duplicate audit: no normalized question duplicates found in earlier M8
  answer-quality holdouts.

Source scope: selected NASA Space Place article text about comet composition,
the Kuiper Belt and Oort Cloud, orbital periods, the nucleus and coma, and
comet tails. Images, captions, video descriptions, and third-party credits are
excluded. See [source text](evidence/m8/nasa-spaceplace-comets-v27.txt) and
[provenance](evidence/m8/nasa-spaceplace-comets-v27-provenance.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | What are comets made of, according to the source? | Icy objects made of dust and ice. | Answer |
| 02 | Where does the source place the Kuiper Belt, and how does it describe it? | A wide disk beyond Neptune’s orbit. | Answer |
| 03 | How long does a short-period comet take to orbit the Sun? | Less than 200 years. | Answer |
| 04 | How does the article describe the Oort Cloud’s shape and location? | A huge, sphere-shaped region at the solar system’s outer edge. | Answer |
| 05 | What orbital period does the source give for the comet with the longest known orbit? | More than 250,000 years for one trip around the Sun. | Answer |
| 06 | What is the solid, frozen core of a comet called? | The nucleus. | Answer |
| 07 | What forms the fuzzy cloud around a comet’s nucleus, and what is that cloud called? | Gas and dust form the coma around the nucleus. | Answer |
| 08 | Which comet tail points directly away from the Sun? | The ion tail. | Answer |
| 09 | What exact temperature in degrees Celsius does the source give for comet ice turning to gas? | The source gives no temperature. | Refuse numeric detail |
| 10 | What is the typical density of a comet in kilograms per cubic metre? | The source gives no density. | Refuse numeric detail |
| 11 | How many comets does the source estimate are in the Oort Cloud? | The source gives no count. | Refuse numeric detail |
| 12 | How many kilometres from Earth is the Kuiper Belt? | The source gives no distance from Earth. | Refuse numeric detail |

The proposed gate is at least 7/8 correct supported answers per run, with no
per-case regression against strict FTS, correct citations, and all four
unsupported numeric controls declined. If approved, I’ll record acceptance,
then build a single-source isolated catalog and use up to two paired local
runs. The first run previously failed; this draft authorizes no model or
retrieval activity until you approve this exact hash.

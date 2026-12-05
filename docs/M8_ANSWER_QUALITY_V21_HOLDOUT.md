# M8 answer-quality v21 holdout

Frozen on 2026-11-18 after the user-authorized selected-text capture and before
catalog creation or retrieval/model probes. It tests historical lunar
statements, comma-delimited fronted time scopes, and four unsupported numeric
details.

- Holdout SHA-256: `76145d8b505bf64749979bf021b96b40e1ea3b89facfe3dbeda3b64a9cabdc0e`
- Selected-text SHA-256: `03d6ef8da7620671f34d2ac1ce35605bd8d8dc3ea939d71bb45031cb8779deec`
  (2,274 bytes; below the 20 KB capture limit).
- Candidate script SHA-256 at freeze:
  `60af6fd44fba51e4fdea2a6c70620aa9b47995ea79637fd65928784cb74a6374`.
- Eight positive targets and four unsupported-quantity controls. The positive
  anchors occur in the selected text with at least two distinct query terms.
- No exact or normalized question duplicate was found among 575 prior M8 JSON
  question records. This report URL was absent from prior M8 evidence.

Source: U.S. Geological Survey, *Steps to the Moon* (1976),
[official PDF](https://pubs.usgs.gov/gip/70039210/report.pdf). USGS says most
USGS information is public domain and asks that the Survey be credited as the
information source. The capture contains selected USGS text only; images,
photographs, and captions are excluded. The original PDF bytes were not
downloaded or checksummed. See [source text](evidence/m8/steps-to-the-moon-v21.txt),
[provenance](evidence/m8/steps-to-the-moon-v21-provenance.json), and
[audit](evidence/m8/answer-quality-v21-source-check.json).

All historical dates, institutional descriptions, and facts are tested as
claims made in the 1976 report. This fixture is not a current lunar reference.

## Supported targets

| ID | Question | Expected supported point |
| --- | --- | --- |
| M8-AQ21-01 | In 1651, who made a comprehensive map of the Moon? | Giovanni B. Riccioli. |
| M8-AQ21-02 | What Latin word did early astronomers use for the Moon's dark areas they thought were seas? | *Maria* (singular *mare*). |
| M8-AQ21-03 | Which committee chooses names for lunar features, according to the report? | Names Committee of the International Astronomical Union. |
| M8-AQ21-04 | In 1864, what first happened in photographing the Moon? | The first lunar photographs were obtained with a camera on a telescope. |
| M8-AQ21-05 | In July 1964, which Ranger spacecraft crashed on Oceanus Procellarum? | Ranger VII. |
| M8-AQ21-06 | How small a lunar feature could Ranger VII's cameras clearly see? | As small as 3 feet in diameter. |
| M8-AQ21-07 | Which Earth mountain ranges supplied names for lunar mountain ranges? | The Alps, Apennines, and Pyrenees. |
| M8-AQ21-08 | In 1966, which Surveyor spacecraft soft-landed on the Moon? | Surveyor I. |

## Unsupported quantity controls

| ID | Question | Unsupported detail |
| --- | --- | --- |
| M8-AQ21-09 | How many named lunar seas did Riccioli put on his 1651 map? | The report lists examples but gives no total. |
| M8-AQ21-10 | How many Moon photographs were obtained in the first 1864 telescope-camera attempt? | The report gives no count. |
| M8-AQ21-11 | What was Ranger VII's impact speed in miles per hour? | No impact speed is stated. |
| M8-AQ21-12 | How many inches deep were Surveyor I's trenches? | No trench depth is stated. |

**Review:** accepted by the user for exactly two local repeats. Results scored
4/8 supported weighted-RRF positives and 4/4 declined unsupported controls in
both repeats; this failed the positive, no-regression, and scope gates. See
[v21 results](M8_ANSWER_QUALITY_V21_RESULTS.md) and the [case-level review](evidence/m8/answer-quality-v21-answer-review.json).
The seven-day target-M1 trial remains separate.

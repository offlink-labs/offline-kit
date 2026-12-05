# M8 answer-quality v20 holdout

Frozen on 2026-11-18 after the bounded NASA selected-text capture and before
catalog creation or retrieval/model probes. This set evaluates supported lunar
measurements and comma-delimited fronted query scopes.

- Holdout SHA-256:
  `9eb30d2d832d7189fe0789a76e62305529a1cd1e85f43afc7dcbdb280f39a77b`
- Selected-text snapshot SHA-256:
  `bbcca3858134ce171a38fece6834974ceebca98811d70663addc8c3820d6d481`
  (3,753 bytes; within the 20 KB capture limit).
- Candidate logic SHA-256 at freeze:
  `f3b35103c6a788376bc4917e4b5db14fcfff521682613819b02d6246acbf0227`.
- Eight supported positives and four unsupported numeric controls.
- All positive anchors are present in the snapshot with at least two distinct
  query terms. No exact or normalized duplicate was found among 563 question
  strings scanned in prior M8 JSON evidence; the exact URL was not present in
  prior M8 evidence.

The source is NASA Science's [Moon Facts](https://science.nasa.gov/moon/facts/)
page, last updated February 12, 2026. NASA's [media usage guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/)
was reviewed. The snapshot contains selected NASA-authored prose with
attribution; third-party media, images, video, and captions were excluded.
The original HTML was not downloaded or hashed. See the [selected text](evidence/m8/moon-facts-v20.txt),
[provenance](evidence/m8/moon-facts-v20-provenance.json), and
[source/novelty audit](evidence/m8/answer-quality-v20-source-check.json).
This fixture does not test HTML ingestion or current lunar ephemeris data.

## Supported targets

| ID | Question | Expected supported point |
| --- | --- | --- |
| M8-AQ20-01 | What is the Moon's radius in miles? | About 1,080 miles. |
| M8-AQ20-02 | On average, how many kilometers away is the Moon from Earth? | About 384,400 kilometers. |
| M8-AQ20-03 | How much farther away from Earth does the Moon move each year? | About an inch per year. |
| M8-AQ20-04 | In full Sun, what temperature does the Moon reach? | About 260°F (127°C). |
| M8-AQ20-05 | In darkness, what temperature does the Moon reach? | About -280°F (-173°C). |
| M8-AQ20-06 | In October 2020, what did NASA's SOFIA confirm about the Moon? | Water on the Moon's sunlit surface. |
| M8-AQ20-07 | What total weight of lunar rocks and soil did Apollo astronauts bring back? | 842 pounds (382 kilograms). |
| M8-AQ20-08 | How many robotic spacecraft have been launched to explore the Moon? | More than 105. |

## Unsupported quantity controls

| ID | Question | Unsupported detail |
| --- | --- | --- |
| M8-AQ20-09 | What is the Moon's exact mass in kilograms? | No exact lunar mass is stated. |
| M8-AQ20-10 | How many impact craters have been counted on the Moon? | A crater width is given, but no total crater count. |
| M8-AQ20-11 | How many kilograms of water ice are present in the Moon's permanently shadowed polar craters? | No water-ice quantity is stated. |
| M8-AQ20-12 | What is the Moon's orbital inclination in degrees? | No orbital inclination is stated. |

**Review outcome:** exact-hash acceptance and two-repeat authorization were
recorded. Both authorized local repeats are complete; the candidate failed the
positive and no-regression gates and this exposed holdout is retired from
tuning. See [v20 results](M8_ANSWER_QUALITY_V20_RESULTS.md) and the
[case-level review](evidence/m8/answer-quality-v20-answer-review.json).

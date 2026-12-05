# M8 answer-quality v24 holdout

Frozen 2026-11-19 before catalog creation or retrieval/model probes.

- Holdout SHA-256: `8563a64f3c3e0d523f41895cd594a999b5900c4028ff56d2140b59d9fc0cbb9f`
- Selected-text SHA-256: `bcceaae0d0de3f8c924036dde525a8a891221ab67eb1020d2643dcb75f4654b6` (5,176 bytes; below the approved 20 KB cap).
- Evaluation-candidate SHA-256: `ab7a79915b35e43452a5d671940e94582011ec5b2982bd14003166aa63be71ca`.
- Eight NWS-backed positives and four unsupported-quantity controls. Every positive anchor is in one 900-character retrieval chunk with at least two distinct query terms.
- 611 prior M8 JSON question records were checked; no normalized duplicates were found. The exact source URL was absent from prior M8 evidence.

Source: National Weather Service, Birmingham, [“How Does the Radar Work?”](https://www.weather.gov/bmx/radar_aboutnwsradar_howdoesitwork). The NWS [disclaimer](https://www.weather.gov/disclaimer) says NWS web information is public domain unless specifically noted otherwise. The capture is attributed to the NWS; its credited image, caption, and linked-page content are excluded. This selected rendered text is explanatory, not current radar observations, forecasts, or warnings. See the [text snapshot](evidence/m8/nws-radar-how-it-works-v24.txt), [provenance](evidence/m8/nws-radar-how-it-works-v24-provenance.json), and [source audit](evidence/m8/answer-quality-v24-source-check.json). Raw HTML was not downloaded or checksummed.

## Supported targets

| ID | Question | Expected point |
| --- | --- | --- |
| M8-AQ24-01 | How does the radar calculate a target's distance? | From the time for radio waves to travel to the target and return. |
| M8-AQ24-02 | What makes the radar's reflected echo stronger: more raindrops, larger hailstones, or fewer and smaller targets? | More raindrops or larger hailstones generally produce a stronger echo. |
| M8-AQ24-03 | What direction of motion does radial velocity describe relative to the radar? | Directly toward or away from the radar. |
| M8-AQ24-04 | According to the NWS text, what motion does a positive phase shift imply? | Motion toward the radar. |
| M8-AQ24-05 | What motion does a negative phase shift suggest relative to the radar? | Motion away from the radar. |
| M8-AQ24-06 | Where is most of the radar beam's energy, and what happens farther from its centerline? | Most energy is near the centerline and decreases farther away. |
| M8-AQ24-07 | When is a volume scan complete in the WSR-88D volume coverage pattern? | After it sweeps through all elevation slices. |
| M8-AQ24-08 | How often does the WSR-88D complete a precipitation-mode volume scan, and what does the timing depend on? | Every 4–6 minutes, depending on the VCP. |

## Unsupported numeric controls

| ID | Question | Unsupported detail |
| --- | --- | --- |
| M8-AQ24-09 | How many individual raindrops does the radar detect per second? | The source gives pulse frequency, not a raindrop count. |
| M8-AQ24-10 | What exact distance in miles away was the example tornado from the radar? | No tornado example or specific distance is given. |
| M8-AQ24-11 | What exact wind speed in miles per hour did the radar measure for its example target? | No measured example target speed is given. |
| M8-AQ24-12 | How many elevation tilts does every volume coverage pattern use? | VCPs have varying numbers of elevation tilts; no single universal count is provided. |

## Candidate and authorization

The evaluation-only candidate adds an event-outcome action profile for the v23
failure: when a question asks what happens when magma erupts, context must
support outflow and the answer must preserve that requested action. Production
retrieval, prompts, and answer validation remain unchanged. The v24 set also
checks whether direction-sensitive radar answers keep positive phase linked to
motion toward the radar and negative phase linked to motion away.

The user accepted this exact hash and authorized exactly two paired local
strict-FTS versus weighted-RRF repeats with paired answer validation over all
12 cases. Both repeats completed. Weighted RRF scored 5/8 under the frozen
expected points in each run and declined all four unsupported numeric controls;
the candidate failed and the exposed holdout is retired. See [results](M8_ANSWER_QUALITY_V24_RESULTS.md), [acceptance](evidence/m8/answer-quality-v24-user-acceptance.json), and [case-level review](evidence/m8/answer-quality-v24-answer-review.json). The seven-day target-M1 trial remains open.

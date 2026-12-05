# M8 answer-quality v13 holdout

Frozen on 2026-11-18 before isolated catalog creation, retrieval, or model
probes. This set uses a selected browser-rendered text snapshot of the official
USGS page [Earthquake Magnitude, Energy Release, and Shaking Intensity](https://www.usgs.gov/programs/earthquake-hazards/earthquake-magnitude-energy-release-and-shaking-intensity).
See the [source provenance](evidence/m8/usgs-earthquake-source-provenance.json),
[machine-readable holdout](evidence/m8/answer-quality-v13-holdout.json),
[source and novelty check](evidence/m8/answer-quality-v13-source-check.json),
and [reference review](evidence/m8/answer-quality-v13-reference-review.json).

- Holdout SHA-256: `618759a2e84abe35d4a3f69a8dc95bce2af6af313ee69729300fd35f0b5e0351`
- Local text-snapshot SHA-256: `74ec59e9e10efe74faf461b671c83a76bafeb870551953bf8d07c2ec9cbd1b5c`
- Eight supported claims and four unsupported numeric-detail controls.
- All 8 positive anchors are exact in the local snapshot, and at least two
  question terms occur in the same 200-character window. No exact question
  duplicates were found among 479 prior M8 cases; the source ID is new.
- USGS identifies authored information as public domain and requests source
  credit. Linked pages and media are excluded.

The raw HTML could not be acquired through the shell: TLS verification failed,
then the verified client received HTTP 403. The snapshot was obtained from the
official page's browser-rendered text through the browser search service. Its
checksum is for this local extracted-text snapshot, **not** the original HTML;
the original response byte count and checksum are unavailable. This evaluation
will not validate HTML ingestion. See [source provenance](evidence/m8/usgs-earthquake-source-provenance.json)
for the full acquisition record.

The user accepted this exact hash after an isolated catalog and two report
files had already been created. Those reports predate exact-hash acceptance
and are documented as diagnostics, not authorized repeats. They expose the
holdout, which is retired from tuning and must not be rerun. See the
[results](M8_ANSWER_QUALITY_V13_RESULTS.md), [acceptance record](evidence/m8/answer-quality-v13-user-acceptance.json),
and [answer review](evidence/m8/answer-quality-v13-answer-review.json). The
cases ask only about the captured page text, not current earthquake forecasts
or emergency decisions.

# M8 answer-quality v12 holdout

Frozen on 2026-11-18 before isolated catalog creation, retrieval, or model
probes. The source is a captured National Weather Service page about hurricane
and tropical-storm watches, warnings, advisories, and outlooks. See the [source
provenance](evidence/m8/nws-hurricane-warnings-source-provenance.json),
[machine-readable holdout](evidence/m8/answer-quality-v12-holdout.json),
[source and novelty check](evidence/m8/answer-quality-v12-source-check.json),
and [reference review](evidence/m8/answer-quality-v12-reference-review.json).

- Holdout SHA-256: `52aebf46d4118b4aa87a336e7f7f50de0f5f34d8308389fb0c606ec447dd4b9a`
- Source SHA-256: `ebbb074611d21e417d019fdbc324c6893336b35666117559bad3032a898cdc97`
- Eight supported claims and four unsupported numeric-detail controls.
- All 8 positive anchors are exact in the extracted source and co-occur with at
  least two question terms in one 200-character chunk. No exact question
  duplicates were found among 397 prior M8 holdout questions; this source ID is
  new to those holdouts.
- The page does not state a publication or revision date. It was fetched from
  the official NWS page over verified HTTPS on 2026-11-18. NWS says its web
  information is public domain unless specifically noted otherwise.

The cases ask only what the captured page states; they are not a current
weather-warning or emergency-action reference. The user accepted this exact
holdout hash and authorized two local repeats; see the [acceptance
record](evidence/m8/answer-quality-v12-user-acceptance.json). The repeats are
complete and the candidate failed the predeclared gate. The set is exposed and
retired; do not reuse it for tuning. See the [results](M8_ANSWER_QUALITY_V12_RESULTS.md)
and [manual answer review](evidence/m8/answer-quality-v12-answer-review.json).

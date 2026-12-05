# M8 answer-quality v14 holdout

Frozen on 2026-11-18 before isolated catalog creation or any retrieval/model
probe. This fresh set uses NOAA's [Tsunami Inundation](https://www.noaa.gov/jetstream/tsunamis/tsunami-inundation)
page. See the [machine-readable holdout](evidence/m8/answer-quality-v14-holdout.json),
[source provenance](evidence/m8/noaa-tsunami-inundation-v14-provenance.json), and
[source/novelty review](evidence/m8/answer-quality-v14-source-check.json).

- Holdout SHA-256: `b8fbd8d53bd6aa024bba2c88280d75bf957541e4c6063d9b42f8b7bea1383608`
- Local browser-rendered text snapshot SHA-256:
  `0ccd832941796ee3e67606c113cdad94e3e3b449bf1a0d7927d1b1b5f1fc09b9`
- Evaluation candidate SHA-256:
  `6d22f8b0506a9bc1d312d5e74c69598defe032b78df14d652e6bbcd49984e8d7`
- Eight source-backed positives and four unsupported numeric-detail controls.
- The eight positive anchors are present in the local snapshot, each with at
  least two query terms in a 200-character window. Exact-question duplication
  was not found among earlier M8 holdouts, and this source ID is new.

The snapshot contains selected page text only. It excludes navigation, linked
pages, images, and video. The browser search service rendered the official NOAA
page; the raw HTML was not downloaded, so no original-response byte count or
upstream checksum is available. The local checksum covers the staged text only.
NOAA states that National Ocean Service information is public information and
may be copied unless otherwise noted; attribution is retained. Third-party
media and image content are excluded. This is not an HTML ingestion test.

The user accepted the exact holdout hash after an isolated catalog and two
reports had already been created. Those are pre-acceptance diagnostics, not
authorized repeats. The candidate failed the positive-answer gate; this
exposed holdout is retired and may not be reused for tuning. See the
[diagnostic results](M8_ANSWER_QUALITY_V14_RESULTS.md) and
[acceptance chronology](evidence/m8/answer-quality-v14-user-acceptance.json).

Cases concern only statements in this captured NOAA page, not operational tsunami or evacuation advice.

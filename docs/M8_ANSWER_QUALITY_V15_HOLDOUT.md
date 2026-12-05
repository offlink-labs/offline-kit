# M8 answer-quality v15 holdout

Frozen on 2026-11-18 before isolated catalog creation or any retrieval/model
probe. This set uses selected article text from NOAA Climate.gov's [Climate
Change: Ocean Heat Content](https://prod-01-asg-www-climate.woc.noaa.gov/news-features/understanding-climate/climate-change-ocean-heat-content).
The captured page says it is an archived version as of June 25, 2025 and is no
longer updated. These cases test only that archived article, not current climate
measurements. See the [machine-readable holdout](evidence/m8/answer-quality-v15-holdout.json),
[source provenance](evidence/m8/noaa-climate-ocean-heat-v15-provenance.json), and
[source/novelty check](evidence/m8/answer-quality-v15-source-check.json).

- Holdout SHA-256: `086816c7e9999fe87f171dd3f87491b0199e0947984981890f5abebcf2c2e9ef`
- Staged browser-rendered text SHA-256:
  `f648bc29082d734020c195ead5b23dd6b8bb2e51da682378ef40a2d32df90566`
- Evaluation candidate SHA-256:
  `7e50a7364353347a42fd4fcd82770bc6c770843a266963c903fd61cbc8c36082`
- Eight source-backed positives and four unsupported numeric controls.
- Every positive anchor appears in the staged text, with at least two question
  terms within a 200-character window. No exact-question duplicates were found
  among earlier M8 holdouts; this source ID is new.

The candidate is evaluation-only. It selects one sentence with the highest
query-term overlap from each selected paragraph and applies numeric measure
checks to that sentence. The source includes adjacent numerical claims about
separate ocean depths and instrument measurements, making subject-to-value
matching observable. The candidate also recognizes joules as a requested
measure. It does not modify production retrieval, prompts, models, or settings.

The snapshot contains selected page text only. The browser search service
rendered the official archived NOAA page; raw HTML was not downloaded, so no
upstream byte count or checksum is available. The local checksum covers the
staged text only. NOAA Climate.gov's archived FAQ says content credited to NOAA
Climate.gov and dated before June 30, 2025 may be reused with attribution; linked
third-party assets and figures are excluded. This is not an HTML ingestion test.

The exact holdout hash must be accepted before creating its isolated catalog or
running retrieval/model probes. If accepted, the proposed evaluation is exactly
two local strict-FTS versus weighted-RRF repeats with paired output validation.

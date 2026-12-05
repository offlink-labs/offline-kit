# M8 answer-quality v17 holdout

Frozen on 2026-11-18 before catalog creation or retrieval/model probes. The
fresh source is the NOAA/NWS [Defining Storm Surge, Storm Tide, and
Inundation](https://ocean.weather.gov/defining_storm_surge.pdf) terminology
reference. It tests whether the candidate keeps a measurement attached to the
correct water-level concept and reference: storm surge, storm tide, inundation,
and MHHW.

- Holdout SHA-256:
  `cf78f5907f46910544be4683962db6633b49125c20edba4e8afbda7f53d9eddc`
- Snapshot SHA-256:
  `7b88dfa582d07d0ff372b6ae7f867152c4bc0eb17ddc52240b087fde1d4d5a7c`
- Candidate logic SHA-256 at freeze, before the mechanical holdout allowlist
  insertion: `6c190eb7a63547d1947b530778057f30ff48fff1e671da8c988d2897c52b9d05`.
- Eight supported positives and four unsupported relation/quantity controls.
- Every positive anchor appears in the local snapshot with at least two query
  terms within 200 characters. No exact question duplicate was found in earlier
  M8 answer-quality holdouts.

See the [machine-readable targets](evidence/m8/answer-quality-v17-holdout.json),
[source snapshot](evidence/m8/noaa-storm-surge-relations-v17.txt),
[provenance](evidence/m8/noaa-storm-surge-relations-v17-provenance.json), and
[source/novelty audit](evidence/m8/answer-quality-v17-source-check.json).

The snapshot is browser-rendered selected text. The original PDF was not
downloaded or hashed; third-party media is excluded. NOAA/NWS page information
is public domain unless otherwise marked. This is a fixed terminology fixture,
not current operational guidance or an ingestion test.

**Review gate:** accept this exact hash before isolated catalog creation or any
retrieval/model probe. If accepted, exactly two local strict-FTS versus
weighted-RRF repeats with paired answer validation are proposed. A value attached
to the wrong water-level concept or measurement reference fails even when the
number and unit occur in the snapshot. Do not tune against v16.

# M8 answer-quality v18 holdout

Frozen on 2026-11-18 after the approved bounded source capture and before any
catalog creation or retrieval/model probe. This set evaluates the
evaluation-only v18 changes for numeric-intent classification and explicit
negative-relation validation.

- Holdout SHA-256:
  `11fdb4f1bd0d7eb325b01e72eeae7e2031fdc373c2860a5afcbd7e04bc3015b4`
- Source snapshot SHA-256:
  `ca9e6de8cd3f5d430428fce71e2abfd0ee0a3d1cae5b579cfc5fa72fbe059ed8`
  (2,599 bytes).
- Candidate logic SHA-256 at freeze:
  `3ece9231865c939d11da1cce64df1396bf2ede3f7781cd21259160a98a9ffcdf`.
- Eight supported positives and four unsupported numeric controls.
- All positive anchor passages were found in the selected text with at least
  four distinct question terms in each anchor. No normalized question
  duplicate or earlier use of this exact article URL was found in the scanned
  M8 evidence.

The source is the USGS Water Science School article [Groundwater Flow and the
Water Cycle](https://www.usgs.gov/water-science-school/science/groundwater-flow-and-water-cycle),
shown on the page with a date of September 17, 2026. USGS reuse guidance says
USGS-authored information is public domain in the United States and asks for
credit. The capture contains selected prose only; images and third-party media
were excluded. The original HTML was not downloaded or hashed. See the
[source snapshot](evidence/m8/usgs-groundwater-relations-v18.txt),
[provenance](evidence/m8/usgs-groundwater-relations-v18-provenance.json), and
[source/novelty audit](evidence/m8/answer-quality-v18-source-check.json).

The USGS agency has appeared in earlier M8 source work, but this exact article
URL and these targets are new to the answer-quality holdouts. This page is a
fixed terminology fixture, not current location-specific groundwater data.

**Review gate:** accept this exact hash and authorize the proposed two local
strict-FTS versus weighted-RRF repeats with paired answer validation, or give
corrections. Source-capture approval alone did not authorize evaluation. No
catalog, retrieval, or model probe has run.

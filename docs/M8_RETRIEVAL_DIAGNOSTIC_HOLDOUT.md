# M8 retrieval-stage diagnostic holdout

Frozen before model calls or retrieval probes. Cases are in
[`retrieval-stage-diagnostic-holdout.json`](evidence/m8/retrieval-stage-diagnostic-holdout.json),
SHA-256 `1a665f0b03741f124c56e3a601afef7848f31facfa99b6a1369090c26ca34fd7`.

The 12 cases cover eight source-backed Python data-structure questions and four
unsupported timing, size, ordering, and syntax-limit controls. The source file
SHA-256 matches its existing record, and all eight expected anchors were
verified in indexed text. Preparation used no retrieval probes or model calls.
The user reviewed and accepted all 12 reference targets on 2026-11-15; see
[review evidence](evidence/m8/retrieval-stage-diagnostic-review.json).

The diagnostic run is designed to record generated query terms privately,
whether they form a valid FTS query, candidate counts at each retrieval stage,
bounded-passage counts, original-anchor counts, source identity, and expected
anchor support. This run diagnoses the retrieval pipeline; answer generation
is not part of the score.

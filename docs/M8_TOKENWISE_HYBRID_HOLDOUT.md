# M8 tokenwise-hybrid holdout

Frozen 2026-11-15 before retrieval probes, model calls, candidate scoring, or
retrieval code edits. Machine-readable cases:
[`tokenwise-hybrid-holdout.json`](evidence/m8/tokenwise-hybrid-holdout.json),
SHA-256 `69badd4f90faaaee8b6e561821238dd369dc1635e4eb3244b326463b619fc55f`.

The 12 cases use the Python 3.12 tutorial's match-statement section: eight
source-backed questions and four controls for which the source supplies no
timing, memory, or maximum-count guarantee. Direct source-hash and anchor
checks are recorded separately from retrieval. Earlier M8 sets cover loops,
sets, pathlib, function-call semantics, emergency-list items, and selected
book passages; no prior M8 holdout asks about match/case pattern semantics.

The user accepted all 12 reference targets on 2026-11-15; see the
[review record](evidence/m8/tokenwise-hybrid-holdout-review.json). No retrieval
or model probe had run before review.
The experiment protocol is fixed in
[M8_TOKENWISE_HYBRID_PLAN.md](M8_TOKENWISE_HYBRID_PLAN.md). Raw private
evaluation reports must remain in ignored local runtime storage.

The per-token BM25 lane was subsequently run twice. This holdout is now
exposed and must not be used for further tuning or candidate selection; see
[results](M8_TOKENWISE_HYBRID_RESULTS.md).

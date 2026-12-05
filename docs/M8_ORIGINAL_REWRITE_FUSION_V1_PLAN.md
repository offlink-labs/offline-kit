# M8 original-query plus rewrite-term fusion

## Hypothesis

The prior query-rewrite diagnostic searched with rewrite terms alone and
retrieved no supporting passages on its approved holdout. Test whether keeping
the original query's per-term BM25 rankings and adding the rewrite terms as
equal reciprocal-rank inputs can retain literal evidence while recovering
paraphrase vocabulary. The existing query rewrite, validation, and safety
guard remain unchanged.

## Frozen method

1. Use the existing 2–4 single-word local query-rewrite prompt, JSON schema,
   validation, and query guard with `gemma3:1b`. Send only the synthetic
   question to the local model; send no source text.
2. Build 200-character chunks with 40-character overlap. Retrieve the top 50
   BM25 chunks for every unique meaningful original-query term and every
   validated rewrite term.
3. Deduplicate identical terms, then fuse all term rankings using RRF `k=60`.
   Use the unchanged four-passage and 6,000-character context limits. Evaluate
   support against the original question and exact reviewed target.
4. Compare strict FTS, original-query tokenwise BM25 RRF, rewrite-only FTS,
   and hybrid RRF. Generate no answers.

## Holdout and gate

The fresh v1 holdout was frozen and source-reviewed before any retrieval or
model probe. See the [holdout](M8_ORIGINAL_REWRITE_FUSION_V1_HOLDOUT.md),
[machine-readable cases](evidence/m8/original-rewrite-fusion-v1-holdout.json),
[source check](evidence/m8/original-rewrite-fusion-v1-source-check.json), and
[review](evidence/m8/original-rewrite-fusion-v1-review.json).

Run two repeats. Require 8/8 exact answerable support and zero unsupported
details classified as supported in each run. Any miss rejects the candidate.
Controls must be blocked before rewrite calls. No production retrieval or
configuration changes are in scope; keep raw reports private in ignored local
runtime storage.

This is development-machine retrieval evidence only. It cannot close the M8
acceptance or M1 trial gates.

## Result

The [two-run evaluation](M8_ORIGINAL_REWRITE_FUSION_V1_RESULTS.md) scored 6/8
hybrid support in each repeat, matching original-query tokenwise BM25; the
rewrite-only lane scored 0/8 and 1/8. The same two answerable cases were missed
in both runs. The candidate is rejected and not integrated. Do not tune against
the exposed holdout; any later attempt requires a distinct method and a fresh,
source-checked holdout.

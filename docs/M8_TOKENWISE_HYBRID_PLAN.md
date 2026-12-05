# M8 per-token lexical candidate experiment

## Objective

Test a lexical candidate ranker that can contribute when strict all-term FTS
returns no candidate. The configured local embedding model is not currently
available (`ollama list` returned no installed models), so this run isolates the
lexical lane and does not claim to measure vector fusion. It remains an
evaluation-only experiment. It does not modify `scripts/ai.py`, the catalog,
Chat behavior, runtime configuration, or the production refusal path.

## Frozen candidate protocol

1. Split the existing catalog into 900-character chunks with 120-character
   overlap. Build a disposable in-memory FTS5 table from these chunks.
2. Use `ai.query_terms` on the original question. For each remaining term,
   issue a parameterized, quoted one-term FTS5 query and retain the top 50
   matching chunks ranked by BM25. Fuse these term-specific rankings using
   reciprocal-rank fusion with `k=60`. This is distinct from the prior single
   OR fallback: each term has an independent rank list before fusion. It does
   not remove terms from the original question.
3. Deduplicate exact canonical-path plus whitespace-normalized, case-folded
   passage matches.
4. Inspect the first four ranked passages under the existing 6,000-character
   context cap. Do not generate answers.

The evaluation verifier is fixed before scoring: an answerable case passes
only when one bounded passage includes its exact reviewed anchor, belongs to an
expected source, and contains at least two meaningful original-query terms.
A related-source hit without the anchor is not support. For unsupported
controls, any anchorless source hit is diagnostic only and cannot count as an
answer. These reference checks are evaluation oracles, not a proposed
production answerability feature.

## Gates and safety

- Freeze and obtain user review of the new holdout before any retrieval probe,
  model call, or candidate scoring.
- Report strict FTS and per-token lexical results separately. The lexical
  candidate must return ranked chunks on at least one case to demonstrate
  contribution. Vector fusion remains a separate, unmeasured question until
  the existing embedder is available; do not download a model for this run.
- Require 8/8 answerable exact-support checks and no unsupported control
  classified as supported. A miss or false support rejects the candidate.
- Use two repeat runs. Keep generation calls at zero and preserve the model,
  source catalog, index, context limits, and runtime settings.
- Do not tune on an exposed holdout or integrate the candidate on a partial
  score. Any subsequent candidate needs another independently frozen and
  reviewed set.

The fresh holdout is [M8 match-statement holdout](M8_TOKENWISE_HYBRID_HOLDOUT.md).
The lexical-lane outcome is recorded in
[M8_TOKENWISE_HYBRID_RESULTS.md](M8_TOKENWISE_HYBRID_RESULTS.md). Vector
fusion remains unmeasured until the already-approved embedder is available;
any such comparison needs a new reviewed holdout because this one is exposed.

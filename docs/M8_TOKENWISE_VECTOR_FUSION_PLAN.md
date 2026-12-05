# M8 tokenwise BM25 plus vector fusion

## Candidate

Evaluate the lexical lane that produced 6/8 exact supports on the prior
reviewed set, fused with the already-approved local `all-minilm:l6-v2`
embedder. The model's SSD manifest and model/license blobs have been checked
against the approved hashes. The default Ollama endpoint does not list this
SSD store, so the evaluation will use a temporary Ollama process on
`127.0.0.1:11435`, with cloud disabled and `OLLAMA_MODELS` pointing at the
verified SSD directory. The existing listener on port 11434 will remain
untouched. No model download, AI configuration edit, default change, or
production integration is planned.

## Frozen method

1. Build 200-character chunks with 40-character overlap from the existing
   indexed catalog. This fresh protocol follows the observed 256-token runner
   limit and keeps the disposable vector index in memory.
2. For every original-query term, use parameterized, quoted one-term FTS5 and
retain the top 50 BM25 chunks. Separately embed the full question and retain
the top 50 cosine-ranked chunks using `all-minilm:l6-v2`.
3. Fuse the independent term rankings and vector ranking with RRF `k=60`.
Deduplicate on canonical source path and whitespace-normalized, case-folded
chunk text. Evaluate strict FTS, tokenwise BM25, vector-only, and fused lanes
separately.
4. Select at most four passages under the existing 6,000-character context
cap. Do not generate answers.

The answerable support verifier is fixed: one selected passage must contain
the exact reviewed anchor, come from an expected source, and contain at least
two meaningful original-query terms. A related source alone is not support.
For unsupported controls, related-source hits are diagnostic only; no answer
is generated and no model refusal is scored.

## Gates and safety

- The holdout must be frozen and its references reviewed before any retrieval
  or model probe. The review record must identify whether the reviewer was the
  user or an assistant acting at the user's request. The protocol and
  parameters above are fixed before the holdout.
- Run two repeats; require 8/8 exact answerable passages and no unsupported
  detail classified as supported. Any miss rejects the candidate.
- Keep the temporary server on `127.0.0.1:11435` with cloud disabled. Stop it
  after evaluation. Preserve the current listener on port 11434.
- Do not alter production retrieval, the catalog, AI config, model selection,
  context limits, or refusal logic. Keep raw passage reports in ignored local
  runtime storage.
- This is retrieval evidence on the development computer only. It cannot close
  the M1 trial or establish generated-answer correctness.

Fresh reviewed cases: [holdout v4](evidence/m8/tokenwise-vector-fusion-v4-holdout.json).

## Preflight outcome

The approved `all-minilm:l6-v2` endpoint accepted the first 64 of 344 chunks,
then returned HTTP 400. Its runner exposed a 256-token context, which is
incompatible with some of the frozen 900-character chunks. No retrieval scores
were produced. Any token-aware chunking, shorter chunks, or truncation changes
the method; freeze and review a fresh holdout under the revised protocol
before probing again. See [preflight result](M8_TOKENWISE_VECTOR_FUSION_RESULTS.md).

The current evaluation protocol therefore uses 200-character chunks with 40
characters of overlap and a separate fresh holdout. The frozen v2 holdout has
been source-checked and reviewed before its first retrieval or model probe:
[holdout](M8_TOKENWISE_VECTOR_FUSION_V2_HOLDOUT.md),
[source check](evidence/m8/tokenwise-vector-fusion-v2-source-check.json), and
[review](evidence/m8/tokenwise-vector-fusion-v2-review.json).

A source-free local embedder calibration accepted 180–600-character code-like
inputs and returned HTTP 400 for 900
characters. The selected 200-character chunks were separately checked to
contain all eight exact anchors. See the
[chunk-size preflight](evidence/m8/tokenwise-vector-fusion-v2-chunk-preflight.json).
This calibration is not proof that every real chunk fits; embedding remains
configured with `truncate=false` and will fail on an oversized input.

The v2 evaluation is inconclusive because one positive case had fewer than two
query terms in its anchor-containing chunk; see the
[validity audit](evidence/m8/tokenwise-vector-fusion-v2-validity-audit.json).
The v3 holdout has explicit per-case overlap validation and was source-reviewed
before any new retrieval or model probe. It passed 8/8 in each repeat with
zero false supports. The broader v4 cross-document holdout is source-reviewed
and scored 7/8 in both repeats; this fails the gate. See
[v4 results](M8_TOKENWISE_VECTOR_FUSION_V4_RESULTS.md) and the
[holdout](M8_TOKENWISE_VECTOR_FUSION_V4_HOLDOUT.md),
[source check](evidence/m8/tokenwise-vector-fusion-v4-source-check.json), and
[review](evidence/m8/tokenwise-vector-fusion-v4-review.json). V3 details are
[here](M8_TOKENWISE_VECTOR_FUSION_V3_RESULTS.md). No candidate is integrated;
the next retrieval change requires a fresh holdout before probes.
